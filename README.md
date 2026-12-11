<p align="center">
  <a href="https://www.livive.net/">
    <img src="docs/assets/livive-banner.png" alt="Livive — interactive portfolio of games, AI/ML, vision, language, and dev tools" width="100%">
  </a>
</p>

# seekdepth-game

SeekDepth is a 3D cascade puzzler: rotate a cube of blocks, clear contiguous runs, chain
2x/4x multipliers, and outscore an AI or human rival before the crumble erodes the board.
Ships as a Three.js browser game plus a Python/Kivy desktop reference build.

[![CI](https://github.com/jpeckenpaugh/seekdepth-game/actions/workflows/ci.yml/badge.svg)](https://github.com/jpeckenpaugh/seekdepth-game/actions/workflows/ci.yml)
[![Deploy](https://github.com/jpeckenpaugh/seekdepth-game/actions/workflows/deploy-gh.yml/badge.svg)](https://seek-depth.net/)

**▶ [Play in the browser](https://seek-depth.net/)** — rotate the glass cube, select a
block twice, and watch the run clear.

<p align="center">
  <a href="https://seek-depth.net/">
    <img src="docs/assets/demos/latest/demo.gif" alt="SeekDepth demo: rotating the cube, selecting blocks, clearing runs, and scoring multipliers" width="100%">
  </a>
</p>
<p align="center"><sub>Live browser build · <a href="https://seek-depth.net/">Play now</a> · <a href="https://www.livive.net/p/seekdepth-game/">Livive project page</a></sub></p>

## What it is

- **3D cascade puzzle.** Rotate a cube, click a block to select it, then click again to
  clear that block and every contiguous block behind it.
- **Multiplier chains.** 2x and 4x blocks extend cascades across perpendicular rays and
  pause the clear for a four-step payoff.
- **Three ways to play.** Turn-based matches against the AI, local 2-player, and a demo
  mode, with board sizes from 5 to 10.
- **Browser-first, reference-backed.** `web/` is the product: a Three.js + TypeScript SPA
  with a glass cube, x-ray view, guided tutorial, aim previews, and a live crumble
  counter. `main.py` + `game/` preserve the original Python/Kivy rules implementation.
- **Verified.** Pytest model coverage, Vitest rule and tutorial tests, headless-Chrome
  smoke and full playthrough scripts, and CI that builds both stacks.

## Quick start

Browser build (the product):

```sh
cd web
npm install
npm run dev        # http://localhost:5173
npm test           # Vitest rule and tutorial coverage
npm run build      # type-check + bundle into web/dist
```

Python/Kivy reference build:

```sh
uv sync
uv run python main.py
uv run pytest -v
```

## Documentation

| Doc | Contents |
| --- | --- |
| [Gameplay & architecture](docs/gameplay.md) | controls, rules, Kivy project layout, browser build pointer |
| [Browser build](web/README.md) | run, build, deploy, controls, and parity notes |
| [Web architecture](web/AGENTS.md) | coordinate/rotation math, rendering invariants, gotchas |
| [Game design review](web/docs/game-design.md) | measured crumble problem and staged mechanics proposal |
| [Default configuration](config/default.toml) | board size, multipliers, and window dimensions |

## Project layout

```
web/       Three.js SPA (the product): src/, tests/, scripts/, public/
game/      Kivy desktop reference implementation
docs/      gameplay notes plus demo and banner assets
tests/     pytest coverage of the cube model
config/    default game and display settings
docker/    container build and compose setup
main.py    Kivy app entry point
```

## License

This repository does not currently ship a `LICENSE` file.

-----

[![Mapped by AI-Atlas](https://getaiatlas.com/api/badge/jpeckenpaugh/seekdepth-game)](https://getaiatlas.com/projects/jpeckenpaugh/seekdepth-game)
