# SeekDepth — browser build

A single-page browser version of SeekDepth: a Three.js scene, a DOM/CSS shell, and the
original game rules ported from `game/model.py` and `game/game_root.py`.

The Python/Kivy app in the repo root is untouched and remains the reference build.

## Run it

```bash
cd web
npm install
npm run dev        # http://localhost:5173
```

## Build / deploy

```bash
npm run build      # type-check + bundle into web/dist
npm run preview    # serve the production build locally
```

`web/dist` is a static bundle with a relative asset base, so it can be dropped on any
static host (Netlify, Cloudflare Pages, GitHub Pages, S3). No server code, no WASM, no
special headers. Only two files matter: `index.html` and `assets/*`.

Pushing to `main` deploys the game to **https://sd.livive.net/** through
`.github/workflows/deploy-pages.yml` (build → `actions/upload-pages-artifact` →
`actions/deploy-pages`). The custom domain travels with the artifact via
`web/public/CNAME`, which Vite copies into `dist/`.

For that to work, the repository must have **Settings → Pages → Build and deployment →
Source: GitHub Actions**. While it is set to "Deploy from a branch", GitHub serves the
repository root through Jekyll and the workflow's deploy job has nowhere to publish.

## Controls

| Input | Action |
| --- | --- |
| Click a block | Select it (highlighted in the current player's colour) |
| Click it again | Clear it and every contiguous block behind it |
| Arrow keys / on-screen pad | Rotate the cube |
| Hold `Shift` | X-ray view of everything cleared so far |
| `D` | Toggle the full removed-cell history |
| `N` / `Esc` | Back to the menu |
| `1` / `2` | Menu: 1-player (vs AI) or 2-player |
| `5`–`0` | Menu: board size 5–10 |
| `S` / `Enter` | Menu: start |
| `D` | Menu: start demo mode |

Touch works the same way: tap to select, tap again to clear, use the on-screen arrows.

## What is (and isn't) different from the Kivy build

Ported one-to-one from the Python sources:

- cube model, radial shading, multiplier placement counts and density scaling
- face ownership marks, ghost outlines for cleared cells, x-ray "cleared" view
- click-to-select / click-to-clear, ray removal, multiplier cascades (2x/4x/power,
  including the perpendicular rays and the 4-step pause), scoring
- crumble frontier, turn order, win counting, endgame detection
- the AI opponent and demo mode, including its rotation/selection cadence
- the shell-by-shell cube reveal at the start of a round

Deliberately different:

- rendering is a real 3D scene (perspective camera, depth buffer, raycaster) instead of
  a painter-sorted 2D projection; the shading formula (`0.35 + 0.65 * N·L` plus a lift)
  is the same one `board.py` uses
- the settings screen and HUD are DOM/CSS rather than widgets, so they are crisp at any
  DPI and responsive down to phone widths

## Layout

```
src/game/       model.ts (cube data), geometry.ts (faces, rays, view rules),
                session.ts (turns, scoring, crumble, AI — no DOM, no Three.js)
src/render/     renderer.ts (scene, geometry building, picking, animation)
src/ui/         menu.ts, hud.ts
src/main.ts     wiring: session <-> renderer <-> UI, input, screen transitions
tests/          vitest coverage of the rule port
scripts/        Playwright smoke + play-through checks
```

`session.ts` is framework-free on purpose: `tests/session.test.ts` drives full rounds
with fake timers, and the Playwright scripts drive the real page.

## Checks

```bash
npm run test        # game-rule unit tests (vitest)
npm run build       # tsc --noEmit + bundle
npm run smoke       # headless Chrome: menu -> game -> select -> clear -> rotate -> x-ray
npm run playthrough # headless Chrome: full game to endgame, replay, AI turn, mobile layout
```

The Playwright scripts use the locally installed Google Chrome (`channel: "chrome"`), so
they need Chrome but no extra browser download. Screenshots land in the temp directory
named inside each script.
