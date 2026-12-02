# SeekDepth — design review

Reviewed against the current rules as implemented in `src/game/session.ts` (a direct port
of `game/game_root.py`). Measurements below come from simulated rounds in
`tests/session.test.ts` and from the Playwright play-through.

## 1. What the game is right now

A cube of blocks. Two players alternate turns.

| Element | Current behaviour |
| --- | --- |
| Move | Click a block on the visible face, click again → clear that block and every alive block directly behind it (one ray to the far side). |
| Choice | Which block on the visible face to click. Every block is legal, always. |
| Information | You can see the current face and the outer silhouette. You cannot see how deep a run goes, what is behind the face, or where multipliers are. |
| Score | +1 per block removed, awarded to whoever removed it. |
| Multipliers | Invisible blocks that, when removed, clear an extra cross-shaped run for the current player and increment a per-player counter. They do not multiply anything. |
| Clock | Every *N* turns the outer corners (then the next shell) crumble away. Crumbled blocks score for nobody. |
| End | When the cube is empty. Highest score wins. |

## 2. The measurements that matter

Playing a full 5×5×5 round with crumble every 3 turns:

```
alive at end: 0
blocks scored: 73 of 125
points that simply vanished: 52
```

The crumble is not a pressure valve on a scoring race — **it is the thing that ends the
round**, and it deletes most of the board before either player can reach it. A 10-cube
behaves the same way, just slower.

So the round is: click exposed blocks in whatever order, watch a large share of the cube
evaporate, and finish with a score difference that came mostly from where the invisible
multipliers happened to be.

## 3. Diagnosis

Four things are missing, in order of impact:

1. **No decision with a cost.** Every click is legal, free, and reversible in the sense
   that nothing bad can happen. There is nothing to weigh, so there is nothing to be good at.
2. **No information.** Run depth is invisible until you commit, multipliers are invisible
   until they fire. Outcomes feel arbitrary because they *are* arbitrary.
3. **No risk.** Nothing is ever lost by choosing badly. Minesweeper works because a wrong
   guess costs you; this has no equivalent.
4. **No tension at the end.** The board clears itself; the last turns are mopping up.

The name "multiplier" is also actively misleading: the cells trigger extra clears, they do
not multiply points.

That is why it reads as a well-made toy rather than a game. The cube, the cascade feel and
the turn ritual are all good raw material — they just have no stake attached.

## 4. Ruleset proposal

Ordered so that each step is small and independently testable. **P0 is what shipped with
this review**; P1–P3 are recommendations, not implemented.

### P0 — make the existing game legible (done)

- Title screen, How to Play, and an interactive 8-step tutorial on a 3-cube.
- Aim preview: hovering a block outlines the whole run and shows "clears N blocks"; a
  selected block keeps that preview visible until you commit.
- Crumble countdown chip ("Crumble in 2 turns"), view chip ("Left view").
- See-through: hold Shift, press X, or tap the eye button to turn the shell to glass and
  read the interior. Clicks still work while it is see-through, and the eye is always
  visible so touch players get it too.
- In-game `?` opens the rules; scores and multiplier counts stay on screen.

This does not change balance. It does remove the "what am I even looking at" problem.

Note on transparency: the shell ships as glass by default (`SHELL_ALPHA = 0.66` in
`renderer.ts`), because seeing the inside is the point of a 3D cube. The cost, measured on
a 6-cube with cavities: the face gradient is softer and interior grid lines double up, so
the near face is slightly less crisp than an opaque cube. The run preview still does the
precise "how deep is this click" job, and the x-ray view (`0.22`) is one keypress/tap
away when you need to read the interior clearly. If playtests say faces are too washed
out, raise `SHELL_ALPHA` towards `0.8` — it is a single constant.

### P1 — make multipliers real (highest value, ~1 day)

1. **Visible on exposed faces.** Draw a multiplier block with its type colour as soon as it
   is on the surface you can see. Hidden information becomes a scouting decision: rotate to
   find the 4x before your rival does.
2. **Multiply the run.** 2x doubles the points of the run that clears it; 4x quadruples.
   Power variants keep the gap-ignoring cascade and add +1 per extra block. Now the name is
   true, and hunting has a payoff.
3. Rename the HUD card to "Specials" and show the four types with their icons.

Expected effect: players start choosing between "take the safe 3-block run now" and
"rotate to reach the 2x".

### P2 — give depth a value (rotation becomes a strategy)

Score a block by how deep it sits from the surface it was cleared from:

```
points = 1 + layer            // layer 0 = surface, up to size-1 at the core
```

or, simpler to read: `outer ring = 1, everything else = 2`.

Now rotating to a fresh face is not just "where are blocks left" — it is a decision about
which faces you are willing to expose, because deeper blocks are worth more and only one
player gets each run.

### P3 — add one real risk (this is what makes it a game)

Add **fracture** blocks: visible, marked with a crack, that end the run when hit.

- They are placed like multipliers and are *always visible on the surface*.
- Clearing a run that passes through a fracture removes the blocks before it, then stops,
  and costs the player 2 points.
- They never move, so they become shared terrain both players route around.

Why this and not hidden mines: a hidden mine is a coin flip, a visible fracture is a
choice. It creates the moment the game is currently missing — "that run is worth 6 but
there is a crack two blocks in; do I take it or rotate?"

### P4 — end with intent, not erosion

Pick one:

- **Move budget (recommended).** Each player gets `moves = cube size` turns. The crumble
  still runs, so the board shrinks while the move supply runs out. When moves are gone the
  round ends and the remaining cube is scored as *nobody's*. This makes the clock and the
  score race the same thing, and stops the "wait for it to empty" ending.
- **Shared clock + bonus.** Crumble continues, but the player who triggers the final
  crumble that empties the cube gets a 10-point finish bonus. Cheap to implement.

Also worth adding: a one-line "why" after each turn ("P2 took a 4-block run through a 2x").
Feedback is what makes a turn feel chosen.

## 5. Suggested v2 spec (one page)

```
Cube:            7 x 7 x 7 (10 is a long round; 5 is a demo)
Players:         2, alternating, local hotseat or AI
Moves:           7 per player (size-matched), then the round ends
Score per block: 1 on the outer shell, 2 inside
Multiplier:      run through a 2x = double the run's points; 4x = quadruple
                 power variants also ignore gaps, +1 per skipped-gap block
Fracture:        visible crack; ends the run and costs 2 points
Crumble:         every 3 turns, outer corners; crumble never scores
Tie-break:       most blocks cleared, then most multipliers triggered
```

That keeps every current mechanic, adds exactly two rules (visible specials with real
values, fractures), and turns the existing crumble from an eraser into a clock.

## 6. How to know if it worked

The question to ask in playtest is not "is it fun" but:

- Did a player ever **rotate instead of taking an available run**? If yes, the decisions are real.
- Did a player ever **decline a run because of a fracture**? If yes, the risk is real.
- Was the final score decided by something a player **chose**, not by where the specials
  happened to be? If yes, the game is competitive.

If none of those happen, add P1 + P3 and test again.

## 7. What this review shipped

- Title screen, How to Play modal, interactive tutorial (`ui/tutorial.ts`, `ui/coach.ts`).
- Aim preview + preview tooltip, crumble/view chips, in-game help.
- Tutorial session support in `GameSession` (deterministic 3-cube, stats counters).
- No balance changes: the rules are exactly as they were, only explained.

## 8. See-through and the glass default

Two iterations, because the first one was wrong:

1. Shift used to hide the cube (cleared-cells-only wireframe) **and block input**. It was
   renamed in spirit and reimplemented: the shell alpha-blends at 0.45 with back faces
   drawn before front faces, so interior walls and cleared trails read through the cube.
   Picking still runs against the front faces, so playing while see-through works.
2. That made see-through a *mode*. The owner asked for it to be the **default**, so the
   shell now sits at `SHELL_ALPHA = 0.66` and Shift/`X`/the eye button push it to
   `XRAY_ALPHA = 0.22` plus the grid — "clearer", not "on".

Tuning note: 0.58 washed the face gradient out with interior grid lines, 0.78 hid the
interior again; 0.66 was the compromise. Both constants are at the top of
`renderer.ts`. This is still a **readability** fix, not a rules fix: with nothing visible
inside, glass mostly shows the far wall. **P1** is what would give it something to look at.

## 9. Decision log

- Title screen + rules + tutorial shipped; no balance changes.
- See-through reworked from "hide the cube" to real glass; playable while glassy.
- Glass made the default at the owner's request (solid-by-default was measured and
  rejected: washed faces, doubled grid, and no interior to see on a fresh cube).
- P1–P4 remain proposals. Nothing in section 4 has been implemented.

