import type { Cell, Vec3 } from "./types";

export interface FaceDef {
  readonly u: Vec3;
  readonly v: Vec3;
  readonly normal: Vec3;
  readonly neighbor: Vec3;
}

/** Face order matches game/board.py, which is also the face_marks index. */
export const FACE_DEFS: readonly FaceDef[] = [
  { u: [1, 0, 0], v: [0, 1, 0], normal: [0, 0, -1], neighbor: [0, 0, -1] },
  { u: [1, 0, 0], v: [0, 1, 0], normal: [0, 0, 1], neighbor: [0, 0, 1] },
  { u: [0, 0, 1], v: [0, 1, 0], normal: [-1, 0, 0], neighbor: [-1, 0, 0] },
  { u: [0, 0, 1], v: [0, 1, 0], normal: [1, 0, 0], neighbor: [1, 0, 0] },
  { u: [1, 0, 0], v: [0, 0, 1], normal: [0, -1, 0], neighbor: [0, -1, 0] },
  { u: [1, 0, 0], v: [0, 0, 1], normal: [0, 1, 0], neighbor: [0, 1, 0] },
];

export function faceIndexFromNormal(normal: Vec3): number {
  const [nx, ny, nz] = normal;
  if (nx === 0 && ny === 0) return nz < 0 ? 0 : 1;
  if (ny === 0 && nz === 0) return nx < 0 ? 2 : 3;
  return ny < 0 ? 4 : 5;
}

export function normalize([x, y, z]: Vec3): Vec3 {
  const length = Math.sqrt(x * x + y * y + z * z);
  if (length === 0) return [0, 0, 1];
  return [x / length, y / length, z / length];
}

/** Rodrigues rotation, matching game_root.py's _rotate_vec. */
export function rotateVec(v: Vec3, axis: Vec3, degrees: number): Vec3 {
  const angle = (degrees * Math.PI) / 180;
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const [ax, ay, az] = axis;
  const [vx, vy, vz] = v;
  const dot = ax * vx + ay * vy + az * vz;
  const crossX = ay * vz - az * vy;
  const crossY = az * vx - ax * vz;
  const crossZ = ax * vy - ay * vx;
  return [
    Math.round(vx * cos + crossX * sin + ax * dot * (1 - cos)),
    Math.round(vy * cos + crossY * sin + ay * dot * (1 - cos)),
    Math.round(vz * cos + crossZ * sin + az * dot * (1 - cos)),
  ];
}

export function isFaceExposed(
  alive: boolean[][][],
  size: number,
  cell: Cell,
  face: FaceDef,
): boolean {
  const [dx, dy, dz] = face.neighbor;
  const nx = cell.x + dx;
  const ny = cell.y + dy;
  const nz = cell.z + dz;
  if (nx < 0 || nx >= size || ny < 0 || ny >= size || nz < 0 || nz >= size) return true;
  return !alive[nz][ny][nx];
}

export function isSelectableByView(
  alive: boolean[][][],
  size: number,
  cell: Cell,
  front: Vec3,
): boolean {
  const [fx, fy, fz] = normalize(front);
  const ax = Math.abs(fx);
  const ay = Math.abs(fy);
  const az = Math.abs(fz);
  const { x, y, z } = cell;

  if (ax >= ay && ax >= az) {
    if (fx > 0) {
      for (let ix = 0; ix < x; ix += 1) if (alive[z][y][ix]) return false;
    } else {
      for (let ix = x + 1; ix < size; ix += 1) if (alive[z][y][ix]) return false;
    }
    return true;
  }

  if (ay >= ax && ay >= az) {
    if (fy > 0) {
      for (let iy = 0; iy < y; iy += 1) if (alive[z][iy][x]) return false;
    } else {
      for (let iy = y + 1; iy < size; iy += 1) if (alive[z][iy][x]) return false;
    }
    return true;
  }

  if (fz > 0) {
    for (let iz = 0; iz < z; iz += 1) if (alive[iz][y][x]) return false;
  } else {
    for (let iz = z + 1; iz < size; iz += 1) if (alive[iz][y][x]) return false;
  }
  return true;
}

export function hasSelectableMoves(alive: boolean[][][], size: number, front: Vec3): boolean {
  for (let z = 0; z < size; z += 1) {
    for (let y = 0; y < size; y += 1) {
      for (let x = 0; x < size; x += 1) {
        if (!alive[z][y][x]) continue;
        if (isSelectableByView(alive, size, { x, y, z }, front)) return true;
      }
    }
  }
  return false;
}

/** Port of board._remove_ray's cell walk. */
export function collectRay(
  alive: boolean[][][],
  size: number,
  cell: Cell,
  dir: Vec3,
  options: { startOffset?: number; ignoreGaps?: boolean } = {},
): Cell[] {
  const { startOffset = 0, ignoreGaps = false } = options;
  const [dx, dy, dz] = dir;
  const cells: Cell[] = [];
  let step = startOffset;
  for (;;) {
    const cx = cell.x + dx * step;
    const cy = cell.y + dy * step;
    const cz = cell.z + dz * step;
    if (cx < 0 || cx >= size || cy < 0 || cy >= size || cz < 0 || cz >= size) break;
    if (alive[cz][cy][cx]) cells.push({ x: cx, y: cy, z: cz });
    else if (!ignoreGaps) break;
    step += 1;
  }
  return cells;
}

export function viewFaceNormal(front: Vec3): Vec3 {
  const [fx, fy, fz] = normalize(front);
  const ax = Math.abs(fx);
  const ay = Math.abs(fy);
  const az = Math.abs(fz);
  if (ax >= ay && ax >= az) return fx > 0 ? [-1, 0, 0] : [1, 0, 0];
  if (ay >= ax && ay >= az) return fy > 0 ? [0, -1, 0] : [0, 1, 0];
  return fz > 0 ? [0, 0, -1] : [0, 0, 1];
}

/** Corners of a cell's face, in model space (0..size), CCW as seen from outside. */
export function faceCorners(cell: Cell, face: FaceDef): [Vec3, Vec3, Vec3, Vec3] {
  const [nx, ny, nz] = face.normal;
  const x0 = cell.x + (nx > 0 ? 1 : 0);
  const y0 = cell.y + (ny > 0 ? 1 : 0);
  const z0 = cell.z + (nz > 0 ? 1 : 0);
  const [ux, uy, uz] = face.u;
  const [vx, vy, vz] = face.v;
  const p0: Vec3 = [x0, y0, z0];
  const p1: Vec3 = [x0 + ux, y0 + uy, z0 + uz];
  const p2: Vec3 = [x0 + ux + vx, y0 + uy + vy, z0 + uz + vz];
  const p3: Vec3 = [x0 + vx, y0 + vy, z0 + vz];
  return [p0, p1, p2, p3];
}
