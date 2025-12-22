Seekdepth
=========

Seekdepth is a 3D puzzle game inspired by the feel of Minesweeper. You rotate a 10x10x10 cube, select blocks, and clear contiguous runs to score points in a turn-based match between two players.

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

Project Layout
--------------
- `main.py`: App entry point, window setup, and startup behavior.
- `game/model.py`: Cube model and color rules.
- `game/board.py`: 3D rendering, selection, hit tests, and removal logic.
- `game/ui.py`: UI layout, background, score cards, and game flow.
- `assets/`: Reserved for images/sounds (currently empty).
