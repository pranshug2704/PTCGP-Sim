#!/usr/bin/env python3
"""GUI game player for Pokemon TCG Pocket simulation using Tkinter."""

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from ptcgp_sim import PTCGPEnv
from ptcgp_sim.game.actions import ActionType
from ptcgp_sim.game.cards import PokemonCard


class PokemonCardFrame(ttk.LabelFrame):
    """Widget to display a Pokemon in play."""

    def __init__(self, parent, title="Pokemon", **kwargs):
        super().__init__(parent, text=title, **kwargs)
        self.configure(padding=5)

        # Pokemon name
        self.name_var = tk.StringVar(value="Empty")
        self.name_label = ttk.Label(self, textvariable=self.name_var,
                                     font=("Helvetica", 11, "bold"))
        self.name_label.pack()

        # HP bar
        self.hp_frame = ttk.Frame(self)
        self.hp_frame.pack(fill=tk.X, pady=2)

        self.hp_var = tk.StringVar(value="HP: --/--")
        ttk.Label(self.hp_frame, textvariable=self.hp_var).pack(side=tk.LEFT)

        self.hp_bar = ttk.Progressbar(self.hp_frame, length=80, mode='determinate')
        self.hp_bar.pack(side=tk.RIGHT)

        # Energy
        self.energy_var = tk.StringVar(value="⚡ 0")
        ttk.Label(self, textvariable=self.energy_var).pack()

        # Type and retreat cost
        self.type_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.type_var, foreground="gray").pack()

        self.retreat_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.retreat_var, foreground="gray").pack()

    def update_pokemon(self, poke):
        """Update display with Pokemon data."""
        if poke is None:
            self.name_var.set("Empty")
            self.hp_var.set("HP: --/--")
            self.hp_bar['value'] = 0
            self.energy_var.set("⚡ 0")
            self.type_var.set("")
            self.retreat_var.set("")
        else:
            name = poke.card.name
            if poke.card.is_ex:
                name += " ex"
            self.name_var.set(name)

            self.hp_var.set(f"HP: {poke.current_hp}/{poke.card.hp}")
            self.hp_bar['value'] = (poke.current_hp / poke.card.hp) * 100

            # Show energy breakdown by type
            if poke.attached_energy:
                energy_parts = [f"{count}x{etype.value[:3].upper()}"
                               for etype, count in poke.attached_energy.items()]
                self.energy_var.set(f"⚡ {' '.join(energy_parts)}")
            else:
                self.energy_var.set("⚡ None")

            self.type_var.set(f"[{poke.card.energy_type.value.upper()}]")
            self.retreat_var.set(f"Retreat: {poke.card.retreat_cost}")


class HandCardButton(ttk.Button):
    """Button representing a card in hand."""

    def __init__(self, parent, card, index, callback, **kwargs):
        text = f"{card.name}\n({card.card_type.name})"
        super().__init__(parent, text=text, command=lambda: callback(index), **kwargs)
        self.card = card
        self.index = index


class PTCGPGui:
    """Main GUI application for Pokemon TCG Pocket."""

    def __init__(self, root):
        self.root = root
        self.root.title("Pokemon TCG Pocket Simulator")
        self.root.geometry("950x850")
        self.root.resizable(True, True)

        # Initialize game
        self.env = PTCGPEnv(render_mode="ansi")
        self.obs = None
        self.info = None
        self.actions = []
        self.game_over = False

        # Create UI
        self.create_widgets()

        # Start new game
        self.new_game()

    def create_widgets(self):
        """Create all UI widgets."""
        # Main container
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Top: Info bar
        self.info_frame = ttk.Frame(main_frame)
        self.info_frame.pack(fill=tk.X, pady=5)

        self.turn_var = tk.StringVar(value="Turn: 1")
        ttk.Label(self.info_frame, textvariable=self.turn_var,
                  font=("Helvetica", 14, "bold")).pack(side=tk.LEFT)

        self.score_var = tk.StringVar(value="Prize Points - You: 0  |  Opponent: 0")
        ttk.Label(self.info_frame, textvariable=self.score_var,
                  font=("Helvetica", 12)).pack(side=tk.RIGHT)

        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)

        # Middle: Game board
        board_frame = ttk.Frame(main_frame)
        board_frame.pack(fill=tk.BOTH, expand=True)

        # Opponent side
        opp_frame = ttk.LabelFrame(board_frame, text="OPPONENT", padding=10)
        opp_frame.pack(fill=tk.X, pady=5)

        opp_pokemon_frame = ttk.Frame(opp_frame)
        opp_pokemon_frame.pack()

        self.opp_active = PokemonCardFrame(opp_pokemon_frame, "Active")
        self.opp_active.pack(side=tk.LEFT, padx=10)

        self.opp_bench = []
        opp_bench_frame = ttk.Frame(opp_pokemon_frame)
        opp_bench_frame.pack(side=tk.LEFT, padx=20)
        ttk.Label(opp_bench_frame, text="Bench:").pack()
        for i in range(3):
            bench_card = PokemonCardFrame(opp_bench_frame, f"Slot {i+1}")
            bench_card.pack(side=tk.LEFT, padx=5)
            self.opp_bench.append(bench_card)

        self.opp_hand_var = tk.StringVar(value="Hand: 5 | Deck: 15")
        ttk.Label(opp_frame, textvariable=self.opp_hand_var).pack()

        ttk.Separator(board_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        # Player side
        player_frame = ttk.LabelFrame(board_frame, text="YOU", padding=10)
        player_frame.pack(fill=tk.X, pady=5)

        player_pokemon_frame = ttk.Frame(player_frame)
        player_pokemon_frame.pack()

        self.player_active = PokemonCardFrame(player_pokemon_frame, "Active")
        self.player_active.pack(side=tk.LEFT, padx=10)

        self.player_bench = []
        player_bench_frame = ttk.Frame(player_pokemon_frame)
        player_bench_frame.pack(side=tk.LEFT, padx=20)
        ttk.Label(player_bench_frame, text="Bench:").pack()
        for i in range(3):
            bench_card = PokemonCardFrame(player_bench_frame, f"Slot {i+1}")
            bench_card.pack(side=tk.LEFT, padx=5)
            self.player_bench.append(bench_card)

        self.player_deck_var = tk.StringVar(value="Deck: 15 cards | Energy: COLORLESS")
        ttk.Label(player_frame, textvariable=self.player_deck_var).pack()

        # Attacks panel
        attacks_frame = ttk.LabelFrame(player_frame, text="Attacks", padding=5)
        attacks_frame.pack(fill=tk.X, pady=5)

        self.attack_buttons_frame = ttk.Frame(attacks_frame)
        self.attack_buttons_frame.pack()
        self.attack_buttons = []

        # Hand display
        hand_frame = ttk.LabelFrame(main_frame, text="Your Hand", padding=10)
        hand_frame.pack(fill=tk.X, pady=5)

        self.hand_scroll = ttk.Frame(hand_frame)
        self.hand_scroll.pack(fill=tk.X)
        self.hand_buttons = []

        # Actions panel
        action_frame = ttk.LabelFrame(main_frame, text="Actions", padding=10)
        action_frame.pack(fill=tk.X, pady=5)

        self.action_buttons_frame = ttk.Frame(action_frame)
        self.action_buttons_frame.pack()

        # Control buttons - store as instance variable so they don't get garbage collected
        self.control_frame = ttk.Frame(action_frame)
        self.control_frame.pack(pady=5)

        self.new_game_btn = ttk.Button(self.control_frame, text="🔄 New Game",
                   command=self.new_game)
        self.new_game_btn.pack(side=tk.LEFT, padx=5)

        # Event log
        log_frame = ttk.LabelFrame(main_frame, text="Events", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.log_text = tk.Text(log_frame, height=4, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(self.log_text, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)

    def log_event(self, message):
        """Add message to event log."""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"• {message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def new_game(self):
        """Start a new game - show energy type selection first."""
        self.show_energy_selection()

    def show_energy_selection(self):
        """Show dialog to select energy type for the deck."""
        popup = tk.Toplevel(self.root)
        popup.title("Choose Your Energy Type")
        popup.geometry("400x350")
        popup.transient(self.root)
        popup.grab_set()

        # Center the popup
        popup.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 400) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 350) // 2
        popup.geometry(f"+{x}+{y}")

        ttk.Label(popup, text="Choose Your Deck's Energy Type",
                  font=("Helvetica", 14, "bold")).pack(pady=15)

        ttk.Label(popup, text="Your deck will contain only Pokemon\nof this type + Colorless",
                  font=("Helvetica", 10)).pack(pady=5)

        # Energy type buttons
        energy_types = [
            ("🔥 Fire", "fire"),
            ("💧 Water", "water"),
            ("🌿 Grass", "grass"),
            ("⚡ Electric", "electric"),
            ("🔮 Psychic", "psychic"),
            ("💪 Fighting", "fighting"),
        ]

        button_frame = ttk.Frame(popup)
        button_frame.pack(pady=10)

        for i, (label, etype) in enumerate(energy_types):
            btn = ttk.Button(
                button_frame,
                text=label,
                width=15,
                command=lambda t=etype: self.start_game_with_type(t, popup)
            )
            row, col = divmod(i, 2)
            btn.grid(row=row, column=col, padx=10, pady=5)

        ttk.Separator(popup, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15, padx=20)

        ttk.Button(popup, text="🎲 Random Type",
                   command=lambda: self.start_game_with_type(None, popup)).pack(pady=5)

    def start_game_with_type(self, energy_type, popup):
        """Start the game with the selected energy type."""
        import random
        from ptcgp_sim.utils import build_random_deck

        popup.destroy()

        # Build player's deck
        if energy_type:
            player_deck = build_random_deck(energy_type=energy_type)
            player_energy = energy_type.upper()
        else:
            # Random type for player
            types = ["fire", "water", "grass", "electric", "psychic", "fighting"]
            energy_type = random.choice(types)
            player_deck = build_random_deck(energy_type=energy_type)
            player_energy = energy_type.upper()

        # Build opponent's deck with random type
        opponent_types = ["fire", "water", "grass", "electric", "psychic", "fighting"]
        opponent_type = random.choice(opponent_types)
        opponent_deck = build_random_deck(energy_type=opponent_type)

        # Reset environment with custom decks
        self.obs, self.info = self.env.reset(
            player1_deck=player_deck,
            player2_deck=opponent_deck
        )
        self.game_over = False
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        self.log_event(f"New game started! You chose {player_energy} type.")
        self.log_event(f"Opponent is using {opponent_type.upper()} type.")
        self.update_display()

    def update_display(self):
        """Update all UI elements with current game state."""
        if self.env.engine is None:
            return

        state = self.env.engine.state
        p1 = state.player1
        p2 = state.player2

        # Update info bar
        self.turn_var.set(f"Turn: {state.turn_count}")
        self.score_var.set(f"Prize Points - You: {p1.prize_points}/3  |  Opponent: {p2.prize_points}/3")

        # Update opponent
        self.opp_active.update_pokemon(p2.active_pokemon)
        opp_bench = p2.bench
        for i, bench_widget in enumerate(self.opp_bench):
            if i < len(opp_bench):
                bench_widget.update_pokemon(opp_bench[i])
            else:
                bench_widget.update_pokemon(None)
        self.opp_hand_var.set(f"Hand: {len(p2.hand)} | Deck: {len(p2.deck)}")

        # Update player
        self.player_active.update_pokemon(p1.active_pokemon)
        player_bench = p1.bench
        for i, bench_widget in enumerate(self.player_bench):
            if i < len(player_bench):
                bench_widget.update_pokemon(player_bench[i])
            else:
                bench_widget.update_pokemon(None)
        self.player_deck_var.set(f"Deck: {len(p1.deck)} cards | Energy: {p1.deck_energy_type.value.upper()}")

        # Update attacks
        for btn in self.attack_buttons:
            btn.destroy()
        self.attack_buttons.clear()

        active = p1.active_pokemon
        if active:
            for i, attack in enumerate(active.card.attacks):
                can_use = active.can_use_attack(i)
                # Format energy cost
                cost_parts = []
                for etype, count in attack.energy_cost.items():
                    cost_parts.append(f"{count}x{etype.value[:3].upper()}")
                cost_str = " ".join(cost_parts) if cost_parts else "Free"

                btn = ttk.Button(
                    self.attack_buttons_frame,
                    text=f"{attack.name}\n{attack.damage} dmg\n[{cost_str}]",
                    command=lambda idx=i: self.use_attack(idx),
                    state=tk.NORMAL if can_use else tk.DISABLED
                )
                btn.pack(side=tk.LEFT, padx=5)
                self.attack_buttons.append(btn)

        # Update hand
        for btn in self.hand_buttons:
            btn.destroy()
        self.hand_buttons.clear()

        for i, card in enumerate(p1.hand):
            btn = ttk.Button(
                self.hand_scroll,
                text=f"{card.name}\n({card.card_type.name})",
                command=lambda idx=i: self.play_card(idx),
                width=12
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.hand_buttons.append(btn)

        # Update action buttons
        self.update_action_buttons()

    def update_action_buttons(self):
        """Update available action buttons."""
        for widget in self.action_buttons_frame.winfo_children():
            widget.destroy()

        self.actions = self.env.get_legal_actions()
        state = self.env.engine.state
        p1 = state.player1

        # Energy button
        if not p1.energy_attached_this_turn and not state.first_turn:
            energy_btn = ttk.Button(
                self.action_buttons_frame,
                text="⚡ Attach Energy",
                command=self.attach_energy
            )
            energy_btn.pack(side=tk.LEFT, padx=5)

        # Retreat button
        if p1.active_pokemon and p1.active_pokemon.can_retreat() and p1.bench:
            retreat_btn = ttk.Button(
                self.action_buttons_frame,
                text="🔄 Retreat",
                command=self.retreat
            )
            retreat_btn.pack(side=tk.LEFT, padx=5)

        # Also add End Turn button here for visibility
        end_turn_btn = ttk.Button(
            self.action_buttons_frame,
            text="⏭️ END TURN",
            command=self.end_turn
        )
        end_turn_btn.pack(side=tk.LEFT, padx=5)

    def execute_action(self, action_idx):
        """Execute an action and update the game."""
        if self.game_over:
            return

        obs, reward, terminated, truncated, info = self.env.step(action_idx)
        self.obs = obs
        self.info = info

        # Log events
        for event in info.get("events", []):
            self.log_event(event)

        if terminated or truncated:
            self.game_over = True
            result = self.env.engine.state.result.name
            if "PLAYER_1" in result:
                messagebox.showinfo("Game Over", "🎉 You Win! 🎉")
            elif "PLAYER_2" in result:
                messagebox.showinfo("Game Over", "You lost!")
            else:
                messagebox.showinfo("Game Over", "It's a tie!")

        self.update_display()

    def find_action(self, action_type, **kwargs):
        """Find an action matching the given criteria."""
        for i, action in enumerate(self.actions):
            if action.action_type == action_type:
                match = True
                for key, value in kwargs.items():
                    if getattr(action, key) != value:
                        match = False
                        break
                if match:
                    return i
        return None

    def play_card(self, hand_idx):
        """Play a card from hand."""
        p1 = self.env.engine.state.player1
        card = p1.hand[hand_idx]

        if isinstance(card, PokemonCard):
            if card.stage.name == "BASIC":
                # Play to bench
                action_idx = self.find_action(ActionType.PLAY_POKEMON, hand_index=hand_idx)
                if action_idx is not None:
                    self.execute_action(action_idx)
                else:
                    messagebox.showwarning("Invalid", "Can't play this Pokemon (bench full?)")
            else:
                # Try to evolve
                action_idx = self.find_action(ActionType.EVOLVE, hand_index=hand_idx)
                if action_idx is not None:
                    self.execute_action(action_idx)
                else:
                    messagebox.showwarning("Invalid", "No Pokemon to evolve")
        else:
            # Trainer or Item
            if card.card_type.name == "TRAINER":
                action_idx = self.find_action(ActionType.PLAY_TRAINER, hand_index=hand_idx)
                if action_idx is not None:
                    self.execute_action(action_idx)
                else:
                    messagebox.showwarning("Invalid", "Can't play this card right now")
            else:
                # Item - check if it needs a target (like Potion)
                self.play_item_card(hand_idx, card)

    def play_item_card(self, hand_idx, card):
        """Play an item card, showing target selection if needed."""
        # Find all item actions for this hand index
        item_actions = []
        for i, action in enumerate(self.actions):
            if action.action_type == ActionType.PLAY_ITEM and action.hand_index == hand_idx:
                item_actions.append((i, action))

        if not item_actions:
            messagebox.showwarning("Invalid", "Can't play this card right now")
            return

        if len(item_actions) == 1:
            # Only one option (no target needed or only one target)
            self.execute_action(item_actions[0][0])
            return

        # Multiple targets - show popup
        popup = tk.Toplevel(self.root)
        popup.title(f"Use {card.name}")
        popup.geometry("300x250")
        popup.transient(self.root)
        popup.grab_set()

        p1 = self.env.engine.state.player1

        ttk.Label(popup, text=f"Use {card.name} on:",
                  font=("Helvetica", 12, "bold")).pack(pady=10)

        for action_idx, action in item_actions:
            poke = p1.pokemon[action.pokemon_index]
            pos = "Active" if poke.is_active else "Bench"
            missing_hp = poke.card.hp - poke.current_hp
            text = f"{poke.card.name} ({pos}) - {poke.current_hp}/{poke.card.hp} HP (missing {missing_hp})"

            def on_select(idx=action_idx):
                popup.destroy()
                self.execute_action(idx)

            ttk.Button(popup, text=text, command=on_select).pack(pady=5, padx=10, fill=tk.X)

    def use_attack(self, attack_idx):
        """Use an attack."""
        action_idx = self.find_action(ActionType.ATTACK, attack_index=attack_idx)
        if action_idx is not None:
            self.execute_action(action_idx)

    def attach_energy(self):
        """Attach energy - show popup to choose target Pokemon."""
        # Find all energy attach actions
        energy_actions = []
        for i, action in enumerate(self.actions):
            if action.action_type == ActionType.ATTACH_ENERGY:
                energy_actions.append((i, action))

        if not energy_actions:
            return

        if len(energy_actions) == 1:
            # Only one option, use it
            self.execute_action(energy_actions[0][0])
            return

        # Create popup to choose target
        popup = tk.Toplevel(self.root)
        popup.title("Attach Energy")
        popup.geometry("300x200")
        popup.transient(self.root)
        popup.grab_set()

        p1 = self.env.engine.state.player1
        energy_type = p1.deck_energy_type.value.upper()

        ttk.Label(popup, text=f"Attach {energy_type} energy to:",
                  font=("Helvetica", 12, "bold")).pack(pady=10)

        for action_idx, action in energy_actions:
            poke = p1.pokemon[action.pokemon_index]
            pos = "Active" if poke.is_active else "Bench"
            text = f"{poke.card.name} ({pos}) - {poke.get_total_energy()} energy"

            def on_select(idx=action_idx):
                popup.destroy()
                self.execute_action(idx)

            ttk.Button(popup, text=text, command=on_select).pack(pady=5, padx=10, fill=tk.X)

    def retreat(self):
        """Retreat - show popup to choose which Pokemon to switch to."""
        # Find all retreat actions
        retreat_actions = []
        for i, action in enumerate(self.actions):
            if action.action_type == ActionType.RETREAT:
                retreat_actions.append((i, action))

        if not retreat_actions:
            return

        if len(retreat_actions) == 1:
            # Only one option, use it
            self.execute_action(retreat_actions[0][0])
            return

        # Create popup to choose target
        popup = tk.Toplevel(self.root)
        popup.title("Retreat")
        popup.geometry("300x200")
        popup.transient(self.root)
        popup.grab_set()

        p1 = self.env.engine.state.player1
        active = p1.active_pokemon
        retreat_cost = active.card.retreat_cost if active else 0

        ttk.Label(popup, text=f"Switch to which Pokemon?\n(Costs {retreat_cost} energy)",
                  font=("Helvetica", 12, "bold")).pack(pady=10)

        for action_idx, action in retreat_actions:
            poke = p1.pokemon[action.pokemon_index]
            text = f"{poke.card.name} - {poke.current_hp}/{poke.card.hp} HP"

            def on_select(idx=action_idx):
                popup.destroy()
                self.execute_action(idx)

            ttk.Button(popup, text=text, command=on_select).pack(pady=5, padx=10, fill=tk.X)

    def end_turn(self):
        """End the current turn."""
        action_idx = self.find_action(ActionType.END_TURN)
        if action_idx is not None:
            self.execute_action(action_idx)


def main():
    root = tk.Tk()
    app = PTCGPGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
