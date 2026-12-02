Please run `python3 -m py_compile main.py game/model.py game/board.py game/game_root.py game/screens.py game/widgets.py game/background.py` after every Python code change to check for syntax errors.

SeekDepth
=========

A 3D cascade puzzler: rotate a cube of blocks, clear runs by clicking a block twice, and
out-score a rival before the crumble erodes the board. Two builds live in this repo.

1. `web/` — **the product**: a three.js SPA published at https://sd.livive.net/.
2. `main.py` + `game/` — the original Kivy desktop app, kept as the rules reference.

Read these before changing anything:

- `web/AGENTS.md` — architecture, coordinate/rotation conventions, invariants, gotchas,
  verification steps for the web build.
- `web/docs/game-design.md` — rules review, the measured crumble problem, and a staged
  mechanics proposal (P1–P4) that is **not implemented yet**.
- `web/README.md` — run/build/deploy and controls.

Commands
--------

Web (`cd web`):

    npm install
    npm run dev         # http://localhost:5173
    npm run build       # tsc --noEmit && vite build  -> web/dist
    npm test            # 18 vitest cases (rules, tutorial setup, previews)
    npm run smoke       # headless Chrome: title -> rules -> game -> clear -> rotate -> x-ray
    npm run playthrough # headless Chrome: full game, replay, tutorial, AI, mobile

Python:

    .venv/bin/python main.py
    python3 -m py_compile main.py game/*.py   # required after every change

Deployment
----------

Push to `main` → `.github/workflows/deploy-gh.yml` builds `web/` and publishes `web/dist`
to GitHub Pages (custom domain `sd.livive.net`, carried by `web/public/CNAME`). The
workflow filters on `web/**`, `CNAME` and its own file. GitHub Pages **must** be set to
"Source: GitHub Actions"; the site is live, so a push is a release.

Hard constraints and history
----------------------------

- **KivyMD was removed deliberately** (missing dependency, `pycairo` build failure,
  `MDRaisedButton` dropped in 2.0). The Kivy app now uses plain widgets in
  `game/widgets.py`. Do not reintroduce KivyMD.
- **The cube is glass by default** (alpha 0.66 in `web/src/render/renderer.ts`). This was
  an explicit product decision by the owner, not an accident. Solid-by-default was tried
  and rejected.
- Shift was originally a "cleared cells only" wireframe that also blocked input. It is now
  a *clearer* see-through mode and never blocks play. Do not restore the old behaviour.
- The remote history was rewritten once (web → docs → web) and the workflow was renamed;
  `deploy-gh.yml` is the only Pages workflow. Don't add a second one.
- `web/` is where the game lives. `web/docs/game-design.md` is the place for rules
  proposals, not the code.

Folder / File Guide (Kivy app)
------------------------------

- `main.py`: App entry point and window startup/stabilization.
- `game/model.py`: Cube model, colors, and reset logic.
- `game/board.py`: 3D rendering, selection, hit tests, and removal cascade.
- `game/game_root.py`: UI layout, input, game flow, and screen manager.
- `game/screens.py`: Opening screen / new game settings.
- `game/widgets.py`: Score cards, multiplier cards, and logo mark (plain Kivy).
- `game/background.py`: Background gradient renderer.
- `assets/`: Placeholder for images and sounds.
