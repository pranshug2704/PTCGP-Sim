"""Pokemon TCG Pocket Gymnasium Environment."""

from typing import Any, Optional
import numpy as np
import gymnasium as gym
from gymnasium import spaces

from ptcgp_sim.game.engine import GameEngine
from ptcgp_sim.game.state import GameState, GamePhase, GameResult
from ptcgp_sim.game.actions import Action, ActionType
from ptcgp_sim.game.cards import Card


class PTCGPEnv(gym.Env):
    """OpenAI Gymnasium environment for Pokemon TCG Pocket.

    This environment simulates a Pokemon TCG Pocket battle between two players.
    The agent controls player 1, while player 2 can be controlled by:
    - A random policy (default)
    - A supplied opponent policy
    - Another agent (self-play)

    Attributes:
        metadata: Gymnasium metadata including render modes.
        observation_space: Space defining valid observations.
        action_space: Space defining valid actions.
    """

    metadata = {"render_modes": ["human", "ansi"], "render_fps": 1}

    # Action space encoding
    # We use a Discrete space with a fixed maximum number of actions
    # Actions are encoded as integers and decoded based on game state
    MAX_ACTIONS = 100  # Upper bound on possible actions

    def __init__(
        self,
        player1_deck: Optional[list[Card]] = None,
        player2_deck: Optional[list[Card]] = None,
        opponent_policy: Optional[callable] = None,
        render_mode: Optional[str] = None,
    ):
        """Initialize the PTCGP environment.

        Args:
            player1_deck: Deck for player 1. If None, uses default deck.
            player2_deck: Deck for player 2. If None, uses default deck.
            opponent_policy: Optional function(state, actions) -> action for opponent.
            render_mode: How to render the environment ("human" or "ansi").
        """
        super().__init__()

        self.render_mode = render_mode
        self.player1_deck = player1_deck
        self.player2_deck = player2_deck
        self.opponent_policy = opponent_policy or self._random_policy

        self.engine: Optional[GameEngine] = None
        self._legal_actions: list[Action] = []
        self._action_to_index: dict[Action, int] = {}
        self._index_to_action: dict[int, Action] = {}

        # Define observation space as a Dict space
        # This provides structure and is easier to work with for complex states
        self.observation_space = spaces.Dict({
            # Game info
            "turn_count": spaces.Discrete(32),  # 0-30 + buffer
            "is_my_turn": spaces.Discrete(2),
            "first_turn": spaces.Discrete(2),

            # Prize points (0-3)
            "own_prize_points": spaces.Discrete(4),
            "opp_prize_points": spaces.Discrete(4),

            # Hand/deck sizes
            "own_hand_size": spaces.Discrete(11),  # 0-10
            "own_deck_size": spaces.Discrete(21),  # 0-20
            "opp_hand_size": spaces.Discrete(11),
            "opp_deck_size": spaces.Discrete(21),

            # Flags
            "own_energy_attached": spaces.Discrete(2),
            "own_supporter_played": spaces.Discrete(2),

            # Number of Pokemon in play
            "own_pokemon_count": spaces.Discrete(5),  # 0-4 (1 active + 3 bench)
            "opp_pokemon_count": spaces.Discrete(5),

            # Active Pokemon stats (normalized)
            "own_active_hp_ratio": spaces.Box(0, 1, shape=(1,), dtype=np.float32),
            "own_active_energy": spaces.Discrete(10),
            "opp_active_hp_ratio": spaces.Box(0, 1, shape=(1,), dtype=np.float32),
            "opp_active_energy": spaces.Discrete(10),

            # Action mask (which actions are legal)
            "action_mask": spaces.MultiBinary(self.MAX_ACTIONS),
        })

        # Define action space as Discrete
        self.action_space = spaces.Discrete(self.MAX_ACTIONS)

    def _random_policy(self, state: GameState, actions: list[Action]) -> Action:
        """Random opponent policy."""
        import random
        return random.choice(actions) if actions else Action.end_turn()

    def reset(
        self,
        seed: Optional[int] = None,
        options: Optional[dict[str, Any]] = None,
        player1_deck: Optional[list[Card]] = None,
        player2_deck: Optional[list[Card]] = None,
    ) -> tuple[dict, dict]:
        """Reset the environment to start a new game.

        Args:
            seed: Random seed for reproducibility.
            options: Optional configuration dict.
            player1_deck: Custom deck for player 1. Overrides instance default.
            player2_deck: Custom deck for player 2. Overrides instance default.

        Returns:
            Tuple of (observation, info).
        """
        super().reset(seed=seed)

        # Get decks - prioritize parameters, then instance defaults, then global default
        from ptcgp_sim.data import get_default_deck
        p1_deck = player1_deck or self.player1_deck or get_default_deck()
        p2_deck = player2_deck or self.player2_deck or get_default_deck()

        # Make copies to avoid mutation
        p1_deck = list(p1_deck)
        p2_deck = list(p2_deck)

        # Initialize game engine and setup game
        self.engine = GameEngine()
        self.engine.setup_game(p1_deck, p2_deck)

        # Handle setup phase (both players choose active Pokemon)
        self._auto_setup()

        # Update legal actions
        self._update_legal_actions()

        observation = self._get_observation()
        info = {
            "legal_actions": [a.to_dict() for a in self._legal_actions],
            "action_mask": self._get_action_mask(),
        }

        return observation, info

    def _auto_setup(self) -> None:
        """Automatically handle the setup phase for both players."""
        # Player 1 setup
        while self.engine.state.phase == GamePhase.SETUP:
            actions = self.engine.get_legal_actions()
            if not actions:
                break

            # For now, just choose the first basic Pokemon
            action = actions[0]
            self.engine.apply_action(action)

    def step(self, action: int) -> tuple[dict, float, bool, bool, dict]:
        """Execute one step in the environment.

        Args:
            action: Integer action index.

        Returns:
            Tuple of (observation, reward, terminated, truncated, info).
        """
        # Decode action
        if action in self._index_to_action:
            game_action = self._index_to_action[action]
        else:
            # Invalid action - use first legal action or end turn
            if self._legal_actions:
                game_action = self._legal_actions[0]
            else:
                game_action = Action.end_turn()

        # Execute player 1's action
        state, reward, terminated, truncated, info = self.engine.apply_action(game_action)

        # If game is still going and it's opponent's turn, let them play
        if not terminated and state.current_player == 2:
            reward += self._play_opponent_turn()
            terminated = self.engine.state.is_game_over()

        # Handle case where player needs to choose new active
        while not terminated and self.engine.state.current_player == 1:
            p1 = self.engine.state.player1
            if not p1.has_active_pokemon() and p1.pokemon:
                # Must choose new active
                actions = self.engine.get_legal_actions()
                if actions:
                    # Auto-select first bench Pokemon as active
                    self.engine.apply_action(actions[0])
                else:
                    break
            else:
                break

        # Update legal actions
        self._update_legal_actions()

        # Get observation
        observation = self._get_observation()
        info["legal_actions"] = [a.to_dict() for a in self._legal_actions]
        info["action_mask"] = self._get_action_mask()

        return observation, reward, terminated, truncated, info

    def _play_opponent_turn(self) -> float:
        """Play the opponent's turn. Returns negative reward for damage taken."""
        cumulative_reward = 0.0

        while self.engine.state.current_player == 2 and not self.engine.state.is_game_over():
            actions = self.engine.get_legal_actions()
            if not actions:
                break

            action = self.opponent_policy(self.engine.state, actions)
            state, reward, terminated, truncated, info = self.engine.apply_action(action)

            # Flip reward (opponent's gain is our loss)
            cumulative_reward -= reward

            if terminated or action.action_type == ActionType.END_TURN:
                break

            # Handle opponent choosing new active after knockout
            if action.action_type == ActionType.ATTACK:
                break

        return cumulative_reward

    def _update_legal_actions(self) -> None:
        """Update the mapping of legal actions to indices."""
        self._legal_actions = self.engine.get_legal_actions()
        self._action_to_index = {}
        self._index_to_action = {}

        for i, action in enumerate(self._legal_actions):
            if i >= self.MAX_ACTIONS:
                break
            self._action_to_index[action] = i
            self._index_to_action[i] = action

    def _get_action_mask(self) -> np.ndarray:
        """Get a binary mask of legal actions."""
        mask = np.zeros(self.MAX_ACTIONS, dtype=np.int8)
        for action, idx in self._action_to_index.items():
            mask[idx] = 1
        return mask

    def _get_observation(self) -> dict:
        """Convert game state to observation dict."""
        state = self.engine.state
        p1 = state.player1
        p2 = state.player2

        # Get active Pokemon info
        p1_active = p1.active_pokemon
        p2_active = p2.active_pokemon

        own_hp_ratio = np.array([p1_active.current_hp / p1_active.card.hp], dtype=np.float32) if p1_active else np.array([0.0], dtype=np.float32)
        opp_hp_ratio = np.array([p2_active.current_hp / p2_active.card.hp], dtype=np.float32) if p2_active else np.array([0.0], dtype=np.float32)

        own_energy = p1_active.get_total_energy() if p1_active else 0
        opp_energy = p2_active.get_total_energy() if p2_active else 0

        return {
            "turn_count": min(state.turn_count, 31),
            "is_my_turn": 1 if state.current_player == 1 else 0,
            "first_turn": 1 if state.first_turn else 0,

            "own_prize_points": min(p1.prize_points, 3),
            "opp_prize_points": min(p2.prize_points, 3),

            "own_hand_size": min(len(p1.hand), 10),
            "own_deck_size": min(len(p1.deck), 20),
            "opp_hand_size": min(len(p2.hand), 10),
            "opp_deck_size": min(len(p2.deck), 20),

            "own_energy_attached": 1 if p1.energy_attached_this_turn else 0,
            "own_supporter_played": 1 if p1.supporter_played_this_turn else 0,

            "own_pokemon_count": min(len(p1.pokemon), 4),
            "opp_pokemon_count": min(len(p2.pokemon), 4),

            "own_active_hp_ratio": own_hp_ratio,
            "own_active_energy": min(own_energy, 9),
            "opp_active_hp_ratio": opp_hp_ratio,
            "opp_active_energy": min(opp_energy, 9),

            "action_mask": self._get_action_mask(),
        }

    def render(self) -> Optional[str]:
        """Render the current game state."""
        if self.render_mode is None:
            return None

        state = self.engine.state
        p1 = state.player1
        p2 = state.player2

        lines = []
        lines.append("=" * 50)
        lines.append(f"Turn {state.turn_count} | Player {state.current_player}'s turn")
        lines.append(f"Prize Points - P1: {p1.prize_points}/3  P2: {p2.prize_points}/3")
        lines.append("=" * 50)

        # Player 2 (opponent)
        lines.append("\n--- OPPONENT (P2) ---")
        lines.append(f"Hand: {len(p2.hand)} cards | Deck: {len(p2.deck)} cards")
        if p2.active_pokemon:
            active = p2.active_pokemon
            lines.append(f"Active: {active.card.name} ({active.current_hp}/{active.card.hp} HP)")
            lines.append(f"  Energy: {active.get_total_energy()}")
        for i, poke in enumerate(p2.bench):
            lines.append(f"Bench {i+1}: {poke.card.name} ({poke.current_hp}/{poke.card.hp} HP)")

        lines.append("\n" + "-" * 50 + "\n")

        # Player 1 (agent)
        lines.append("--- YOU (P1) ---")
        lines.append(f"Hand: {len(p1.hand)} cards | Deck: {len(p1.deck)} cards")
        if p1.active_pokemon:
            active = p1.active_pokemon
            lines.append(f"Active: {active.card.name} ({active.current_hp}/{active.card.hp} HP)")
            lines.append(f"  Energy: {active.get_total_energy()}")
            for i, attack in enumerate(active.card.attacks):
                can_use = "✓" if active.can_use_attack(i) else "✗"
                lines.append(f"  [{can_use}] {attack.name}: {attack.damage} dmg")
        for i, poke in enumerate(p1.bench):
            lines.append(f"Bench {i+1}: {poke.card.name} ({poke.current_hp}/{poke.card.hp} HP)")

        # Hand contents
        lines.append("\nHand:")
        for i, card in enumerate(p1.hand):
            lines.append(f"  [{i}] {card.name} ({card.card_type.name})")

        lines.append("\nLegal Actions:")
        for i, action in enumerate(self._legal_actions[:10]):  # Show first 10
            lines.append(f"  [{i}] {action.action_type.name}")

        lines.append("=" * 50)

        output = "\n".join(lines)

        if self.render_mode == "human":
            print(output)

        return output

    def close(self) -> None:
        """Clean up resources."""
        pass

    def get_legal_actions(self) -> list[Action]:
        """Get list of legal Action objects."""
        return self._legal_actions.copy()

    def action_to_index(self, action: Action) -> Optional[int]:
        """Convert an Action to its integer index."""
        return self._action_to_index.get(action)

    def index_to_action(self, index: int) -> Optional[Action]:
        """Convert an integer index to its Action."""
        return self._index_to_action.get(index)
