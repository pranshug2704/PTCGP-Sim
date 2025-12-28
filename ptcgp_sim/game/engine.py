"""Game rules engine for Pokemon TCG Pocket."""

from typing import Optional
import random

from ptcgp_sim.game.cards import PokemonCard, TrainerCard, ItemCard, Card, PokemonStage
from ptcgp_sim.game.player import PlayerState, PokemonInPlay
from ptcgp_sim.game.state import GameState, GamePhase, GameResult
from ptcgp_sim.game.actions import Action, ActionType


class GameEngine:
    """Core game logic engine for Pokemon TCG Pocket.

    This class handles all game rules, action validation, and state transitions.
    """

    def __init__(self, state: Optional[GameState] = None):
        """Initialize the game engine.

        Args:
            state: Optional initial game state. If None, creates a new state.
        """
        self.state = state or GameState()

    def setup_game(
        self,
        player1_deck: list[Card],
        player2_deck: list[Card],
        player1_energy_type=None,
        player2_energy_type=None,
        shuffle: bool = True,
    ) -> GameState:
        """Set up a new game with the given decks.

        Args:
            player1_deck: Player 1's deck (20 cards).
            player2_deck: Player 2's deck (20 cards).
            player1_energy_type: Energy type for player 1's energy zone.
            player2_energy_type: Energy type for player 2's energy zone.
            shuffle: Whether to shuffle the decks.

        Returns:
            The initialized game state.
        """
        from ptcgp_sim.game.cards import EnergyType

        # Create new game state
        self.state = GameState()

        # Copy and optionally shuffle decks
        self.state.player1.deck = list(player1_deck)
        self.state.player2.deck = list(player2_deck)

        if shuffle:
            random.shuffle(self.state.player1.deck)
            random.shuffle(self.state.player2.deck)

        # Set energy types
        self.state.player1.deck_energy_type = player1_energy_type or self._detect_energy_type(player1_deck)
        self.state.player2.deck_energy_type = player2_energy_type or self._detect_energy_type(player2_deck)

        # Draw starting hands (5 cards each)
        for _ in range(GameState.STARTING_HAND_SIZE):
            self.state.player1.draw_card()
            self.state.player2.draw_card()

        # Ensure each player has at least one basic Pokemon
        self._ensure_basic_pokemon(self.state.player1)
        self._ensure_basic_pokemon(self.state.player2)

        # Move to setup phase for active Pokemon selection
        self.state.phase = GamePhase.SETUP

        return self.state

    def _detect_energy_type(self, deck: list[Card]):
        """Detect the primary energy type based on Pokemon in deck.

        Excludes COLORLESS Pokemon from consideration since they don't
        need typed energy. If all Pokemon are COLORLESS or no Pokemon exist,
        returns COLORLESS.
        """
        from ptcgp_sim.game.cards import EnergyType

        type_counts = {}
        for card in deck:
            if isinstance(card, PokemonCard):
                etype = card.energy_type
                # Skip colorless Pokemon - they don't need typed energy
                if etype != EnergyType.COLORLESS:
                    type_counts[etype] = type_counts.get(etype, 0) + 1

        if not type_counts:
            return EnergyType.COLORLESS

        return max(type_counts, key=type_counts.get)

    def _ensure_basic_pokemon(self, player: PlayerState) -> None:
        """Ensure player has at least one basic Pokemon in hand by mulliganing."""
        has_basic = any(
            isinstance(c, PokemonCard) and c.stage == PokemonStage.BASIC
            for c in player.hand
        )

        max_attempts = 10
        attempts = 0

        while not has_basic and attempts < max_attempts:
            # Put hand back in deck and shuffle
            player.deck.extend(player.hand)
            player.hand.clear()
            random.shuffle(player.deck)

            # Draw new hand
            for _ in range(GameState.STARTING_HAND_SIZE):
                player.draw_card()

            has_basic = any(
                isinstance(c, PokemonCard) and c.stage == PokemonStage.BASIC
                for c in player.hand
            )
            attempts += 1

    def start_game(self) -> None:
        """Start the game after setup is complete.

        Called after both players have chosen their active Pokemon.
        """
        self.state.phase = GamePhase.MAIN
        self.state.turn_count = 1
        self.state.first_turn = True
        self.state.current_player = 1  # Player 1 goes first

        # Draw one card at start of turn
        self.state.player1.draw_card()

    def get_legal_actions(self) -> list[Action]:
        """Get all legal actions for the current player.

        Returns:
            List of valid Action objects the current player can take.
        """
        actions = []
        player = self.state.get_current_player_state()

        # Handle special phases
        if self.state.phase == GamePhase.SETUP:
            return self._get_setup_actions()

        if self.state.phase == GamePhase.GAME_OVER:
            return []

        # Check if player needs to choose new active Pokemon
        if not player.has_active_pokemon() and player.pokemon:
            return self._get_choose_active_actions()

        # Energy attachment (once per turn, not on first turn)
        if not player.energy_attached_this_turn and not self.state.first_turn:
            for i, poke in enumerate(player.pokemon):
                actions.append(Action.attach_energy(i))

        # Play basic Pokemon from hand
        if player.can_bench_pokemon():
            for hand_idx, _ in player.get_basic_pokemon_in_hand():
                actions.append(Action.play_pokemon(hand_idx))

        # Evolution
        for hand_idx, card in enumerate(player.hand):
            if isinstance(card, PokemonCard) and card.evolves_from:
                for poke_idx, poke in enumerate(player.pokemon):
                    if poke.can_evolve and poke.card.name == card.evolves_from:
                        actions.append(Action.evolve(hand_idx, poke_idx))

        # Play trainer cards (one per turn)
        if not player.supporter_played_this_turn:
            for hand_idx, card in enumerate(player.hand):
                if isinstance(card, TrainerCard):
                    actions.append(Action.play_trainer(hand_idx))

        # Play item cards (no limit per turn)
        for hand_idx, card in enumerate(player.hand):
            if isinstance(card, ItemCard):
                # Some items target Pokemon
                if "target" in card.effect.lower():
                    for poke_idx in range(len(player.pokemon)):
                        actions.append(Action.play_item(hand_idx, poke_idx))
                else:
                    actions.append(Action.play_item(hand_idx))

        # Attack
        active = player.active_pokemon
        if active:
            for attack_idx, _ in enumerate(active.card.attacks):
                if active.can_use_attack(attack_idx):
                    actions.append(Action.attack(attack_idx))

        # Retreat
        if active and active.can_retreat() and len(player.bench) > 0:
            for i, poke in enumerate(player.pokemon):
                if not poke.is_active:
                    actions.append(Action.retreat(i))

        # End turn (always available)
        actions.append(Action.end_turn())

        return actions

    def _get_setup_actions(self) -> list[Action]:
        """Get actions available during setup phase."""
        actions = []
        player = self.state.get_current_player_state()

        # Player needs to choose an active Pokemon
        for hand_idx, _ in player.get_basic_pokemon_in_hand():
            actions.append(Action.choose_active(hand_idx))

        return actions

    def _get_choose_active_actions(self) -> list[Action]:
        """Get actions for choosing new active after knockout."""
        actions = []
        player = self.state.get_current_player_state()

        for i, poke in enumerate(player.pokemon):
            if not poke.is_active:
                actions.append(Action.choose_active(i))

        return actions

    def apply_action(self, action: Action) -> tuple[GameState, float, bool, bool, dict]:
        """Apply an action and return the new state.

        Args:
            action: The action to apply.

        Returns:
            Tuple of (state, reward, terminated, truncated, info).
        """
        info = {"action": action.to_dict(), "events": []}
        reward = 0.0
        terminated = False
        truncated = False

        player = self.state.get_current_player_state()
        opponent = self.state.get_opponent_state()

        # Validate action
        legal_actions = self.get_legal_actions()
        if action not in legal_actions:
            info["error"] = "Illegal action"
            info["legal_actions"] = [a.to_dict() for a in legal_actions]
            return self.state, -0.1, False, False, info

        # Handle setup phase
        if self.state.phase == GamePhase.SETUP:
            return self._handle_setup_action(action, info)

        # Handle each action type
        if action.action_type == ActionType.ATTACH_ENERGY:
            self._handle_attach_energy(action, player, info)

        elif action.action_type == ActionType.PLAY_POKEMON:
            self._handle_play_pokemon(action, player, info)

        elif action.action_type == ActionType.EVOLVE:
            self._handle_evolve(action, player, info)

        elif action.action_type == ActionType.PLAY_TRAINER:
            self._handle_play_trainer(action, player, info)

        elif action.action_type == ActionType.PLAY_ITEM:
            self._handle_play_item(action, player, info)

        elif action.action_type == ActionType.ATTACK:
            reward = self._handle_attack(action, player, opponent, info)

        elif action.action_type == ActionType.RETREAT:
            self._handle_retreat(action, player, info)

        elif action.action_type == ActionType.END_TURN:
            self._handle_end_turn(info)

        elif action.action_type == ActionType.CHOOSE_ACTIVE:
            self._handle_choose_active(action, player, info)

        # Check win conditions
        result = self.state.check_win_conditions()
        if result != GameResult.ONGOING:
            self.state.result = result
            self.state.phase = GamePhase.GAME_OVER
            terminated = True

            if result == GameResult.PLAYER_1_WINS:
                reward = 1.0 if self.state.current_player == 1 else -1.0
            elif result == GameResult.PLAYER_2_WINS:
                reward = 1.0 if self.state.current_player == 2 else -1.0
            else:  # Tie
                reward = 0.0

            info["events"].append(f"Game over: {result.name}")

        return self.state, reward, terminated, truncated, info

    def _handle_setup_action(self, action: Action, info: dict) -> tuple:
        """Handle actions during setup phase."""
        player = self.state.get_current_player_state()

        if action.action_type == ActionType.CHOOSE_ACTIVE:
            hand_idx = action.pokemon_index  # In setup, we use pokemon_index for hand
            if hand_idx is None:
                return self.state, 0.0, False, False, {"error": "No Pokemon index specified"}

            card = player.hand[hand_idx]
            if isinstance(card, PokemonCard) and card.stage == PokemonStage.BASIC:
                # Remove from hand and create PokemonInPlay
                player.hand.pop(hand_idx)
                poke = PokemonInPlay(card=card, is_active=True, turn_played=1)
                poke.can_evolve = False  # Can't evolve on first turn
                player.pokemon.append(poke)

                info["events"].append(f"Set {card.name} as active Pokemon")

                # Switch to other player for setup
                if self.state.current_player == 1:
                    self.state.current_player = 2
                else:
                    # Both players have setup, start the game
                    self.start_game()

        return self.state, 0.0, False, False, info

    def _handle_attach_energy(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle attaching energy to a Pokemon."""
        poke_idx = action.pokemon_index
        if poke_idx is not None and poke_idx < len(player.pokemon):
            poke = player.pokemon[poke_idx]
            poke.attach_energy(player.deck_energy_type)
            player.energy_attached_this_turn = True
            info["events"].append(f"Attached {player.deck_energy_type.value} energy to {poke.card.name}")

    def _handle_play_pokemon(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle playing a basic Pokemon from hand to bench."""
        hand_idx = action.hand_index
        if hand_idx is not None and hand_idx < len(player.hand):
            card = player.hand.pop(hand_idx)
            if isinstance(card, PokemonCard):
                poke = PokemonInPlay(
                    card=card,
                    is_active=False,
                    turn_played=self.state.turn_count
                )
                poke.can_evolve = False  # Can't evolve same turn played
                player.pokemon.append(poke)
                info["events"].append(f"Played {card.name} to bench")

    def _handle_evolve(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle evolving a Pokemon."""
        hand_idx = action.hand_index
        poke_idx = action.pokemon_index

        if hand_idx is not None and poke_idx is not None:
            if hand_idx < len(player.hand) and poke_idx < len(player.pokemon):
                evolution_card = player.hand.pop(hand_idx)
                poke = player.pokemon[poke_idx]

                if isinstance(evolution_card, PokemonCard):
                    old_name = poke.card.name
                    # Keep attached energy and damage
                    damage_taken = poke.card.hp - poke.current_hp
                    poke.card = evolution_card
                    poke.current_hp = evolution_card.hp - damage_taken
                    poke.can_evolve = False  # Can't evolve again this turn

                    info["events"].append(f"Evolved {old_name} into {evolution_card.name}")

    def _handle_play_trainer(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle playing a trainer card."""
        hand_idx = action.hand_index
        if hand_idx is not None and hand_idx < len(player.hand):
            card = player.hand.pop(hand_idx)
            if isinstance(card, TrainerCard):
                # Apply trainer effect (simplified)
                self._apply_trainer_effect(card, player, info)
                player.supporter_played_this_turn = True
                player.discard_pile.append(card)
                info["events"].append(f"Played trainer: {card.name}")

    def _apply_trainer_effect(self, card: TrainerCard, player: PlayerState, info: dict) -> None:
        """Apply a trainer card's effect."""
        effect = card.effect.lower()

        if "draw" in effect:
            # Extract number of cards to draw
            import re
            match = re.search(r"draw (\d+)", effect)
            if match:
                num_cards = int(match.group(1))
                for _ in range(num_cards):
                    drawn = player.draw_card()
                    if drawn:
                        info["events"].append(f"Drew a card")

    def _handle_play_item(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle playing an item card."""
        hand_idx = action.hand_index
        poke_idx = action.pokemon_index

        if hand_idx is not None and hand_idx < len(player.hand):
            card = player.hand.pop(hand_idx)
            if isinstance(card, ItemCard):
                # Apply item effect (simplified)
                self._apply_item_effect(card, player, poke_idx, info)
                player.discard_pile.append(card)
                info["events"].append(f"Played item: {card.name}")

    def _apply_item_effect(
        self, card: ItemCard, player: PlayerState, poke_idx: Optional[int], info: dict
    ) -> None:
        """Apply an item card's effect."""
        effect = card.effect.lower()

        if "heal" in effect or "potion" in card.name.lower():
            # Heal a Pokemon
            import re
            match = re.search(r"heal (\d+)", effect)
            heal_amount = int(match.group(1)) if match else 20

            if poke_idx is not None and poke_idx < len(player.pokemon):
                poke = player.pokemon[poke_idx]
                old_hp = poke.current_hp
                poke.current_hp = min(poke.card.hp, poke.current_hp + heal_amount)
                info["events"].append(f"Healed {poke.card.name} for {poke.current_hp - old_hp} HP")

    def _handle_attack(
        self, action: Action, player: PlayerState, opponent: PlayerState, info: dict
    ) -> float:
        """Handle an attack action. Returns reward for knockouts."""
        reward = 0.0
        attack_idx = action.attack_index

        active = player.active_pokemon
        opp_active = opponent.active_pokemon

        if active and opp_active and attack_idx is not None:
            attack = active.card.attacks[attack_idx]

            # Calculate and apply damage
            damage = opp_active.take_damage(attack.damage, active.card.energy_type)
            info["events"].append(
                f"{active.card.name} used {attack.name} for {damage} damage"
            )

            # Check for knockout
            if opp_active.is_knocked_out():
                points = opp_active.card.get_prize_points()
                player.prize_points += points
                info["events"].append(
                    f"{opp_active.card.name} was knocked out! +{points} prize point(s)"
                )
                reward = 0.1 * points  # Small reward for knockouts

                # Remove knocked out Pokemon
                opponent.pokemon.remove(opp_active)
                opponent.discard_pile.append(opp_active.card)

        # End turn after attacking
        self._handle_end_turn(info)

        return reward

    def _handle_retreat(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle retreating the active Pokemon."""
        new_active_idx = action.pokemon_index
        active = player.active_pokemon

        if active and new_active_idx is not None:
            # Pay retreat cost by discarding energy
            from ptcgp_sim.game.cards import EnergyType
            retreat_cost = active.card.retreat_cost
            energy_to_remove = retreat_cost

            for etype in list(active.attached_energy.keys()):
                while active.attached_energy.get(etype, 0) > 0 and energy_to_remove > 0:
                    active.attached_energy[etype] -= 1
                    energy_to_remove -= 1
                    if active.attached_energy[etype] == 0:
                        del active.attached_energy[etype]

            # Switch Pokemon
            active.is_active = False
            new_active = player.pokemon[new_active_idx]
            new_active.is_active = True

            info["events"].append(
                f"Retreated {active.card.name}, sent out {new_active.card.name}"
            )

    def _handle_end_turn(self, info: dict) -> None:
        """Handle ending the current turn."""
        info["events"].append("Turn ended")

        # Switch to opponent's turn
        self.state.switch_player()

        # Draw card at start of new turn
        current_player = self.state.get_current_player_state()
        drawn = current_player.draw_card()
        if drawn:
            info["events"].append("Drew a card")

    def _handle_choose_active(self, action: Action, player: PlayerState, info: dict) -> None:
        """Handle choosing a new active Pokemon."""
        poke_idx = action.pokemon_index

        if poke_idx is not None and poke_idx < len(player.pokemon):
            # Deactivate any current active
            for poke in player.pokemon:
                poke.is_active = False

            # Set new active
            player.pokemon[poke_idx].is_active = True
            info["events"].append(f"Sent out {player.pokemon[poke_idx].card.name}")

    def is_action_legal(self, action: Action) -> bool:
        """Check if an action is legal in the current state."""
        return action in self.get_legal_actions()
