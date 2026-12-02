import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GameSession } from "../src/game/session";
import { CellType, type Cell, type Vec3 } from "../src/game/types";

const FRONT: Vec3 = [0, 0, -1];

async function settle(ms = 8000): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
}

async function startSession(size = 5, crumble = 3): Promise<GameSession> {
  const session = new GameSession(undefined, size);
  session.startGame(size, 2, false, "normal", crumble);
  await settle();
  return session;
}

/** Forces a known starting player so tests do not depend on the coin flip. */
function forcePlayer(session: GameSession, player: number): void {
  session.currentPlayer = player;
  session.refreshStatus();
}

describe("GameSession", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0.25);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("reveals every cell after the intro sequence", async () => {
    const session = await startSession(4);
    expect(session.phase).toBe("playing");
    expect(session.cube.alive.flat(2).every(Boolean)).toBe(true);
    expect(session.scores).toEqual([0, 0]);
    expect([0, 1]).toContain(session.currentPlayer);
  });

  it("clears the whole ray when a selected cell is clicked twice", async () => {
    const session = await startSession(5);
    forcePlayer(session, 0);
    const cell: Cell = { x: 2, y: 2, z: 0 };

    session.handleBoardClick(cell, FRONT);
    expect(session.selected).toEqual(cell);

    session.handleBoardClick(cell, FRONT);
    await settle(2000);

    for (let z = 0; z < 5; z += 1) expect(session.cube.alive[z][2][2]).toBe(false);
    expect(session.scores[0]).toBe(5);
    expect(session.currentPlayer).toBe(1);
    expect(session.removedLastTurn).toHaveLength(5);
    expect(session.cube.faceMarks[1][2][2][0]).toBe(0);
  });

  it("triggers perpendicular removals from a multiplier cell", async () => {
    const session = await startSession(5);
    forcePlayer(session, 0);
    session.cube.cellTypes[2][2][2] = CellType.Multi2x;

    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    await settle(3000);

    // the z ray (5) plus the x row triggered from the multiplier (4 more)
    expect(session.removedCells.length).toBe(9);
    expect(session.multiplierCounts[0][CellType.Multi2x]).toBe(1);
    expect(session.scores[0]).toBe(9);
  });

  it("ends the round when no selectable cells remain", async () => {
    const session = await startSession(5);
    forcePlayer(session, 0);
    for (let z = 0; z < 5; z += 1) {
      for (let y = 0; y < 5; y += 1) {
        for (let x = 0; x < 5; x += 1) {
          if (x !== 2 || y !== 2 || z !== 0) session.cube.setAlive(x, y, z, false);
        }
      }
    }
    session.cube.cellTypes[0][2][2] = CellType.Normal;

    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    await settle(2000);

    expect(session.gameOver).toBe(true);
    expect(session.phase).toBe("over");
    expect(session.wins[0]).toBe(1);
  });

  it("crumbles the cube corners after the configured number of turns", async () => {
    const session = await startSession(5, 1);
    forcePlayer(session, 0);

    expect(session.cube.alive[0][0][0]).toBe(true);
    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    session.handleBoardClick({ x: 2, y: 2, z: 0 }, FRONT);
    await settle(2000);

    for (const [x, y, z] of [
      [0, 0, 0],
      [4, 4, 4],
      [0, 4, 4],
      [4, 0, 0],
    ]) {
      expect(session.cube.alive[z][y][x]).toBe(false);
    }
    // interior cells survive the first crumble
    expect(session.cube.alive[1][1][1]).toBe(true);
  });

  it("never allows interaction while the AI is playing", async () => {
    const session = new GameSession(undefined, 4);
    session.startGame(4, 1, false, "normal", 3);
    await settle();
    forcePlayer(session, 1);

    expect(session.canInteract()).toBe(false);
  });

  it("still accepts clicks while the see-through view is on", async () => {
    const session = await startSession(4);
    forcePlayer(session, 0);
    session.showClearedOnly = true;

    expect(session.canInteract()).toBe(true);
    const cell: Cell = { x: 1, y: 1, z: 0 };
    session.handleBoardClick(cell, FRONT);
    session.handleBoardClick(cell, FRONT);
    await settle(1500);

    expect(session.scores[0]).toBeGreaterThan(0);
  });

  it("keeps the cube orientation in sync while rotating", async () => {
    const session = await startSession(4);
    forcePlayer(session, 0);
    const clean = (vec: readonly number[]): number[] => vec.map((value) => value + 0);

    expect(clean(session.front)).toEqual([0, 0, 1]);

    session.rotate("right");
    await settle(400);
    expect(clean(session.front)).toEqual([-1, 0, 0]);
    expect(session.viewName).toBe("Left");

    session.rotate("up");
    await settle(400);
    expect(clean(session.up)).toEqual([1, 0, 0]);
    expect(clean(session.front)).toEqual([0, -1, 0]);
  });
});
