import * as THREE from "three";
import type { CubeModel } from "../game/model";
import { FACE_DEFS, faceCorners } from "../game/geometry";
import type { RemovedCell } from "../game/session";
import { cellKey, type Cell, type Vec3 } from "../game/types";

export interface PickResult {
  cell: Cell;
  normal: Vec3;
}

export interface BoardData {
  thisTurn: RemovedCell[];
  lastTurn: RemovedCell[];
  all: RemovedCell[];
  triggered: Set<string>;
  showHistory: boolean;
  xray: boolean;
}

const PLAYER_HEX = [0x33d9cc, 0xbf73e6] as const;

/** The cube is glass by default; the x-ray view pushes it clearer still. */
const SHELL_ALPHA = 0.66;
const XRAY_ALPHA = 0.22;

function playerRgb(player: number): [number, number, number] {
  const hex = PLAYER_HEX[player] ?? 0xffffff;
  return [((hex >> 16) & 255) / 255, ((hex >> 8) & 255) / 255, (hex & 255) / 255];
}

const BOX_EDGES: ReadonlyArray<readonly [number, number]> = [
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 0],
  [4, 5],
  [5, 6],
  [6, 7],
  [7, 4],
  [0, 4],
  [1, 5],
  [2, 6],
  [3, 7],
];

function boxCorners(cell: Cell, inset = 0): Vec3[] {
  const { x, y, z } = cell;
  const s = 1 - inset;
  const cx = x + 0.5;
  const cy = y + 0.5;
  const cz = z + 0.5;
  const raw: Vec3[] = [
    [x, y, z],
    [x + 1, y, z],
    [x + 1, y + 1, z],
    [x, y + 1, z],
    [x, y, z + 1],
    [x + 1, y, z + 1],
    [x + 1, y + 1, z + 1],
    [x, y + 1, z + 1],
  ];
  if (inset === 0) return raw;
  return raw.map(([px, py, pz]) => [
    cx + (px - cx) * s,
    cy + (py - cy) * s,
    cz + (pz - cz) * s,
  ] as Vec3);
}

function quadNeedsFlip(corners: readonly Vec3[], normal: Vec3): boolean {
  const [p0, p1, p2] = corners;
  const ax = p1[0] - p0[0];
  const ay = p1[1] - p0[1];
  const az = p1[2] - p0[2];
  const bx = p2[0] - p0[0];
  const by = p2[1] - p0[1];
  const bz = p2[2] - p0[2];
  const nx = ay * bz - az * by;
  const ny = az * bx - ax * bz;
  const nz = ax * by - ay * bx;
  return nx * normal[0] + ny * normal[1] + nz * normal[2] < 0;
}

const easeOutQuad = (t: number): number => 1 - (1 - t) * (1 - t);

/**
 * Flat shading that mirrors board.py's `_apply_light`, with an alpha channel so
 * the shell can be turned to glass on demand.
 */
const NORMAL_SHADER = {
  vertex: /* glsl */ `
    attribute vec3 aColor;
    varying vec3 vColor;
    varying vec3 vNormal;
    void main() {
      vColor = aColor;
      vNormal = normalize(normalMatrix * normal);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragment: /* glsl */ `
    uniform float uAlpha;
    varying vec3 vColor;
    varying vec3 vNormal;
    void main() {
      vec3 lightDir = normalize(vec3(0.10, 0.42, 1.0));
      float brightness = max(dot(normalize(vNormal), lightDir), 0.0);
      vec3 color = vColor * (0.35 + 0.65 * brightness) + vec3(0.19 * brightness);
      gl_FragColor = vec4(clamp(color, 0.0, 1.0), uAlpha);
    }
  `,
};

export class BoardRenderer {
  private canvas: HTMLCanvasElement;
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera: THREE.PerspectiveCamera;
  private viewGroup = new THREE.Group();
  private cubeGroup = new THREE.Group();

  private solid: THREE.Mesh | null = null;
  private solidBack: THREE.Mesh | null = null;
  private uniforms = { uAlpha: { value: 1 } };
  private outline: THREE.LineSegments | null = null;
  private ghosts: THREE.LineSegments | null = null;
  private ghostFills: THREE.Mesh | null = null;
  private frame: THREE.LineSegments | null = null;
  private preview: THREE.LineSegments | null = null;
  private previewCells: Cell[] = [];
  private selectionGroup = new THREE.Group();
  private hoverGroup = new THREE.Group();

  private model: CubeModel | null = null;
  private data: BoardData = {
    thisTurn: [],
    lastTurn: [],
    all: [],
    triggered: new Set(),
    showHistory: false,
    xray: false,
  };
  private quads: PickResult[] = [];
  private debugNormals = new URLSearchParams(window.location.search).has("normals");

  private raycaster = new THREE.Raycaster();
  private pointer = new THREE.Vector2();

  private rotationTween: {
    from: THREE.Quaternion;
    to: THREE.Quaternion;
    start: number;
    duration: number;
    done: () => void;
  } | null = null;

  private yawTween: { from: number; to: number; start: number; duration: number } | null = null;
  private shakeStart = 0;
  private shakeStrength = 0;
  private yaw = 0;
  private elapsed = 0;
  private lastFrame = 0;
  private frameHandle = 0;
  private height = 1;
  private verticalOffset = 0;
  private frameScale = 1;
  private frameBias = 0.03;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: "high-performance",
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    THREE.ColorManagement.enabled = false;

    this.camera = new THREE.PerspectiveCamera(40, 1, 0.5, 200);
    this.camera.position.set(0, 0, 40);
    this.scene.add(this.camera);

    this.viewGroup.rotation.order = "YXZ";
    this.viewGroup.add(this.cubeGroup);
    this.scene.add(this.viewGroup);

    this.cubeGroup.add(this.selectionGroup, this.hoverGroup);
    this.selectionGroup.visible = false;
    this.hoverGroup.visible = false;

    this.resize();
    window.addEventListener("resize", this.resize);
  }

  // ------------------------------------------------------------------ camera

  resize = (): void => {
    const width = this.canvas.clientWidth || window.innerWidth;
    const height = this.canvas.clientHeight || window.innerHeight;
    this.height = height;
    this.renderer.setSize(width, height, false);

    const size = this.model?.size ?? 10;
    const aspect = width / Math.max(1, height);
    this.camera.aspect = aspect;

    // Fit the cube's silhouette to the viewport: ~90% of the width on phones,
    // ~76% of the height on wide screens.
    const focal = height / (2 * Math.tan((this.camera.fov * Math.PI) / 360));
    const distanceForWidth = (1.2 * size * focal) / (0.9 * Math.max(1, width));
    const distanceForHeight = (1.32 * size * focal) / (0.7 * Math.max(1, height));
    const distance = Math.max(distanceForWidth, distanceForHeight) * this.frameScale;

    this.camera.position.set(0, 0, distance);
    this.verticalOffset = -this.frameBias * 2 * distance * Math.tan((this.camera.fov * Math.PI) / 360);
    this.camera.position.y = this.verticalOffset;
    this.camera.near = Math.max(0.5, distance * 0.05);
    this.camera.far = distance * 6 + size * 6;
    this.camera.updateProjectionMatrix();

  };

  /** Camera distance multiplier + vertical bias, used to reframe the board. */
  setFrame(distanceScale: number, bias: number): void {
    this.frameScale = distanceScale;
    this.frameBias = bias;
    this.resize();
  }

  get distance(): number {
    return this.camera.position.z;
  }

  setBoard(model: CubeModel, data: BoardData): void {
    this.model = model;
    this.data = data;
    this.rebuild();
    this.resize();
  }

  setData(data: BoardData): void {
    this.data = data;
    this.rebuild();
  }

  private rebuild(): void {
    this.buildSolid();
    this.buildGhosts();
    this.buildFrame();
    this.buildPreview();
    this.selectionGroup.visible = this.selectionGroup.children.length > 0 && this.hasSelection;
    this.updateSelectionTransform();
  }

  /** Outlines the cells a click would clear, so the run length is visible. */
  setPreview(cells: Cell[] | null): void {
    this.previewCells = cells ?? [];
    this.buildPreview();
  }

  private buildPreview(): void {
    this.disposeMesh(this.preview);
    this.preview = null;
    const model = this.model;
    if (!model || this.previewCells.length === 0) return;

    const half = model.size / 2;
    const positions: number[] = [];
    for (const cell of this.previewCells) {
      const corners = boxCorners(cell, 0.08);
      for (const [a, b] of BOX_EDGES) {
        const p = corners[a];
        const q = corners[b];
        positions.push(p[0] - half, p[1] - half, p[2] - half, q[0] - half, q[1] - half, q[2] - half);
      }
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    const material = new THREE.LineBasicMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.5,
      depthWrite: false,
      depthTest: false,
    });
    const lines = new THREE.LineSegments(geometry, material);
    lines.frustumCulled = false;
    lines.renderOrder = 4;
    this.cubeGroup.add(lines);
    this.preview = lines;
  }

  // ------------------------------------------------------------------ geometry

  private disposeMesh(mesh: THREE.Mesh | THREE.LineSegments | null): void {
    if (!mesh) return;
    mesh.geometry.dispose();
    const material = mesh.material as THREE.Material | THREE.Material[];
    if (Array.isArray(material)) material.forEach((m) => m.dispose());
    else material.dispose();
    this.cubeGroup.remove(mesh);
  }

  private buildSolid(): void {
    this.disposeMesh(this.solid);
    this.disposeMesh(this.solidBack);
    this.disposeMesh(this.outline);
    this.solid = null;
    this.solidBack = null;
    this.outline = null;
    this.quads = [];

    const model = this.model;
    if (!model) return;

    const size = model.size;
    const half = size / 2;
    const positions: number[] = [];
    const colors: number[] = [];
    const indices: number[] = [];
    const linePositions: number[] = [];
    const lineColors: number[] = [];

    for (let f = 0; f < FACE_DEFS.length; f += 1) {
      const face = FACE_DEFS[f];
      for (let z = 0; z < size; z += 1) {
        for (let y = 0; y < size; y += 1) {
          for (let x = 0; x < size; x += 1) {
            if (!model.alive[z][y][x]) continue;
            const [dx, dy, dz] = face.neighbor;
            const nx = x + dx;
            const ny = y + dy;
            const nz = z + dz;
            const inside = nx >= 0 && nx < size && ny >= 0 && ny < size && nz >= 0 && nz < size;
            if (inside && model.alive[nz][ny][nx]) continue;

            const cell = { x, y, z };
            const corners = faceCorners(cell, face);
            const base = model.colors[z][y][x];
            const mark = model.faceMarks[z][y][x][f];

            const start = positions.length / 3;
            for (const [px, py, pz] of corners) positions.push(px - half, py - half, pz - half);
            for (let k = 0; k < 4; k += 1) colors.push(base[0], base[1], base[2]);

            const flip = quadNeedsFlip(corners, face.normal);
            if (flip) indices.push(start, start + 2, start + 1, start, start + 3, start + 2);
            else indices.push(start, start + 1, start + 2, start, start + 2, start + 3);

            this.quads.push({ cell, normal: face.normal });

            const lineColor = mark === null ? ([0.04, 0.06, 0.09] as const) : playerRgb(mark);
            for (const [i, j] of [
              [0, 1],
              [1, 2],
              [2, 3],
              [3, 0],
            ]) {
              const p = corners[i];
              const q = corners[j];
              linePositions.push(p[0] - half, p[1] - half, p[2] - half, q[0] - half, q[1] - half, q[2] - half);
              lineColors.push(lineColor[0], lineColor[1], lineColor[2], lineColor[0], lineColor[1], lineColor[2]);
            }
          }
        }
      }
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute("aColor", new THREE.Float32BufferAttribute(colors, 3));
    geometry.setIndex(indices);
    geometry.computeBoundingSphere();
    geometry.computeVertexNormals();

    // Two passes so the cube can be seen through: back faces first, then the
    // faces pointing at the camera. Depth writing is disabled while glassy,
    // because the far side has to remain visible behind the near surface.
    const makeMaterial = (side: THREE.Side): THREE.Material =>
      this.debugNormals
        ? new THREE.MeshNormalMaterial({ side })
        : new THREE.ShaderMaterial({
            vertexShader: NORMAL_SHADER.vertex,
            fragmentShader: NORMAL_SHADER.fragment,
            uniforms: this.uniforms,
            side,
            transparent: true,
            depthWrite: false,
          });

    const back = new THREE.Mesh(geometry, makeMaterial(THREE.BackSide));
    back.frustumCulled = false;
    back.renderOrder = 1;
    this.cubeGroup.add(back);
    this.solidBack = back;

    const mesh = new THREE.Mesh(geometry, makeMaterial(THREE.FrontSide));
    mesh.frustumCulled = false;
    mesh.renderOrder = 2;
    this.cubeGroup.add(mesh);
    this.solid = mesh;

    const lineGeometry = new THREE.BufferGeometry();
    lineGeometry.setAttribute("position", new THREE.Float32BufferAttribute(linePositions, 3));
    lineGeometry.setAttribute("color", new THREE.Float32BufferAttribute(lineColors, 3));
    const lineMaterial = new THREE.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: 0.55,
    });
    const lines = new THREE.LineSegments(lineGeometry, lineMaterial);
    lines.frustumCulled = false;
    this.cubeGroup.add(lines);
    this.outline = lines;
    this.applyXray();
  }

  private buildGhosts(): void {
    this.disposeMesh(this.ghosts);
    this.disposeMesh(this.ghostFills);
    this.ghosts = null;
    this.ghostFills = null;

    const model = this.model;
    if (!model) return;
    const half = model.size / 2;
    const xray = this.data.xray;
    const sources = xray
      ? this.data.all
      : this.data.showHistory
        ? this.data.all
        : [...this.data.lastTurn, ...this.data.thisTurn];

    if (sources.length === 0) return;

    const linePositions: number[] = [];
    const lineColors: number[] = [];
    const fillPositions: number[] = [];
    const fillColors: number[] = [];
    const fillIndices: number[] = [];

    for (const record of sources) {
      const rgb = playerRgb(record.player);
      const corners = boxCorners(record.cell, 0.06);
      for (const [a, b] of BOX_EDGES) {
        const p = corners[a];
        const q = corners[b];
        linePositions.push(p[0] - half, p[1] - half, p[2] - half, q[0] - half, q[1] - half, q[2] - half);
        lineColors.push(rgb[0], rgb[1], rgb[2], rgb[0], rgb[1], rgb[2]);
      }

      const key = cellKey(record.cell);
      if (xray || this.data.triggered.has(key)) {
        const start = fillPositions.length / 3;
        for (const [px, py, pz] of corners) fillPositions.push(px - half, py - half, pz - half);
        for (let k = 0; k < 8; k += 1) fillColors.push(rgb[0], rgb[1], rgb[2]);
        fillIndices.push(
          start, start + 1, start + 2, start, start + 2, start + 3,
          start + 4, start + 6, start + 5, start + 4, start + 7, start + 6,
          start, start + 2, start + 6, start, start + 6, start + 4,
          start + 1, start + 5, start + 3, start + 3, start + 5, start + 7,
          start, start + 4, start + 5, start, start + 5, start + 1,
          start + 2, start + 3, start + 7, start + 2, start + 7, start + 6,
        );
      }
    }

    const lineGeometry = new THREE.BufferGeometry();
    lineGeometry.setAttribute("position", new THREE.Float32BufferAttribute(linePositions, 3));
    lineGeometry.setAttribute("color", new THREE.Float32BufferAttribute(lineColors, 3));
    const lineMaterial = new THREE.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: xray ? 0.95 : 0.85,
      depthWrite: false,
    });
    const lines = new THREE.LineSegments(lineGeometry, lineMaterial);
    lines.frustumCulled = false;
    lines.renderOrder = 3;
    this.cubeGroup.add(lines);
    this.ghosts = lines;

    if (fillPositions.length > 0) {
      const fillGeometry = new THREE.BufferGeometry();
      fillGeometry.setAttribute("position", new THREE.Float32BufferAttribute(fillPositions, 3));
      fillGeometry.setAttribute("color", new THREE.Float32BufferAttribute(fillColors, 3));
      fillGeometry.setIndex(fillIndices);
      const fillMaterial = new THREE.MeshBasicMaterial({
        vertexColors: true,
        transparent: true,
        opacity: 0.28,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      const fills = new THREE.Mesh(fillGeometry, fillMaterial);
      fills.frustumCulled = false;
      fills.renderOrder = 2;
      this.cubeGroup.add(fills);
      this.ghostFills = fills;
    }
  }

  private buildFrame(): void {
    this.disposeMesh(this.frame);
    this.frame = null;
    const model = this.model;
    if (!model) return;
    const size = model.size;
    const half = size / 2;
    const positions: number[] = [];

    const push = (a: Vec3, b: Vec3): void => {
      positions.push(a[0] - half, a[1] - half, a[2] - half, b[0] - half, b[1] - half, b[2] - half);
    };

    for (let i = 0; i <= size; i += 1) {
      push([0, i, 0], [size, i, 0]);
      push([0, i, size], [size, i, size]);
      push([i, 0, 0], [i, size, 0]);
      push([i, 0, size], [i, size, size]);
      push([0, 0, i], [size, 0, i]);
      push([0, size, i], [size, size, i]);
      push([0, i, 0], [0, i, size]);
      push([size, i, 0], [size, i, size]);
      push([0, 0, i], [0, size, i]);
      push([size, 0, i], [size, size, i]);
      push([i, 0, 0], [i, 0, size]);
      push([i, size, 0], [i, size, size]);
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    const material = new THREE.LineBasicMaterial({
      color: 0x02171b,
      transparent: true,
      opacity: 0.25,
    });
    const lines = new THREE.LineSegments(geometry, material);
    lines.frustumCulled = false;
    this.cubeGroup.add(lines);
    this.frame = lines;
    this.applyXray();
  }

  private applyXray(): void {
    const on = this.data.xray;
    this.setShellAlpha(on ? XRAY_ALPHA : SHELL_ALPHA);
    if (this.outline) {
      this.outline.visible = true;
      (this.outline.material as THREE.LineBasicMaterial).opacity = on ? 0.3 : 0.45;
    }
    if (this.frame) this.frame.visible = on;
    if (this.ghosts) this.ghosts.visible = true;
  }

  /** 1 = solid shell, < 1 = see-through glass (x-ray). */
  setShellAlpha(alpha: number): void {
    const glassy = alpha < 1;
    this.uniforms.uAlpha.value = alpha;

    for (const mesh of [this.solid, this.solidBack]) {
      if (!mesh || this.debugNormals) continue;
      const material = mesh.material as THREE.ShaderMaterial;
      material.transparent = glassy;
      material.depthWrite = !glassy;
      material.needsUpdate = true;
    }
    if (this.solidBack) this.solidBack.visible = glassy;
  }

  // ------------------------------------------------------------------ selection

  private hasSelection = false;
  private selectionColor = new THREE.Color(0x33d9cc);
  private selectedCell: Cell | null = null;

  setSelection(cell: Cell | null): void {
    this.hasSelection = !!cell;
    this.selectedCell = cell;
    if (!this.selectionGroup.children.length) this.buildSelectionGroup();
    this.selectionGroup.visible = !!cell;
    this.updateSelectionTransform();
  }

  private buildSelectionGroup(): void {
    const fillGeometry = new THREE.BoxGeometry(1.06, 1.06, 1.06);
    const fillMaterial = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.32,
      depthWrite: false,
    });
    const fill = new THREE.Mesh(fillGeometry, fillMaterial);
    const edges = new THREE.EdgesGeometry(new THREE.BoxGeometry(1.08, 1.08, 1.08));
    const lineMaterial = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 });
    const lines = new THREE.LineSegments(edges, lineMaterial);
    this.selectionGroup.add(fill, lines);
    (this.selectionGroup as THREE.Group & { fill?: THREE.Mesh; lines?: THREE.LineSegments }).fill = fill;
    (this.selectionGroup as THREE.Group & { fill?: THREE.Mesh; lines?: THREE.LineSegments }).lines = lines;
  }

  private buildHoverGroup(): void {
    const edges = new THREE.EdgesGeometry(new THREE.BoxGeometry(1.02, 1.02, 1.02));
    const lineMaterial = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45 });
    const lines = new THREE.LineSegments(edges, lineMaterial);
    this.hoverGroup.add(lines);
  }

  setPlayerColor(player: number | null): void {
    const hex = player === null ? 0xffffff : (PLAYER_HEX[player] ?? 0xffffff);
    this.selectionColor.setHex(hex);
    const group = this.selectionGroup as THREE.Group & { fill?: THREE.Mesh; lines?: THREE.LineSegments };
    if (group.fill) (group.fill.material as THREE.MeshBasicMaterial).color.setHex(hex);
    if (group.lines) (group.lines.material as THREE.LineBasicMaterial).color.setHex(hex);
  }

  setHover(cell: Cell | null): void {
    if (!this.hoverGroup.children.length) this.buildHoverGroup();
    const show = !!cell;
    this.hoverGroup.visible = show;
    if (!cell || !show) return;
    const half = (this.model?.size ?? 10) / 2;
    this.hoverGroup.position.set(cell.x + 0.5 - half, cell.y + 0.5 - half, cell.z + 0.5 - half);
  }

  private updateSelectionTransform(): void {
    const cell = this.selectedCell;
    if (!cell) return;
    const half = (this.model?.size ?? 10) / 2;
    this.selectionGroup.position.set(cell.x + 0.5 - half, cell.y + 0.5 - half, cell.z + 0.5 - half);
  }

  // ------------------------------------------------------------------ animation

  animateRotation(axis: Vec3, angle: number, seconds: number, done: () => void): void {
    const rotation = new THREE.Quaternion().setFromAxisAngle(
      new THREE.Vector3(axis[0], axis[1], axis[2]).normalize(),
      (angle * Math.PI) / 180,
    );
    const from = this.cubeGroup.quaternion.clone();
    const to = from.clone().multiply(rotation);
    this.rotationTween = { from, to, start: performance.now(), duration: seconds * 1000, done };
  }

  setOrientation(front: Vec3, up: Vec3, right: Vec3): void {
    const matrix = new THREE.Matrix4().set(
      right[0], right[1], right[2], 0,
      up[0], up[1], up[2], 0,
      -front[0], -front[1], -front[2], 0,
      0, 0, 0, 1,
    );
    this.cubeGroup.quaternion.setFromRotationMatrix(matrix);
    this.rotationTween = null;
  }

  animateYaw(target: number): void {
    this.yawTween = {
      from: this.yaw,
      to: (target * Math.PI) / 180,
      start: performance.now(),
      duration: 380,
    };
  }

  shake(): void {
    this.shakeStart = performance.now();
    this.shakeStrength = 1;
  }

  rumble(): void {
    this.shakeStart = performance.now();
    this.shakeStrength = 0.35;
  }

  /** Screen-space impulse used by the UI layer for menu transitions. */
  pulse(): void {
    this.shakeStart = performance.now();
    this.shakeStrength = 0.18;
  }

  // ------------------------------------------------------------------ picking

  pick(clientX: number, clientY: number): PickResult | null {
    if (!this.solid) return null;
    const rect = this.canvas.getBoundingClientRect();
    this.pointer.set(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    );
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObject(this.solid, false);
    for (const hit of hits) {
      if (hit.faceIndex === undefined || hit.faceIndex === null) continue;
      const quad = this.quads[Math.floor(hit.faceIndex / 2)];
      if (quad) return quad;
    }
    return null;
  }


  // ------------------------------------------------------------------ loop

  start(): void {
    this.lastFrame = performance.now();
    const loop = (now: number): void => {
      const dt = Math.min(0.05, (now - this.lastFrame) / 1000);
      this.lastFrame = now;
      this.elapsed += dt;
      this.tick(now, dt);
      this.renderer.render(this.scene, this.camera);
      this.frameHandle = requestAnimationFrame(loop);
    };
    this.frameHandle = requestAnimationFrame(loop);
  }

  stop(): void {
    cancelAnimationFrame(this.frameHandle);
  }

  private tick(now: number, _dt: number): void {
    if (this.rotationTween) {
      const tween = this.rotationTween;
      const t = Math.min(1, (now - tween.start) / tween.duration);
      this.cubeGroup.quaternion.slerpQuaternions(tween.from, tween.to, easeOutQuad(t));
      if (t >= 1) {
        this.rotationTween = null;
        tween.done();
      }
    }

    if (this.yawTween) {
      const tween = this.yawTween;
      const t = Math.min(1, (now - tween.start) / tween.duration);
      this.yaw = tween.from + (tween.to - tween.from) * easeOutQuad(t);
      this.viewGroup.rotation.y = this.yaw;
      this.viewGroup.rotation.x = (20 * Math.PI) / 180;
      if (t >= 1) this.yawTween = null;
    }

    if (this.selectionGroup.visible) {
      const scale = 1 + Math.sin(this.elapsed * 6) * 0.015;
      this.selectionGroup.scale.setScalar(scale);
    }

    if (now - this.shakeStart < 240 && this.shakeStrength > 0) {
      const elapsed = now - this.shakeStart;
      const decay = 1 - elapsed / 240;
      const offsetX = Math.sin(elapsed * 0.09) * 9 * decay * this.shakeStrength;
      const offsetY = Math.cos(elapsed * 0.11) * 7 * decay * this.shakeStrength;
      const worldPerPixel = (2 * Math.tan((this.camera.fov * Math.PI) / 360) * this.camera.position.z) / this.height;
      this.camera.position.x = offsetX * worldPerPixel;
      this.camera.position.y = this.verticalOffset + offsetY * worldPerPixel;
    } else {
      this.camera.position.x += (0 - this.camera.position.x) * 0.35;
      this.camera.position.y += (this.verticalOffset - this.camera.position.y) * 0.35;
    }
  }
}
