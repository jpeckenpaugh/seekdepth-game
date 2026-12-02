import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GameSession } from "../src/game/session";
import { CellType, type Cell, type Vec3 } from "../src/game/types";

const FRONT: Vec3 = [0, 0, -1];

async function settle(ms = 8000): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
}

describe("tutorial + feedback helpers", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0.25);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("builds a deterministic 3-cube with a single 2x behind the centre", async () => {
    const session = new GameSession(undefined, 10);
    session.startTutorial();
    await settle(1000);

    expect(session.tutorialMode).toBe(true);
    expect(session.phase).toBe("playing");
    expect(session.gridSize).toBe(3);
    expect(session.currentPlayer).toBe(0);
    expect(session.aiEnabled()).toBe(false);
    expect(session.cube.alive.flat(2).every(Boolean)).toBe(true);
    expect(session.cube.cellTypes.flat(2).filter((type) => type !== CellType.Normal)).toEqual([
      CellType.Multi2x,
    ]);
    expect(session.cube.cellTypes[1][1][1]).toBe(CellType.Multi2x);
  });

  it("fires the tutorial multiplier when the centre column is cleared", async () => {
    const session = new GameSession(undefined, 10);
    session.startTutorial();
    await settle(500);

    const centre: Cell = { x: 1, y: 1, z: 0 };
    session.handleBoardClick(centre, FRONT);
    session.handleBoardClick(centre, FRONT);
    await settle(2000);

    expect(session.stats.multipliers).toBe(1);
    expect(session.stats.removals).toBeGreaterThan(3);
    expect(session.multiplierCounts[0][CellType.Multi2x]).toBe(1);
  });

  it("counts down to the crumble and reports it in stats", async () => {
    const session = new GameSession(undefined, 4);
    session.startGame(4, 2, false, "normal", 2);
    await settle();
    session.currentPlayer = 0;

    expect(session.crumbleIn).toBe(2);

    for (let move = 0; move < 2; move += 1) {
      session.currentPlayer = 0;
      const target = session.selectableCells()[0];
      session.handleBoardClick(target, [-session.front[0], -session.front[1], -session.front[2]]);
      session.handleBoardClick(target, [-session.front[0], -session.front[1], -session.front[2]]);
      await settle(1500);
    }

    expect(session.stats.turns).toBeGreaterThanOrEqual(2);
    expect(session.stats.crumbles).toBe(1);
    expect(session.crumbleIn).toBe(2);
  });

  it("previews the full run behind a cell", async () => {
    const session = new GameSession(undefined, 5);
    session.startGame(5, 2, false, "normal", 3);
    await settle();

    const cells = session.previewCells({ x: 2, y: 2, z: 0 }, FRONT);
    expect(cells).toHaveLength(5);
    expect(cells[0]).toEqual({ x: 2, y: 2, z: 0 });
    expect(cells[4]).toEqual({ x: 2, y: 2, z: 4 });

    session.cube.remove(2, 2, 2);
    expect(session.previewCells({ x: 2, y: 2, z: 0 }, FRONT)).toHaveLength(2);
  });

  it("tracks rotation, removal and turn stats", async () => {
    const session = new GameSession(undefined, 4);
    session.startGame(4, 2, false, "normal", 3);
    await settle();
    session.currentPlayer = 0;

    session.rotate("left");
    await settle(400);
    expect(session.stats.rotations).toBe(1);

    const target = session.selectableCells()[0];
    session.handleBoardClick(target, [-session.front[0], -session.front[1], -session.front[2]]);
    session.handleBoardClick(target, [-session.front[0], -session.front[1], -session.front[2]]);
    await settle(1500);

    expect(session.stats.removals).toBeGreaterThan(0);
    expect(session.stats.turns).toBe(1);
  });
});
