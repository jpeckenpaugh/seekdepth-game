Please run `python3 -m py_compile main.py game/model.py game/board.py game/ui.py` after every code change to check for syntax errors.

Project Overview (Seekdepth)
----------------------------
Seekdepth is a 3D puzzle game inspired by Minesweeper. You rotate a 10x10x10 cube, select blocks, and clear contiguous runs to score points in a two-player, turn-based match.

Folder / File Guide
-------------------
- `main.py`: App entry point and window startup/stabilization.
- `game/model.py`: Cube model, colors, and reset logic.
- `game/board.py`: 3D rendering, selection, hit tests, and removal cascade.
- `game/ui.py`: UI layout, background, score cards, and game flow.
- `assets/`: Placeholder for images and sounds.
