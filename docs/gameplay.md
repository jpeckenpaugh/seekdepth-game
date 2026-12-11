# Gameplay & Architecture

## Controls

- **Arrow keys**: Rotate the cube
- **Click**: Select a block (click again to clear)
- **N**: New game
- **Shift (hold)**: X-ray view of cleared cells
- **D**: Toggle removed-cell borders

## How to Play

- Pick a board size and mode on the opening screen, then start a game.
- Rotate the cube to choose a face, click a block to highlight it, then click again to clear it (and any contiguous blocks behind it).
- Special multiplier blocks can extend cascades for extra points.
- The game ends when no moves remain; the higher score wins.

## Project Layout

- `main.py`: App entry point, window setup, and startup behavior.
- `game/game_root.py`: Screen manager, UI layout, input, AI flow, and game loop.
- `game/board.py`: 3D rendering, selection, hit tests, and removal logic.
- `game/model.py`: Cube model, colors, multipliers, and crumble rules.
- `game/screens.py`: Opening title/new game settings screen.
- `game/widgets.py`: Score cards, multiplier cards, logo mark.
- `game/background.py`: Gradient background renderer.
- `config/default.toml`: Default game and display configuration.

## Browser Build

`web/` contains a single-page Three.js build of the same game (keyboard/mouse/touch, full parity including the AI and demo mode, glass cube by default). See [web/README.md](../web/README.md) for run/build, [web/AGENTS.md](../web/AGENTS.md) for architecture and conventions, and [web/docs/game-design.md](../web/docs/game-design.md) for the rules review:

```bash
cd web && npm install && npm run dev
cd web && npm run build   # static bundle in web/dist
```

Pushing to `main` builds and publishes it to https://seek-depth.net/ via `.github/workflows/deploy-gh.yml`.
