Seekdepth
=========

SeekDepth is a 3D puzzle game inspired by the feel of Minesweeper. Rotate a cube, select blocks, and clear contiguous runs to score points in a turn-based match. The game supports 1-player (AI), 2-player, and demo modes, multiplier cells, and a crumble mechanic that trims the cube over time.
 
Quick Start
-----------
- Create/activate your virtual environment.
- Install dependencies: `pip install -r requirements.txt`
- Run the game: `python3 main.py`

Controls
--------
- Arrow keys: rotate the cube
- Click: select a block (click again to clear)
- N: new game
- Shift (hold): x-ray view of cleared cells
- D: toggle removed-cell borders

How to Play
-----------
- Pick a board size and mode on the opening screen, then start a game.
- Rotate the cube to choose a face, click a block to highlight it, then click again to clear it (and any contiguous blocks behind it).
- Special multiplier blocks can extend cascades for extra points.
- The game ends when no moves remain; the higher score wins.

Project Layout
--------------
- `main.py`: App entry point, window setup, and startup behavior.
- `game/game_root.py`: Screen manager, UI layout, input, AI flow, and game loop.
- `game/board.py`: 3D rendering, selection, hit tests, and removal logic.
- `game/model.py`: Cube model, colors, multipliers, and crumble rules.
- `game/screens.py`: Opening title/new game settings screen.
- `game/widgets.py`: Score cards, multiplier cards, logo mark.
- `game/background.py`: Gradient background renderer.
- `assets/`: Reserved for images/sounds (currently empty).

Browser Build
-------------
`web/` contains a single-page Three.js build of the same game (keyboard/mouse/touch,
full parity including the AI and demo mode, glass cube by default). See `web/README.md`
for run/build, `web/AGENTS.md` for architecture and conventions, and
`web/docs/game-design.md` for the rules review:

    cd web && npm install && npm run dev
    cd web && npm run build   # static bundle in web/dist

Pushing to `main` builds and publishes it to https://sd.livive.net/ via
`.github/workflows/deploy-gh.yml`. The browser build opens on a title screen with a
How to Play panel and a guided tutorial; see `web/docs/game-design.md` for the rules
review.
