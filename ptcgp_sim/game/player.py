"""Player state management for Pokemon TCG Pocket."""

from dataclasses import dataclass, field
from typing import Optional
import copy

from ptcgp_sim.game.cards import PokemonCard, EnergyType, Card


@dataclass
class PokemonInPlay:
    """Represents a Pokemon currently in play (active or on bench).

    Attributes:
        card: The PokemonCard this represents.
        current_hp: Current hit points remaining.
        attached_energy: Dict mapping energy type to count.
        is_active: True if this is the active Pokemon, False if on bench.
        can_evolve: Whether this Pokemon can evolve this turn.
        turn_played: The turn number when this Pokemon was put into play.
    """
    card: PokemonCard
    current_hp: int = field(init=False)
    attached_energy: dict[EnergyType, int] = field(default_factory=dict)
    is_active: bool = False
    can_evolve: bool = False
    turn_played: int = 0

    def __post_init__(self):
        self.current_hp = self.card.hp

    def get_total_energy(self) -> int:
        """Return total energy attached to this Pokemon."""
        return sum(self.attached_energy.values())

    def get_energy_of_type(self, energy_type: EnergyType) -> int:
        """Return amount of specific energy type attached."""
        return self.attached_energy.get(energy_type, 0)

    def attach_energy(self, energy_type: EnergyType) -> None:
        """Attach one energy of the given type."""
        self.attached_energy[energy_type] = self.attached_energy.get(energy_type, 0) + 1

    def can_use_attack(self, attack_index: int) -> bool:
        """Check if this Pokemon has enough energy to use the specified attack."""
        if attack_index < 0 or attack_index >= len(self.card.attacks):
            return False

        attack = self.card.attacks[attack_index]
        for energy_type, required in attack.energy_cost.items():
            if energy_type == EnergyType.COLORLESS:
                # Colorless can be paid with any type
                continue
            if self.get_energy_of_type(energy_type) < required:
                return False

        # Check if total energy meets colorless requirement
        colorless_needed = attack.energy_cost.get(EnergyType.COLORLESS, 0)
        non_colorless_required = sum(
            cost for etype, cost in attack.energy_cost.items()
            if etype != EnergyType.COLORLESS
        )
        total_available = self.get_total_energy()

        return total_available >= non_colorless_required + colorless_needed

    def take_damage(self, damage: int, attacking_type: Optional[EnergyType] = None) -> int:
        """Apply damage to this Pokemon, accounting for weakness.

        Args:
            damage: Base damage to apply.
            attacking_type: Type of the attacking Pokemon (for weakness calc).

        Returns:
            Actual damage dealt after weakness applied.
        """
        actual_damage = damage
        if attacking_type and self.card.weakness == attacking_type:
            actual_damage += 20  # Weakness is +20 in PTCGP

        self.current_hp -= actual_damage
        return actual_damage

    def is_knocked_out(self) -> bool:
        """Check if this Pokemon has been knocked out."""
        return self.current_hp <= 0

    def can_retreat(self) -> bool:
        """Check if this Pokemon has enough energy to retreat."""
        return self.get_total_energy() >= self.card.retreat_cost


@dataclass
class PlayerState:
    """Represents the state of a single player.

    Attributes:
        deck: Cards remaining in the deck.
        hand: Cards in the player's hand.
        pokemon: List of Pokemon in play (active and bench).
        discard_pile: Discarded cards.
        prize_points: Points earned from knockouts.
        energy_attached_this_turn: Whether energy was attached this turn.
        supporter_played_this_turn: Whether a supporter was played this turn.
        deck_energy_type: The energy type this player's deck generates.
    """
    deck: list[Card] = field(default_factory=list)
    hand: list[Card] = field(default_factory=list)
    pokemon: list[PokemonInPlay] = field(default_factory=list)
    discard_pile: list[Card] = field(default_factory=list)
    prize_points: int = 0
    energy_attached_this_turn: bool = False
    supporter_played_this_turn: bool = False
    deck_energy_type: EnergyType = EnergyType.COLORLESS

    @property
    def active_pokemon(self) -> Optional[PokemonInPlay]:
        """Get the currently active Pokemon, if any."""
        for poke in self.pokemon:
            if poke.is_active:
                return poke
        return None

    @property
    def bench(self) -> list[PokemonInPlay]:
        """Get all benched Pokemon."""
        return [p for p in self.pokemon if not p.is_active]

    def has_active_pokemon(self) -> bool:
        """Check if player has an active Pokemon."""
        return self.active_pokemon is not None

    def bench_size(self) -> int:
        """Return number of Pokemon on bench."""
        return len(self.bench)

    def can_bench_pokemon(self) -> bool:
        """Check if there's room on the bench (max 3)."""
        return self.bench_size() < 3

    def draw_card(self) -> Optional[Card]:
        """Draw a card from the deck. Returns None if deck is empty."""
        if not self.deck:
            return None
        card = self.deck.pop(0)
        if len(self.hand) < 10:  # Hand limit is 10
            self.hand.append(card)
        else:
            # If hand is full, card goes to discard
            self.discard_pile.append(card)
        return card

    def get_basic_pokemon_in_hand(self) -> list[tuple[int, PokemonCard]]:
        """Get indices and cards of all basic Pokemon in hand."""
        result = []
        for i, card in enumerate(self.hand):
            if isinstance(card, PokemonCard) and card.stage.name == "BASIC":
                result.append((i, card))
        return result

    def get_evolution_targets(self, pokemon_name: str) -> list[int]:
        """Get indices of Pokemon in play that can evolve into the given name."""
        targets = []
        for i, poke in enumerate(self.pokemon):
            if poke.can_evolve:
                # Check if any card in hand evolves from this Pokemon
                for hand_card in self.hand:
                    if isinstance(hand_card, PokemonCard):
                        if hand_card.evolves_from == poke.card.name:
                            targets.append(i)
                            break
        return targets

    def reset_turn_flags(self) -> None:
        """Reset per-turn flags at the start of a new turn."""
        self.energy_attached_this_turn = False
        self.supporter_played_this_turn = False
        # Allow evolution for Pokemon that were in play before this turn
        for poke in self.pokemon:
            poke.can_evolve = True

    def deep_copy(self) -> "PlayerState":
        """Create a deep copy of this player state."""
        return copy.deepcopy(self)
