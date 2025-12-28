# Pokemon TCG Pocket Simulator

A reinforcement learning environment for Pokemon TCG Pocket using OpenAI Gymnasium.

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from ptcgp_sim import PTCGPEnv

# Create environment
env = PTCGPEnv(render_mode="human")

# Reset to start a new game
obs, info = env.reset()

# Game loop
done = False
while not done:
    # Get legal actions
    legal_actions = info.get("action_mask")

    # Sample a random legal action
    action = env.action_space.sample()
    while not legal_actions[action]:
        action = env.action_space.sample()

    # Take action
    obs, reward, terminated, truncated, info = env.step(action)
    done = terminated or truncated

    # Render (optional)
    env.render()

env.close()
```

## Features

- **Full PTCGP Battle Simulation**: 20-card decks, 3 bench slots, prize point system
- **Gymnasium Compatible**: Standard `step()`, `reset()`, `render()` API
- **Action Masking**: Only legal actions are allowed via `info["action_mask"]`
- **Custom Decks**: Supply your own decks or use built-in card database
- **Opponent Policies**: Random, rule-based, or self-play

## Game Rules

| Feature             | Value     |
| ------------------- | --------- |
| Deck size           | 20 cards  |
| Bench size          | 3 Pokemon |
| Prize points to win | 3         |
| Turn limit          | 30 (tie)  |
| First turn          | No energy |

## Project Structure

```
ptcgp_sim/
├── envs/          # Gymnasium environment
├── game/          # Core game logic
│   ├── cards.py   # Card models
│   ├── player.py  # Player state
│   ├── state.py   # Game state
│   ├── actions.py # Action definitions
│   └── engine.py  # Rules engine
├── data/          # Card database
└── utils/         # Deck utilities
```

## License

MIT
