"""Action definitions for Pokemon TCG Pocket."""

from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional


class ActionType(Enum):
    """Types of actions a player can take."""
    # Energy actions
    ATTACH_ENERGY = auto()      # Attach energy to a Pokemon

    # Card playing actions
    PLAY_POKEMON = auto()       # Play a basic Pokemon from hand to bench
    EVOLVE = auto()             # Evolve a Pokemon in play
    PLAY_TRAINER = auto()       # Play a Trainer/Supporter card
    PLAY_ITEM = auto()          # Play an Item card

    # Battle actions
    ATTACK = auto()             # Use an attack
    RETREAT = auto()            # Retreat active Pokemon

    # Turn management
    END_TURN = auto()           # End the current turn

    # Special actions
    CHOOSE_ACTIVE = auto()      # Choose new active Pokemon after knockout
    PASS = auto()               # Pass (when no valid actions)


@dataclass
class Action:
    """Represents an action a player can take.

    Attributes:
        action_type: The type of action.
        hand_index: Index of card in hand (for play actions).
        pokemon_index: Index of Pokemon in play (for target selection).
        attack_index: Index of attack to use.
        target_pokemon_index: Index of target Pokemon (for some effects).
    """
    action_type: ActionType
    hand_index: Optional[int] = None
    pokemon_index: Optional[int] = None
    attack_index: Optional[int] = None
    target_pokemon_index: Optional[int] = None

    def __hash__(self):
        return hash((
            self.action_type,
            self.hand_index,
            self.pokemon_index,
            self.attack_index,
            self.target_pokemon_index
        ))

    def __eq__(self, other):
        if not isinstance(other, Action):
            return False
        return (
            self.action_type == other.action_type
            and self.hand_index == other.hand_index
            and self.pokemon_index == other.pokemon_index
            and self.attack_index == other.attack_index
            and self.target_pokemon_index == other.target_pokemon_index
        )

    def to_dict(self) -> dict:
        """Convert action to dictionary representation."""
        return {
            "type": self.action_type.name,
            "hand_index": self.hand_index,
            "pokemon_index": self.pokemon_index,
            "attack_index": self.attack_index,
            "target_pokemon_index": self.target_pokemon_index,
        }

    @classmethod
    def attach_energy(cls, pokemon_index: int) -> "Action":
        """Create an attach energy action."""
        return cls(ActionType.ATTACH_ENERGY, pokemon_index=pokemon_index)

    @classmethod
    def play_pokemon(cls, hand_index: int) -> "Action":
        """Create a play Pokemon action."""
        return cls(ActionType.PLAY_POKEMON, hand_index=hand_index)

    @classmethod
    def evolve(cls, hand_index: int, pokemon_index: int) -> "Action":
        """Create an evolve action."""
        return cls(ActionType.EVOLVE, hand_index=hand_index, pokemon_index=pokemon_index)

    @classmethod
    def play_trainer(cls, hand_index: int) -> "Action":
        """Create a play trainer action."""
        return cls(ActionType.PLAY_TRAINER, hand_index=hand_index)

    @classmethod
    def play_item(cls, hand_index: int, pokemon_index: Optional[int] = None) -> "Action":
        """Create a play item action."""
        return cls(ActionType.PLAY_ITEM, hand_index=hand_index, pokemon_index=pokemon_index)

    @classmethod
    def attack(cls, attack_index: int) -> "Action":
        """Create an attack action."""
        return cls(ActionType.ATTACK, attack_index=attack_index)

    @classmethod
    def retreat(cls, bench_index: int) -> "Action":
        """Create a retreat action."""
        return cls(ActionType.RETREAT, pokemon_index=bench_index)

    @classmethod
    def end_turn(cls) -> "Action":
        """Create an end turn action."""
        return cls(ActionType.END_TURN)

    @classmethod
    def choose_active(cls, pokemon_index: int) -> "Action":
        """Create a choose active action."""
        return cls(ActionType.CHOOSE_ACTIVE, pokemon_index=pokemon_index)

    @classmethod
    def pass_action(cls) -> "Action":
        """Create a pass action."""
        return cls(ActionType.PASS)
