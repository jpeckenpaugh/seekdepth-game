import { describe, expect, it } from "vitest";
import { CubeModel } from "../src/game/model";
import { CellType } from "../src/game/types";

describe("CubeModel", () => {
  it("builds a full cube with radial shading", () => {
    const cube = new CubeModel(5);
    expect(cube.alive).toHaveLength(5);
    expect(cube.alive.flat(2).every(Boolean)).toBe(true);
    expect(cube.colors[0][0][0][0]).toBeCloseTo(1, 5);
    expect(cube.colors[2][2][2][0]).toBe(0);
  });

  it("places the same multiplier counts as the Kivy model", () => {
    const cube = new CubeModel(10, true, "normal");
    const counts = new Map<CellType, number>();
    for (const plane of cube.cellTypes) {
      for (const row of plane) {
        for (const type of row) counts.set(type, (counts.get(type) ?? 0) + 1);
      }
    }
    expect(counts.get(CellType.Multi2x)).toBe(12);
    expect(counts.get(CellType.Multi4x)).toBe(8);
    expect(counts.get(CellType.Multi2xPower)).toBe(5);
    expect(counts.get(CellType.Multi4xPower)).toBe(3);
  });

  it("scales multiplier density", () => {
    const cube = new CubeModel(10, true, "lots");
    const total = cube.cellTypes.flat(2).filter((t) => t !== CellType.Normal).length;
    const base = new CubeModel(10, true, "few").cellTypes.flat(2).filter((t) => t !== CellType.Normal).length;
    expect(total).toBeGreaterThan(base);
  });

  it("skips multipliers when disabled", () => {
    const cube = new CubeModel(6, false);
    expect(cube.cellTypes.flat(2).every((t) => t === CellType.Normal)).toBe(true);
  });

  it("marks the opposite face of a neighbour", () => {
    const cube = new CubeModel(3);
    cube.markNeighborFaces(1, 1, 1, 1);
    expect(cube.faceMarks[0][1][1][1]).toBe(1);
    expect(cube.faceMarks[2][1][1][0]).toBe(1);
    expect(cube.faceMarks[1][1][0][3]).toBe(1);
    expect(cube.faceMarks[1][1][1][0]).toBeNull();
  });
});
