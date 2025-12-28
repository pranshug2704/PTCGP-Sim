"""Card database loader and utilities."""

import json
from pathlib import Path
from typing import Optional

from ptcgp_sim.game.cards import (
    PokemonCard,
    TrainerCard,
    ItemCard,
    Attack,
    EnergyType,
    PokemonStage,
    Card,
)


# Global card registry
_cards: dict[str, Card] = {}
_loaded: bool = False


def _str_to_energy_type(s: str) -> EnergyType:
    """Convert string to EnergyType enum."""
    return EnergyType(s.lower())


def _str_to_stage(s: str) -> PokemonStage:
    """Convert string to PokemonStage enum."""
    stage_map = {
        "BASIC": PokemonStage.BASIC,
        "STAGE_1": PokemonStage.STAGE_1,
        "STAGE_2": PokemonStage.STAGE_2,
    }
    return stage_map.get(s.upper(), PokemonStage.BASIC)


def _load_attack(data: dict) -> Attack:
    """Load an Attack from JSON data."""
    energy_cost = {}
    for etype_str, count in data.get("energy_cost", {}).items():
        energy_cost[_str_to_energy_type(etype_str)] = count

    return Attack(
        name=data["name"],
        damage=data["damage"],
        energy_cost=energy_cost,
        effect=data.get("effect"),
    )


def _load_pokemon(data: dict) -> PokemonCard:
    """Load a PokemonCard from JSON data."""
    attacks = [_load_attack(a) for a in data.get("attacks", [])]

    weakness = None
    if "weakness" in data:
        weakness = _str_to_energy_type(data["weakness"])

    return PokemonCard(
        id=data["id"],
        name=data["name"],
        hp=data["hp"],
        energy_type=_str_to_energy_type(data["energy_type"]),
        attacks=attacks,
        weakness=weakness,
        retreat_cost=data.get("retreat_cost", 1),
        stage=_str_to_stage(data.get("stage", "BASIC")),
        evolves_from=data.get("evolves_from"),
        is_ex=data.get("is_ex", False),
    )


def _load_trainer(data: dict) -> TrainerCard:
    """Load a TrainerCard from JSON data."""
    return TrainerCard(
        id=data["id"],
        name=data["name"],
        effect=data["effect"],
    )


def _load_item(data: dict) -> ItemCard:
    """Load an ItemCard from JSON data."""
    return ItemCard(
        id=data["id"],
        name=data["name"],
        effect=data["effect"],
    )


def load_cards(force_reload: bool = False) -> dict[str, Card]:
    """Load all cards from the JSON database.

    Args:
        force_reload: If True, reload even if already loaded.

    Returns:
        Dict mapping card ID to Card object.
    """
    global _cards, _loaded

    if _loaded and not force_reload:
        return _cards

    # Find the cards.json file
    data_dir = Path(__file__).parent
    cards_file = data_dir / "cards.json"

    with open(cards_file, "r") as f:
        data = json.load(f)

    _cards = {}

    # Load Pokemon
    for poke_data in data.get("pokemon", []):
        card = _load_pokemon(poke_data)
        _cards[card.id] = card

    # Load Trainers
    for trainer_data in data.get("trainers", []):
        card = _load_trainer(trainer_data)
        _cards[card.id] = card

    # Load Items
    for item_data in data.get("items", []):
        card = _load_item(item_data)
        _cards[card.id] = card

    _loaded = True
    return _cards


def get_card_by_id(card_id: str) -> Optional[Card]:
    """Get a card by its ID."""
    load_cards()
    return _cards.get(card_id)


def get_all_pokemon() -> list[PokemonCard]:
    """Get all Pokemon cards."""
    load_cards()
    return [c for c in _cards.values() if isinstance(c, PokemonCard)]


def get_all_trainers() -> list[TrainerCard]:
    """Get all Trainer cards."""
    load_cards()
    return [c for c in _cards.values() if isinstance(c, TrainerCard)]


def get_all_items() -> list[ItemCard]:
    """Get all Item cards."""
    load_cards()
    return [c for c in _cards.values() if isinstance(c, ItemCard)]


def get_default_deck() -> list[Card]:
    """Get a default 20-card deck for testing.

    Returns:
        A balanced deck with Pokemon, Trainers, and Items.
    """
    load_cards()

    deck = []

    # Add Pokemon (12 cards - 2 of each basic + evolution lines)
    basics = ["charmander-01", "squirtle-01", "bulbasaur-01", "pikachu-01", "eevee-01", "geodude-01"]
    for card_id in basics:
        card = get_card_by_id(card_id)
        if card:
            deck.append(card)
            deck.append(card)  # 2 copies

    # If we have too many, trim
    if len(deck) > 12:
        deck = deck[:12]

    # Add some evolutions
    evolutions = ["charmeleon-01", "wartortle-01", "ivysaur-01", "raichu-01"]
    for card_id in evolutions:
        card = get_card_by_id(card_id)
        if card and len(deck) < 16:
            deck.append(card)

    # Add trainers and items to reach 20
    trainers = ["professor-research-01", "professor-research-01"]
    items = ["potion-01", "potion-01"]

    for card_id in trainers + items:
        card = get_card_by_id(card_id)
        if card and len(deck) < 20:
            deck.append(card)

    return deck
