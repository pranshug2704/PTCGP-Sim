#!/usr/bin/env python3
"""Interactive game player for Pokemon TCG Pocket simulation.

Run this script to play a game manually against a random opponent.
Usage: python play.py
"""

from ptcgp_sim import PTCGPEnv
from ptcgp_sim.game.actions import ActionType
import numpy as np


def format_action(action, idx):
    """Format an action for display."""
    action_type = action.action_type.name
    details = []

    if action.hand_index is not None:
        details.append(f"hand[{action.hand_index}]")
    if action.pokemon_index is not None:
        details.append(f"pokemon[{action.pokemon_index}]")
    if action.attack_index is not None:
        details.append(f"attack[{action.attack_index}]")

    detail_str = f" ({', '.join(details)})" if details else ""
    return f"  [{idx}] {action_type}{detail_str}"


def get_detailed_action_list(env):
    """Get detailed action list with context."""
    actions = env.get_legal_actions()
    player = env.engine.state.player1

    lines = []
    for i, action in enumerate(actions):
        base = f"  [{i}] {action.action_type.name}"

        # Add context based on action type
        if action.action_type == ActionType.PLAY_POKEMON and action.hand_index is not None:
            card = player.hand[action.hand_index]
            base += f" - {card.name}"

        elif action.action_type == ActionType.ATTACH_ENERGY and action.pokemon_index is not None:
            poke = player.pokemon[action.pokemon_index]
            pos = "Active" if poke.is_active else "Bench"
            base += f" - to {poke.card.name} ({pos})"

        elif action.action_type == ActionType.ATTACK and action.attack_index is not None:
            active = player.active_pokemon
            if active:
                attack = active.card.attacks[action.attack_index]
                base += f" - {attack.name} ({attack.damage} dmg)"

        elif action.action_type == ActionType.RETREAT and action.pokemon_index is not None:
            poke = player.pokemon[action.pokemon_index]
            base += f" - switch to {poke.card.name}"

        elif action.action_type == ActionType.PLAY_ITEM and action.hand_index is not None:
            card = player.hand[action.hand_index]
            base += f" - {card.name}"

        elif action.action_type == ActionType.PLAY_TRAINER and action.hand_index is not None:
            card = player.hand[action.hand_index]
            base += f" - {card.name}"

        elif action.action_type == ActionType.EVOLVE:
            if action.hand_index is not None and action.pokemon_index is not None:
                evo_card = player.hand[action.hand_index]
                target = player.pokemon[action.pokemon_index]
                base += f" - {target.card.name} -> {evo_card.name}"

        lines.append(base)

    return lines, actions


def play_game():
    """Main game loop for interactive play."""
    print("\n" + "=" * 60)
    print("  POKEMON TCG POCKET SIMULATOR")
    print("  Play against a random opponent!")
    print("=" * 60)
    print("\nControls:")
    print("  - Enter action number to play")
    print("  - 'q' to quit")
    print("  - 'r' to show full render")
    print("  - 'h' for help")
    print()

    env = PTCGPEnv(render_mode="ansi")
    obs, info = env.reset()

    done = False
    turn = 0

    while not done:
        # Render current state
        print("\n" + env.render())

        # Show available actions with details
        print("\n📋 AVAILABLE ACTIONS:")
        action_lines, actions = get_detailed_action_list(env)
        for line in action_lines:
            print(line)

        # Get user input
        while True:
            try:
                user_input = input("\n> Enter action number (or 'q' to quit): ").strip().lower()

                if user_input == 'q':
                    print("\nThanks for playing! Goodbye.")
                    return

                if user_input == 'r':
                    print(env.render())
                    continue

                if user_input == 'h':
                    print("\nHelp:")
                    print("  - Type a number to perform that action")
                    print("  - ATTACH_ENERGY: Add energy to a Pokemon")
                    print("  - PLAY_POKEMON: Put a basic Pokemon on bench")
                    print("  - ATTACK: Use your active Pokemon's attack")
                    print("  - RETREAT: Switch your active Pokemon")
                    print("  - END_TURN: End your turn")
                    continue

                action_idx = int(user_input)
                if 0 <= action_idx < len(actions):
                    break
                else:
                    print(f"❌ Invalid action. Enter 0-{len(actions)-1}")

            except ValueError:
                print("❌ Please enter a number or 'q' to quit")

        # Execute action
        action = actions[action_idx]
        obs, reward, terminated, truncated, info = env.step(action_idx)
        done = terminated or truncated

        # Show what happened
        if "events" in info:
            print("\n📢 Events:")
            for event in info.get("events", []):
                print(f"  • {event}")

        if reward != 0:
            print(f"\n💰 Reward: {reward:+.2f}")

        turn += 1

    # Game over
    print("\n" + "=" * 60)
    print("  🎮 GAME OVER!")
    print("=" * 60)

    result = env.engine.state.result.name
    p1_points = env.engine.state.player1.prize_points
    p2_points = env.engine.state.player2.prize_points

    if "PLAYER_1" in result:
        print("\n🎉 YOU WIN! 🎉")
    elif "PLAYER_2" in result:
        print("\n😢 You lost!")
    else:
        print("\n🤝 It's a tie!")

    print(f"\nFinal Score: You {p1_points} - {p2_points} Opponent")
    print(f"Total Turns: {env.engine.state.turn_count}")
    print()


if __name__ == "__main__":
    try:
        play_game()
    except KeyboardInterrupt:
        print("\n\nGame interrupted. Goodbye!")
