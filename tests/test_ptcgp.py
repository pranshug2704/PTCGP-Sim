"""Tests for Pokemon TCG Pocket simulator."""

import pytest
from ptcgp_sim.game.cards import (
    PokemonCard, TrainerCard, ItemCard, Attack,
    EnergyType, PokemonStage, CardType
)
from ptcgp_sim.game.player import PlayerState, PokemonInPlay
from ptcgp_sim.game.state import GameState, GamePhase, GameResult
from ptcgp_sim.game.actions import Action, ActionType
from ptcgp_sim.game.engine import GameEngine
from ptcgp_sim.data import load_cards, get_default_deck
from ptcgp_sim.utils import validate_deck, build_random_deck


class TestCards:
    """Tests for card models."""

    def test_pokemon_card_creation(self):
        attack = Attack(
            name="Ember",
            damage=30,
            energy_cost={EnergyType.FIRE: 1}
        )
        card = PokemonCard(
            id="test-001",
            name="Test Pokemon",
            hp=60,
            energy_type=EnergyType.FIRE,
            attacks=[attack],
            weakness=EnergyType.WATER,
            retreat_cost=1,
            stage=PokemonStage.BASIC
        )

        assert card.name == "Test Pokemon"
        assert card.hp == 60
        assert card.card_type == CardType.POKEMON
        assert card.get_prize_points() == 1

    def test_pokemon_ex_prize_points(self):
        card = PokemonCard(
            id="test-ex-001",
            name="Test ex",
            hp=150,
            energy_type=EnergyType.PSYCHIC,
            is_ex=True
        )
        assert card.get_prize_points() == 2

    def test_attack_energy_cost(self):
        attack = Attack(
            name="Fire Blast",
            damage=100,
            energy_cost={EnergyType.FIRE: 2, EnergyType.COLORLESS: 1}
        )
        assert attack.get_total_energy_cost() == 3


class TestPlayer:
    """Tests for player state."""

    def test_pokemon_in_play_damage(self):
        card = PokemonCard(
            id="test-001",
            name="Test",
            hp=100,
            energy_type=EnergyType.FIRE,
            weakness=EnergyType.WATER
        )
        poke = PokemonInPlay(card=card)

        # Normal damage
        poke.take_damage(30)
        assert poke.current_hp == 70

        # Weakness damage (+20)
        poke.take_damage(30, EnergyType.WATER)
        assert poke.current_hp == 20  # 70 - (30 + 20)

    def test_pokemon_knockout(self):
        card = PokemonCard(
            id="test-001",
            name="Test",
            hp=60,
            energy_type=EnergyType.FIRE
        )
        poke = PokemonInPlay(card=card)
        poke.take_damage(60)
        assert poke.is_knocked_out()

    def test_energy_attachment(self):
        card = PokemonCard(
            id="test-001",
            name="Test",
            hp=60,
            energy_type=EnergyType.FIRE
        )
        poke = PokemonInPlay(card=card)

        poke.attach_energy(EnergyType.FIRE)
        poke.attach_energy(EnergyType.FIRE)

        assert poke.get_total_energy() == 2
        assert poke.get_energy_of_type(EnergyType.FIRE) == 2


class TestGameState:
    """Tests for game state."""

    def test_win_by_prize_points(self):
        state = GameState()
        state.phase = GamePhase.MAIN
        state.player1.prize_points = 3

        result = state.check_win_conditions()
        assert result == GameResult.PLAYER_1_WINS

    def test_turn_limit_tie(self):
        state = GameState()
        state.phase = GamePhase.MAIN
        state.turn_count = 31

        result = state.check_win_conditions()
        assert result == GameResult.TIE


class TestGameEngine:
    """Tests for game engine."""

    def test_setup_game(self):
        deck = get_default_deck()
        engine = GameEngine()
        engine.setup_game(deck, deck)

        # Both players should have 5 cards in hand
        assert len(engine.state.player1.hand) == 5
        assert len(engine.state.player2.hand) == 5

    def test_first_turn_no_energy(self):
        deck = get_default_deck()
        engine = GameEngine()
        engine.setup_game(deck, deck)

        # Auto setup
        actions = engine.get_legal_actions()
        if actions:
            engine.apply_action(actions[0])  # P1 setup
        actions = engine.get_legal_actions()
        if actions:
            engine.apply_action(actions[0])  # P2 setup

        # On first turn, should not be able to attach energy
        actions = engine.get_legal_actions()
        energy_actions = [a for a in actions if a.action_type == ActionType.ATTACH_ENERGY]
        assert len(energy_actions) == 0  # No energy on first turn


class TestDeckValidation:
    """Tests for deck validation."""

    def test_valid_deck(self):
        deck = get_default_deck()
        is_valid, errors = validate_deck(deck)
        assert is_valid, f"Default deck should be valid: {errors}"

    def test_deck_size_invalid(self):
        deck = get_default_deck()[:10]
        is_valid, errors = validate_deck(deck)
        assert not is_valid
        assert any("20 cards" in e for e in errors)

    def test_random_deck_valid(self):
        deck = build_random_deck(seed=42)
        is_valid, errors = validate_deck(deck)
        assert is_valid, f"Random deck should be valid: {errors}"


class TestCardDatabase:
    """Tests for card database."""

    def test_load_cards(self):
        cards = load_cards()
        assert len(cards) > 0
        assert "charmander-01" in cards
        assert "pikachu-01" in cards

    def test_default_deck_has_basics(self):
        deck = get_default_deck()
        basics = [c for c in deck if isinstance(c, PokemonCard) and c.stage == PokemonStage.BASIC]
        assert len(basics) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
