"""Deck building utilities for Pokemon TCG Pocket."""

import random
from typing import Optional
from collections import Counter

from ptcgp_sim.game.cards import Card, PokemonCard, PokemonStage
from ptcgp_sim.data import load_cards, get_all_pokemon, get_all_trainers, get_all_items


class DeckValidationError(Exception):
    """Raised when a deck fails validation."""
    pass


def validate_deck(deck: list[Card]) -> tuple[bool, list[str]]:
    """Validate a deck according to PTCGP rules.

    Rules:
    - Exactly 20 cards
    - Maximum 2 copies of any card (by name)
    - Must contain at least 1 basic Pokemon

    Args:
        deck: List of cards to validate.

    Returns:
        Tuple of (is_valid, list of error messages).
    """
    errors = []

    # Check deck size
    if len(deck) != 20:
        errors.append(f"Deck must contain exactly 20 cards (has {len(deck)})")

    # Check for duplicate limits
    name_counts = Counter(card.name for card in deck)
    for name, count in name_counts.items():
        if count > 2:
            errors.append(f"Too many copies of '{name}' ({count}/2 max)")

    # Check for basic Pokemon
    basics = [c for c in deck if isinstance(c, PokemonCard) and c.stage == PokemonStage.BASIC]
    if not basics:
        errors.append("Deck must contain at least 1 basic Pokemon")

    return len(errors) == 0, errors


def build_random_deck(
    energy_type: Optional[str] = None,
    include_trainers: bool = True,
    include_items: bool = True,
    seed: Optional[int] = None,
) -> list[Card]:
    """Build a random valid 20-card deck.

    Args:
        energy_type: Optional energy type to focus on (e.g., "fire").
        include_trainers: Whether to include trainer cards.
        include_items: Whether to include item cards.
        seed: Random seed for reproducibility.

    Returns:
        A valid 20-card deck.
    """
    if seed is not None:
        random.seed(seed)

    load_cards()

    deck = []
    pokemon_pool = get_all_pokemon()
    trainer_pool = get_all_trainers() if include_trainers else []
    item_pool = get_all_items() if include_items else []

    # Filter Pokemon by energy type if specified
    if energy_type:
        from ptcgp_sim.game.cards import EnergyType
        try:
            target_type = EnergyType(energy_type.lower())
            typed_pokemon = [p for p in pokemon_pool if p.energy_type == target_type]
            if typed_pokemon:
                pokemon_pool = typed_pokemon + [
                    p for p in pokemon_pool
                    if p.energy_type == EnergyType.COLORLESS
                ]
        except ValueError:
            pass

    # Ensure we have basic Pokemon
    basics = [p for p in pokemon_pool if p.stage == PokemonStage.BASIC]

    # Add 4-8 basic Pokemon (2 copies each of 2-4 different basics)
    num_basics = random.randint(2, 4)
    selected_basics = random.sample(basics, min(num_basics, len(basics)))
    for basic in selected_basics:
        deck.extend([basic, basic])  # 2 copies each

    # Add some evolution cards if available
    evolutions = [p for p in pokemon_pool if p.stage != PokemonStage.BASIC]
    for evo in evolutions:
        # Check if we have the pre-evolution
        if any(b.name == evo.evolves_from for b in selected_basics):
            if len(deck) < 14 and random.random() > 0.3:
                deck.append(evo)

    # Fill remaining slots with trainers, items, or more Pokemon
    remaining = 20 - len(deck)

    # Allocate remaining slots
    num_trainers = min(remaining // 2, len(trainer_pool) * 2) if include_trainers else 0
    num_items = min(remaining - num_trainers, len(item_pool) * 2) if include_items else 0
    num_more_pokemon = remaining - num_trainers - num_items

    # Add trainers
    for _ in range(num_trainers):
        if trainer_pool:
            card = random.choice(trainer_pool)
            deck.append(card)

    # Add items
    for _ in range(num_items):
        if item_pool:
            card = random.choice(item_pool)
            deck.append(card)

    # Add more Pokemon if needed
    for _ in range(num_more_pokemon):
        if pokemon_pool:
            card = random.choice(pokemon_pool)
            deck.append(card)

    # Trim to 20 if we went over
    deck = deck[:20]

    # Validate and fix if needed
    is_valid, errors = validate_deck(deck)
    if not is_valid:
        # Try to fix by shuffling and rebuilding
        return build_random_deck(energy_type, include_trainers, include_items)

    random.shuffle(deck)
    return deck
