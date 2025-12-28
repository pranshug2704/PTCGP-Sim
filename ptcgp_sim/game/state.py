"""Game state container for Pokemon TCG Pocket."""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional
import copy

from ptcgp_sim.game.player import PlayerState


class GamePhase(Enum):
    """Phases of a Pokemon TCG Pocket game."""
    SETUP = auto()           # Initial setup phase
    DRAW = auto()            # Draw phase (automatic)
    MAIN = auto()            # Main phase (play cards, attach energy)
    ATTACK = auto()          # Attack declaration
    BETWEEN_TURNS = auto()   # Transition between turns
    GAME_OVER = auto()       # Game has ended


class GameResult(Enum):
    """Possible game outcomes."""
    ONGOING = auto()
    PLAYER_1_WINS = auto()
    PLAYER_2_WINS = auto()
    TIE = auto()


@dataclass
class GameState:
    """Complete state of a Pokemon TCG Pocket game.

    Attributes:
        player1: State of player 1.
        player2: State of player 2.
        current_player: Which player's turn it is (1 or 2).
        turn_count: Current turn number (each player's turn counts as 1).
        phase: Current game phase.
        result: Game result (ongoing, win, tie).
        first_turn: Whether this is the very first turn (no energy generated).
    """
    player1: PlayerState = field(default_factory=PlayerState)
    player2: PlayerState = field(default_factory=PlayerState)
    current_player: int = 1
    turn_count: int = 1
    phase: GamePhase = GamePhase.SETUP
    result: GameResult = GameResult.ONGOING
    first_turn: bool = True

    # Game constants
    MAX_TURNS: int = 30
    PRIZE_POINTS_TO_WIN: int = 3
    MAX_BENCH_SIZE: int = 3
    STARTING_HAND_SIZE: int = 5
    DECK_SIZE: int = 20
    HAND_LIMIT: int = 10

    def get_current_player_state(self) -> PlayerState:
        """Get the state of the current player."""
        return self.player1 if self.current_player == 1 else self.player2

    def get_opponent_state(self) -> PlayerState:
        """Get the state of the opponent."""
        return self.player2 if self.current_player == 1 else self.player1

    def switch_player(self) -> None:
        """Switch to the other player's turn."""
        self.current_player = 2 if self.current_player == 1 else 1
        self.turn_count += 1
        self.first_turn = False
        self.get_current_player_state().reset_turn_flags()

    def is_game_over(self) -> bool:
        """Check if the game has ended."""
        return self.phase == GamePhase.GAME_OVER

    def check_win_conditions(self) -> GameResult:
        """Check all win conditions and return the game result.

        Win conditions:
        1. A player reaches 3 prize points
        2. A player has no Pokemon in play after a knockout
        3. Turn limit reached (tie)
        """
        # Check prize point victory
        if self.player1.prize_points >= self.PRIZE_POINTS_TO_WIN:
            return GameResult.PLAYER_1_WINS
        if self.player2.prize_points >= self.PRIZE_POINTS_TO_WIN:
            return GameResult.PLAYER_2_WINS

        # Check turn limit (tie takes precedence if reached)
        if self.turn_count > self.MAX_TURNS:
            return GameResult.TIE

        # Check no Pokemon left (only after turn limit check)
        if not self.player1.pokemon and self.phase != GamePhase.SETUP:
            return GameResult.PLAYER_2_WINS
        if not self.player2.pokemon and self.phase != GamePhase.SETUP:
            return GameResult.PLAYER_1_WINS

        return GameResult.ONGOING

    def deep_copy(self) -> "GameState":
        """Create a deep copy of the game state."""
        return copy.deepcopy(self)

    def to_observation(self, perspective: int = 1) -> dict:
        """Convert game state to an observation dictionary.

        Args:
            perspective: Which player's perspective (1 or 2).

        Returns:
            Dict containing observable game state from that player's view.
        """
        own_state = self.player1 if perspective == 1 else self.player2
        opp_state = self.player2 if perspective == 1 else self.player1

        return {
            "turn_count": self.turn_count,
            "current_player": self.current_player,
            "is_my_turn": self.current_player == perspective,
            "phase": self.phase.name,
            "first_turn": self.first_turn,

            # Own state (full visibility)
            "own_prize_points": own_state.prize_points,
            "own_hand_size": len(own_state.hand),
            "own_deck_size": len(own_state.deck),
            "own_hand": [self._card_to_dict(c) for c in own_state.hand],
            "own_pokemon": [self._pokemon_in_play_to_dict(p) for p in own_state.pokemon],
            "own_energy_attached": own_state.energy_attached_this_turn,
            "own_supporter_played": own_state.supporter_played_this_turn,
            "own_deck_energy_type": own_state.deck_energy_type.value,

            # Opponent state (limited visibility)
            "opp_prize_points": opp_state.prize_points,
            "opp_hand_size": len(opp_state.hand),
            "opp_deck_size": len(opp_state.deck),
            "opp_pokemon": [self._pokemon_in_play_to_dict(p) for p in opp_state.pokemon],
        }

    def _card_to_dict(self, card) -> dict:
        """Convert a card to a dictionary representation."""
        from ptcgp_sim.game.cards import PokemonCard, TrainerCard, ItemCard

        base = {
            "id": card.id,
            "name": card.name,
            "type": card.card_type.name,
        }

        if isinstance(card, PokemonCard):
            base.update({
                "hp": card.hp,
                "energy_type": card.energy_type.value,
                "stage": card.stage.name,
                "attacks": [
                    {"name": a.name, "damage": a.damage, "cost": a.get_total_energy_cost()}
                    for a in card.attacks
                ],
                "retreat_cost": card.retreat_cost,
                "is_ex": card.is_ex,
            })

        return base

    def _pokemon_in_play_to_dict(self, poke) -> dict:
        """Convert a PokemonInPlay to a dictionary representation."""
        return {
            "card": self._card_to_dict(poke.card),
            "current_hp": poke.current_hp,
            "max_hp": poke.card.hp,
            "is_active": poke.is_active,
            "attached_energy": {k.value: v for k, v in poke.attached_energy.items()},
            "total_energy": poke.get_total_energy(),
            "can_retreat": poke.can_retreat(),
        }
