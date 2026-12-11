# SeekDepth — browser build

A single-page browser version of SeekDepth: a Three.js scene, a DOM/CSS shell, and the
original game rules ported from `game/model.py` and `game/game_root.py`. The cube is glass
by default so you can read the inside while you play.

The Python/Kivy app in the repo root is untouched and remains the reference build.

**Working on this build?** Read [`AGENTS.md`](AGENTS.md) first — conventions, coordinate
math, rendering invariants and the verification steps. Rules analysis and proposals live
in [`docs/game-design.md`](docs/game-design.md).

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

Pushing to `main` deploys the game to the GitHub Pages origin at
**https://sd.livive.net/** through `.github/workflows/deploy-gh.yml` (build →
`actions/upload-pages-artifact` → `actions/deploy-pages`). The public URL is
**https://seek-depth.net/**, served through the Cloudflare Worker in
`cloudflare/worker.js`, which proxies to that origin. The custom domain travels
with the artifact via `web/public/CNAME`, which Vite copies into `dist/`.

For that to work, the repository must have **Settings → Pages → Build and deployment →
Source: GitHub Actions**. While it is set to "Deploy from a branch", GitHub serves the
repository root through Jekyll and the workflow's deploy job has nowhere to publish.

Live build check: fetch the site and compare the hashed `assets/index-*.js` name with a
local `npm run build`. Pages caches HTML for ~10 minutes, so a stale page right after a
deploy is normal.

## Game events

The game emits optional `seekdepth:event` CustomEvents on `window` for observers
such as the INDEX avatar. Nothing needs to listen: the game remains fully
playable without any subscriber. The event detail is versioned:

```js
{ v: 1, type, at, data }
```

Current types are `session.start`, `turn.start`, `move.complete`,
`multiplier.trigger`, `board.crumble`, `game.over`, `autoplay.start`,
`autoplay.stop`, and `autoplay.input`. Autoplay input events describe the
controller gestures INDEX should animate: `press` or `rotate-left`,
`rotate-right`, `rotate-up`, `rotate-down`. The `game.over` payload includes
`winner`, `humanPlayer`, `result`, scores, and round stats.

The game also exposes an optional controller for observers:

```js
window.seekdepth.control.startAutoplay(60); // drive player 1 for up to 60s
window.seekdepth.control.stopAutoplay("user");
window.seekdepth.control.isAutoplaying();
```

Autoplay only runs during a 1-player game, waits for the human’s turn and any
animations to settle, and stops automatically on user input, timeout, screen
change, or game over.

A separate action surface lets an observer drive the UI without DOM clicks:

```js
window.seekdepth.actions.openRules();
window.seekdepth.actions.startQuickGame();
window.seekdepth.actions.startTutorial();
window.seekdepth.actions.takeWheel(60);
window.seekdepth.actions.getScreen();
```

## Controls

| Input | Action |
| --- | --- |
| Click a block | Select it (highlighted in the current player's colour, with the run outlined) |
| Click it again | Clear it and every contiguous block behind it |
| Arrow keys / on-screen pad | Rotate the cube |
| Hold `Shift` / `X` / eye button | See through the cube (you can still click) |
| `D` | Toggle the full removed-cell history |
| `?` / `H` | How to Play |
| `N` / `Esc` | Back to the menu |
| `1` / `2` | Setup: 1-player (vs AI) or 2-player |
| `5`–`0` | Setup: board size 5–10 |
| `S` / `Enter` | Start (title or setup) |
| `D` | Setup: start demo mode |
| `T` | Title: run the tutorial |

Touch works the same way: tap to select, tap again to clear, use the on-screen arrows.

The game opens on a title screen; **How to Play** explains the rules and **Tutorial** runs
a guided eight-step round on a 3×3 cube (rotate → select → clear → multipliers → crumble).
Aim previews and the crumble counter are always on screen during a match.

## Design notes

`docs/game-design.md` is a rules review: what the current mechanics reward, the measured
problem (a round throws away ~40% of the cube unscored), and a staged proposal
(visible multipliers that multiply points, depth scoring, fracture blocks, a move budget).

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
                session.ts (turns, scoring, crumble, AI, tutorial mode — no DOM, no Three.js)
src/render/     renderer.ts (scene, geometry building, picking, preview, animation)
src/ui/         title/setup screens, menu.ts, hud.ts, rules modal, tutorial coach
src/main.ts     wiring: session <-> renderer <-> UI, input, screen transitions
docs/           game-design.md (rules review and proposal)
tests/          vitest coverage of the rule port and the tutorial setup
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
