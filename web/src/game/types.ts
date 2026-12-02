export type Vec3 = readonly [number, number, number];

export interface Cell {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export type Density = "few" | "normal" | "lots";

export const CellType = {
  Normal: 0,
  Multi2x: 1,
  Multi4x: 2,
  Multi2xPower: 3,
  Multi4xPower: 4,
} as const;

export type CellType = (typeof CellType)[keyof typeof CellType];

export const MULTIPLIER_TYPES: readonly CellType[] = [
  CellType.Multi2x,
  CellType.Multi4x,
  CellType.Multi2xPower,
  CellType.Multi4xPower,
] as const;

export function cellKey(cell: Cell): string {
  return `${cell.x},${cell.y},${cell.z}`;
}

export function sameCell(a: Cell | null, b: Cell | null): boolean {
  return !!a && !!b && a.x === b.x && a.y === b.y && a.z === b.z;
}
