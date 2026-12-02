import { CellType, type Density, type Vec3 } from "./types";

const DENSITY_SCALE: Record<Density, number> = {
  few: 0.6,
  normal: 1.0,
  lots: 1.6,
};

function shuffle<T>(items: T[]): void {
  for (let i = items.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
}

/**
 * Faithful port of game/model.py. Cells are indexed [z][y][x] to keep the
 * coordinate math identical to the Kivy build.
 */
export class CubeModel {
  size: number;
  multipliersEnabled: boolean;
  multiplierDensity: Density;

  alive: boolean[][][] = [];
  colors: Vec3[][][] = [];
  cellTypes: CellType[][][] = [];
  faceMarks: (number | null)[][][][] = [];

  constructor(size: number, multipliersEnabled = true, multiplierDensity: Density = "normal") {
    this.size = size;
    this.multipliersEnabled = multipliersEnabled;
    this.multiplierDensity = multiplierDensity;
    this.reset();
  }

  reset(): void {
    const size = this.size;
    this.alive = [];
    this.colors = [];
    this.cellTypes = [];
    this.faceMarks = [];

    for (let z = 0; z < size; z += 1) {
      const alivePlane: boolean[][] = [];
      const colorPlane: Vec3[][] = [];
      const typePlane: CellType[][] = [];
      const markPlane: (number | null)[][][] = [];
      for (let y = 0; y < size; y += 1) {
        alivePlane.push(new Array<boolean>(size).fill(true));
        colorPlane.push(Array.from({ length: size }, (_, x) => this.colorFor(x, y, z)));
        typePlane.push(new Array<CellType>(size).fill(CellType.Normal));
        markPlane.push(Array.from({ length: size }, () => new Array<number | null>(6).fill(null)));
      }
      this.alive.push(alivePlane);
      this.colors.push(colorPlane);
      this.cellTypes.push(typePlane);
      this.faceMarks.push(markPlane);
    }

    this.placeSpecialCells();
  }

  private colorFor(x: number, y: number, z: number): Vec3 {
    const center = (this.size - 1) / 2;
    const dx = x - center;
    const dy = y - center;
    const dz = z - center;
    const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
    const maxDist = Math.sqrt(3 * center * center);
    const t = maxDist ? dist / maxDist : 0;
    return [t, t, t];
  }

  private placeSpecialCells(): void {
    if (!this.multipliersEnabled) return;
    const size = this.size;
    const total = size * size * size;
    const scale = DENSITY_SCALE[this.multiplierDensity] ?? 1;
    const counts: Array<[CellType, number]> = [
      [CellType.Multi2x, Math.max(1, Math.floor(Math.floor(total / 80) * scale))],
      [CellType.Multi4x, Math.max(1, Math.floor(Math.floor(total / 120) * scale))],
      [CellType.Multi2xPower, Math.max(1, Math.floor(Math.floor(total / 200) * scale))],
      [CellType.Multi4xPower, Math.max(1, Math.floor(Math.floor(total / 300) * scale))],
    ];

    const positions: Array<[number, number, number]> = [];
    for (let z = 0; z < size; z += 1) {
      for (let y = 0; y < size; y += 1) {
        for (let x = 0; x < size; x += 1) positions.push([x, y, z]);
      }
    }
    shuffle(positions);

    let index = 0;
    for (const [type, count] of counts) {
      let placed = 0;
      while (placed < count && index < positions.length) {
        const [x, y, z] = positions[index];
        index += 1;
        if (this.cellTypes[z][y][x] !== CellType.Normal) continue;
        this.cellTypes[z][y][x] = type;
        placed += 1;
      }
    }
  }

  inBounds(x: number, y: number, z: number): boolean {
    return x >= 0 && x < this.size && y >= 0 && y < this.size && z >= 0 && z < this.size;
  }

  isAlive(x: number, y: number, z: number): boolean {
    return this.inBounds(x, y, z) && this.alive[z][y][x];
  }

  remove(x: number, y: number, z: number): void {
    if (this.inBounds(x, y, z)) this.alive[z][y][x] = false;
  }

  setAlive(x: number, y: number, z: number, alive: boolean): void {
    if (this.inBounds(x, y, z)) this.alive[z][y][x] = alive;
  }

  markNeighborFaces(x: number, y: number, z: number, playerId: number): void {
    const neighbors: Array<[number, number, number, number]> = [
      [x, y, z - 1, 0],
      [x, y, z + 1, 1],
      [x - 1, y, z, 2],
      [x + 1, y, z, 3],
      [x, y - 1, z, 4],
      [x, y + 1, z, 5],
    ];
    for (const [nx, ny, nz, faceIdx] of neighbors) {
      if (!this.inBounds(nx, ny, nz)) continue;
      if (this.alive[nz][ny][nx]) this.faceMarks[nz][ny][nx][faceIdx ^ 1] = playerId;
    }
  }
}
