[![Livive](docs/assets/livive-banner.png)](https://www.livive.net/)

# SeekDepth

SeekDepth is a 3D puzzle game inspired by Minesweeper. Rotate a cube, select blocks, and clear contiguous runs to score points in a turn-based match (1-player vs AI, 2-player, and demo modes).

![SeekDepth Demo](docs/assets/demos/latest/demo.gif)

## Quick Start

```bash
uv sync
uv run python main.py
```

Run tests:

```bash
uv run pytest -v
```

## Documentation

- [Gameplay, Controls & Architecture](docs/gameplay.md)
- [Browser Build (Three.js)](web/README.md) — live at https://sd.livive.net/
- [Default Configuration](config/default.toml)

-----

[![Mapped by AI-Atlas](https://getaiatlas.com/api/badge/jpeckenpaugh/seekdepth-game)](https://getaiatlas.com/projects/jpeckenpaugh/seekdepth-game)
