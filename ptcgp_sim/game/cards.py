"""Card data models for Pokemon TCG Pocket."""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class CardType(Enum):
    """Types of cards in Pokemon TCG Pocket."""
    POKEMON = auto()
    TRAINER = auto()
    ITEM = auto()


class EnergyType(Enum):
    """Energy types in Pokemon TCG Pocket."""
    GRASS = "grass"
    FIRE = "fire"
    WATER = "water"
    ELECTRIC = "electric"
    PSYCHIC = "psychic"
    FIGHTING = "fighting"
    DARK = "dark"
    METAL = "metal"
    COLORLESS = "colorless"


class PokemonStage(Enum):
    """Evolution stages for Pokemon."""
    BASIC = auto()
    STAGE_1 = auto()
    STAGE_2 = auto()


@dataclass
class Attack:
    """Represents a Pokemon attack.

    Attributes:
        name: Name of the attack.
        damage: Base damage dealt by the attack.
        energy_cost: Dict mapping energy type to required count.
        effect: Optional effect description (for future implementation).
    """
    name: str
    damage: int
    energy_cost: dict[EnergyType, int] = field(default_factory=dict)
    effect: Optional[str] = None

    def get_total_energy_cost(self) -> int:
        """Return total energy required for this attack."""
        return sum(self.energy_cost.values())


@dataclass
class PokemonCard:
    """Represents a Pokemon card.

    Attributes:
        id: Unique identifier for the card.
        name: Name of the Pokemon.
        hp: Hit points.
        energy_type: Primary energy type of this Pokemon.
        attacks: List of attacks this Pokemon can use.
        weakness: Energy type this Pokemon is weak to (+20 damage).
        retreat_cost: Number of energy required to retreat.
        stage: Evolution stage (Basic, Stage 1, Stage 2).
        evolves_from: Name of the Pokemon this evolves from (if any).
        is_ex: Whether this is a Pokemon ex (worth 2 prize points).
    """
    id: str
    name: str
    hp: int
    energy_type: EnergyType
    attacks: list[Attack] = field(default_factory=list)
    weakness: Optional[EnergyType] = None
    retreat_cost: int = 1
    stage: PokemonStage = PokemonStage.BASIC
    evolves_from: Optional[str] = None
    is_ex: bool = False

    @property
    def card_type(self) -> CardType:
        return CardType.POKEMON

    def get_prize_points(self) -> int:
        """Return prize points awarded when this Pokemon is knocked out."""
        return 2 if self.is_ex else 1


@dataclass
class TrainerCard:
    """Represents a Trainer (Supporter) card.

    Attributes:
        id: Unique identifier for the card.
        name: Name of the trainer card.
        effect: Description of what this card does.
    """
    id: str
    name: str
    effect: str

    @property
    def card_type(self) -> CardType:
        return CardType.TRAINER


@dataclass
class ItemCard:
    """Represents an Item card.

    Attributes:
        id: Unique identifier for the card.
        name: Name of the item card.
        effect: Description of what this card does.
    """
    id: str
    name: str
    effect: str

    @property
    def card_type(self) -> CardType:
        return CardType.ITEM


# Type alias for any card type
Card = PokemonCard | TrainerCard | ItemCard
