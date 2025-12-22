Please run `python3 -m py_compile main.py game/model.py game/board.py game/game_root.py game/screens.py game/widgets.py game/background.py` after every code change to check for syntax errors.

Project Overview (Seekdepth)
----------------------------
SeekDepth is a 3D puzzle game inspired by Minesweeper. Rotate a cube, select blocks, and clear contiguous runs to score points in turn-based play. The project supports AI/demo modes, multiplier cells, crumble (auto-shrink), and an opening settings screen.

Folder / File Guide
-------------------
- `main.py`: App entry point and window startup/stabilization.
- `game/model.py`: Cube model, colors, and reset logic.
- `game/board.py`: 3D rendering, selection, hit tests, and removal cascade.
- `game/game_root.py`: UI layout, input, game flow, and screen manager.
- `game/screens.py`: Opening title / new game settings screen.
- `game/widgets.py`: Score cards, multiplier cards, and logo mark.
- `game/background.py`: Background gradient renderer.
- `assets/`: Placeholder for images and sounds.
