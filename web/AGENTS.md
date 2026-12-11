# SeekDepth web build — agent notes

The live game: **https://seek-depth.net/** (`web/src`, three.js SPA, built by Vite).
This file is the grounding doc for anyone (human or agent) changing it. Read it before
touching the renderer, the rules, or the deploy.

Stack: three 0.187, Vite 8, TypeScript 5.9, Vitest 5, Playwright 1.65 (uses your installed
Chrome via `channel: "chrome"` — no browser download).

---

## 1. Shape of the app

```
DOM buttons ──► Menu / Rules / Coach ──┐
                                       ├─► main.ts  (screen state + input)
GameSession (rules, no DOM/three) ◄────┘        │
        │ SessionView callbacks                 │
        ├──► BoardRenderer (three.js)           │
        └──► Hud (DOM)                          ▼
                                          window.__seekdepth (debug API)
```

- `src/game/session.ts` owns **all** rules: turns, scoring, removal cascades, multipliers,
  crumble, AI, tutorial mode. It must stay free of DOM and three.js imports so
  `tests/session.test.ts` can drive whole rounds with fake timers.
- `src/main.ts` is the only module that knows about both the session and the renderer. It
  owns the screen state (`title | setup | game | tutorial`), input, and the view adapter.
- `src/render/renderer.ts` owns scene, geometry, picking, animation and the aim preview.
- `src/ui/*` is DOM only: menu (setup), hud, rules modal, tutorial coach.

If you need a rule change, change `session.ts` **and** the matching Python in
`game/model.py` / `game/game_root.py` / `game/board.py`, or document the divergence in
`docs/game-design.md`.

---

## 2. Non-negotiables

1. **The cube is glass by default** (`SHELL_ALPHA = 0.66`). This is an explicit product
   decision. Do not revert to opaque.
2. **Shift/X/eye never hide the cube.** They push alpha to `XRAY_ALPHA` (0.22) and show the
   frame grid. The old "cleared-cells-only wireframe" is gone; don't restore it.
3. **Play is always allowed while see-through.** Input is gated only by
   `session.canInteract()`.
4. **`session.ts` stays framework-free** and covered by Vitest.
5. **Pushing `main` is a release** — it deploys to the live site (see §9).

---

## 3. Coordinates, faces and rotation (read this twice)

- Every cube array is indexed **`[z][y][x]`** (planes of rows of cells), exactly like the
  Python model. `alive[z][y][x]`, `cellTypes[z][y][x]`, `faceMarks[z][y][x][face]`.
- A cell `(x,y,z)` occupies the unit cube `[x,x+1] × [y,y+1] × [z,z+1]`. Geometry is
  translated by `-size/2` so the cube is centred on the origin.
- `FACE_DEFS` order **is** the `faceMarks` index:

  | idx | normal | meaning |
  |---|---|---|
  | 0 | `(0,0,-1)` | front (the face you start looking at) |
  | 1 | `(0,0,1)` | back |
  | 2 | `(-1,0,0)` | left |
  | 3 | `(1,0,0)` | right |
  | 4 | `(0,-1,0)` | top (screen-up) |
  | 5 | `(0,1,0)` | bottom |

- Model `+y` renders **downward**: the initial view basis is `front=(0,0,1)`,
  `up=(0,-1,0)`, `right=(1,0,0)`.
- The cube's orientation is a quaternion built from the matrix whose **rows** are
  `(right, up, -front)` and applied to the whole `cubeGroup`. That is the same mapping
  `board.py` does by projecting with dot products.
- Rotations: axis = `up` for left/right, `right` for up/down, angle ±90°. It is a
  **model-space (local) rotation**, so the renderer does `quaternion.multiply(qDelta)`.
  The basis vectors are only updated **after** the 0.25 s tween finishes, in the callback.
- `pick()` returns `{cell, normal}` where `normal` is the clicked face's outward normal;
  the removal ray goes along **`-normal`** (into the cube). With the default view the
  visible face is the `z = 0` plane, so a centre click returns `normal = (0,0,-1)`.

---

## 4. Rendering

- Solid geometry contains **only exposed faces** (a face adjacent to air), with per-face
  vertex colours from `model.colors` (radial grey ramp). Fragment shader:
  `color = base * (0.35 + 0.65*NdotL) + 0.19*brightness` with the light fixed in view
  space, so it matches `board.py`'s `_apply_light`.
- **Glass is two meshes sharing one geometry**: `BackSide` (renderOrder 1) then
  `FrontSide` (renderOrder 2), both `transparent` with `depthWrite = false`. That is what
  lets interior walls read through the shell. `SHELL_ALPHA` / `XRAY_ALPHA` live at the top
  of `renderer.ts`; `setShellAlpha(a)` toggles the material state.
- Picking raycasts only the **front-side** mesh; `quads[faceIndex >> 1]` maps a hit back to
  `{cell, normal}` (each quad is two triangles). Never raycast the back mesh.
- Overlays (all children of `cubeGroup`):

  | overlay | depthTest | renderOrder | notes |
  |---|---|---|---|
  | solid front / back | — | 2 / 1 | glass, no depth write |
  | face outlines | — | 0 | per-face lines, player colour for marked faces |
  | ghosts (removed cells) | on | 3 | inset 0.06 boxes, fills when triggered/x-ray |
  | frame grid | on | 0 | x-ray only |
  | aim preview | **off** | 4 | inset 0.08 run outlines, draws through the cube |
  | selection box | on | — | 1.06 fill + 1.08 edges, pulses |
  | hover box | on | — | 1.02 edges |

- The preview is the answer to "how deep is this click": `session.previewCells(cell,
  normal)` + `session.pendingClearCells` for a committed selection. Both are outlined and
  the DOM tooltip shows `Clears N blocks`.
- Camera: perspective 40°, fitted so the cube fills ~90 % of the width or ~70 % of the
  height, plus `setFrame(distanceScale, bias)` (the tutorial uses `1.35, 0.1` to make room
  for the coach) and a view group pitched 20° with a ±5° per-player yaw.
- Debug: append `?normals` to the URL to render `MeshNormalMaterial` instead of the shell
  shader (useful when a face looks wrong).

---

## 5. Rules as implemented (and the known design problem)

- Click a block → selects it. Click again → clears that block and the contiguous run
  behind it (direction `-normal`), 50 ms per cell.
- +1 point per cleared block to the player who cleared it. Turns alternate.
- Multiplier cells (2x, 4x, 2xP, 4xP) are invisible until cleared; clearing one triggers
  perpendicular runs (4x also along `up`; "P" variants ignore gaps). They do **not**
  multiply points despite the name.
- Crumble: every `crumbleRate` turns, the outer corner frontier is deleted — **without
  scoring**. `session.crumbleIn` drives the countdown chip.
- Round ends when the cube is empty; highest score wins.

**Measured issue:** on a 5³ round, 73 of 125 blocks are scored and the other 52 are deleted
by the crumble unscored. The game is therefore mostly a race against a deletion timer with
little information and no risk. `docs/game-design.md` has the full analysis and a staged
proposal (P1 visible + point-multiplying specials, P2 depth scoring, P3 fractures,
P4 move budget). **None of P1–P4 is implemented** — do not assume they are.

`session.stats` (`removals`, `multipliers`, `crumbles`, `rotations`, `turns`) exists for
UI/tutorial feedback; keep it updated if you add a rule path.

---

## 6. Screens, DOM and input

- App screens: `title` → `setup` (`#menu`) → `game`; `tutorial` is game + coach. `main.ts`
  functions: `showTitle()`, `showSetup()`, `startRound()`, `startTutorial()`.
- `body` classes drive layout/animation: `playing`, `tutorial`, `gameover`, `demo`.
- Screen transitions are the `.screen` / `.screen.hidden` CSS pair; the canvas fades in with
  `body.playing`.
- Key ids: `#board`, `#title`, `#menu`, `#hud`, `#rules`, `#coach`, `#splash`,
  `#play-btn`, `#howto-btn`, `#tutorial-btn`, `#setup-back`, `#start-btn`, `#demo-btn`,
  `#size-row`, `#mode-row`, `#crumble-row`, `#density-row`, `#multiplier-toggle`,
  `#banner`, `#view-chip`, `#crumb-chip`, `#help-btn`, `#xray-btn`, `#preview-tip`,
  `#rotate-controls`, `#endgame`, `#again-btn`, `#menu-btn`.
- Setup state lives in `MenuState` (`src/ui/menu.ts`): `{size, mode, multipliers, density,
  crumble}` and is passed straight into `session.startGame/startDemo`.
- Keyboard: title `Enter/S` → setup, `H/?` rules, `T` tutorial; setup `1/2`, `5–0`, `S`,
  `D`, `Esc`; game arrows rotate, `Shift` hold-to-clarify, `X` pin clarify, `D` history,
  `N/Esc` menu, `?`/`H` rules. All handlers are in `main.ts`.
- The HUD shows both players (P2 is labelled "Computer" in 1-player mode), multiplier
  counts, the view name and the crumble countdown.

---

## 7. Tutorial

- `src/ui/tutorial.ts` holds 8 steps; each has an optional `done(session)` predicate.
- `start()` calls `session.startTutorial()`: a deterministic 3-cube (no shell animation,
  one hand-placed 2x at `[z=1][y=1][x=1]`, human starts, crumble after 2 turns, no AI).
- It polls every 180 ms. `baseline` is the stats snapshot taken on entering a step; a step
  auto-advances only if it became true *after* entry (`autoArmed`), so text is never
  skipped. Every step always has a **Next** button, and **Exit tutorial** lands on setup.
- To add a step: append to `steps`, give it `done()` if it should auto-advance, and keep the
  copy short. Test it with `npm run playthrough`, which walks rotate → select → clear and
  asserts the step counter moved.
- Coach framing: `renderer.setFrame(1.35, 0.1)` while the tutorial is active.

---

## 8. Verifying a change

```bash
cd web
npx tsc --noEmit
npm test              # 18 vitest cases
npm run build
npm run smoke         # title→rules→setup→game→clear→rotate→x-ray (+click while glassy)
npm run playthrough   # full round→endgame→replay→tutorial→AI→mobile layout
```

- The Playwright scripts spawn `vite preview` themselves on ports 4179/4185 with
  `--host 127.0.0.1`; they need `npm run build` first.
- `waitForSelector("#splash.done")` must pass `{ state: "attached" }` — the splash is
  `visibility: hidden` when done, so the default "visible" never matches.
- Screenshots land in the OS temp dir printed in each script. Look at them: several "bugs"
  in this project were only visible in a screenshot.
- Debug handle in the page: `window.__seekdepth` → `session()`, `renderer`, `menu`, `rules`,
  `tutorial`, `screen()`, `selectableCells()`.
- If you touch Python, run the `py_compile` command from the repo-root `AGENTS.md`.

---

## 9. Deployment

- `.github/workflows/deploy-gh.yml`: on push to `main` (paths `web/**`, `CNAME`, the
  workflow itself) or manual dispatch → `npm ci && npm run build` → upload `web/dist` →
  `actions/deploy-pages`.
- GitHub Pages source **must** be "GitHub Actions". Custom domain is configured in repo
  settings; `web/public/CNAME` carries it into the artifact.
- Static, relative `base: "./"`, no server, no WASM, no special headers. `web/dist` is
  ignored by git.
- Deploy takes ~1–3 minutes. Verify by fetching the live page and comparing the hashed
  bundle name (`assets/index-*.js`) against a local `npm run build`.
- Pages caches HTML for ~10 minutes; a stale page right after deploy is normal.
- **Do not add a second Pages workflow.** `deploy-gh.yml` is the only one.

---

## 10. Gotchas

- `session.showClearedOnly` is a historical name: it now means "clearer glass", not
  "hide the cube and show only cleared cells". Game over sets it true for the finale.
- `renderer.setBoard()` is called on every `boardChanged` and **rebuilds all geometry**.
  Keep the build O(exposed faces); don't add per-frame rebuilds.
- The aim preview and ghosts use `depthTest: false` on purpose so they read through the
  glass. Don't "fix" that.
- Glass rendering is order-dependent (two passes, no depth write). If you add a new
  transparent overlay, give it an explicit `renderOrder` and expect blending, not occlusion.
- `session.ts` has no `window`/`document`; adding one breaks the Vitest suite.
- Vitest runs with fake timers in most session tests; new timers must go through
  `this.after(...)` so they can be advanced/cleared.
- The tutorial's deterministic cube is only deterministic in `startTutorial()`; a normal
  game still uses `Math.random` placement.
- `prefers-reduced-motion` disables CSS animation; the 3D tweens are not gated yet.

---

## 11. Backlog

Not implemented, in rough priority order (see `docs/game-design.md` for reasoning):

1. **P1** — specials visible on exposed faces, and actually multiplying the run's points;
   rename the HUD card to "Specials". This is what would make the glass cube worth looking
   into.
2. **P2** — depth scoring (`1 + layer`) so rotation becomes a strategy.
3. **P3** — visible fracture blocks that end a run and cost points (the missing risk).
4. **P4** — per-player move budget so the round ends on purpose, not on erosion.
5. Audio (procedural WebAudio, no assets yet), settings persistence (`localStorage`),
   share-link seeds for the multiplier layout.

---

## 12. Decision log

- **2026-12-02** — Removed KivyMD from the Python app; plain Kivy widgets.
- **2026-12-02** — Added the three.js web build (`web/`); full rules parity.
- **2026-12-02** — Title screen, How to Play, 8-step interactive tutorial, aim preview,
  crumble/view chips; rules unchanged.
- **2026-12-02** — Real see-through: two-pass glass, playable while glassy, eye button +
  `X` for touch/desktop.
- **2026-12-02** — Glass made the **default** (0.66) on the owner's instruction; Shift/X/eye
  now mean "clearer", not "on".
- **2026-12-02** — Deploy workflow fixed after rename; live bundle verified at
  https://seek-depth.net/.
