import { CubeModel } from "./model";
import { CellType, cellKey, sameCell, type Cell, type Density, type Vec3 } from "./types";
import { emitGameEvent } from "./events";
import {
  collectRay,
  hasSelectableMoves,
  isSelectableByView,
  rotateVec,
  viewFaceNormal,
} from "./geometry";

export type Phase = "menu" | "playing" | "over";

export interface SessionView {
  boardChanged(): void;
  statusChanged(): void;
  selectionChanged(): void;
  animateRotation(axis: Vec3, angle: number, seconds: number, done: () => void): void;
  setOrientation(front: Vec3, up: Vec3, right: Vec3): void;
  animateYaw(target: number): void;
  shake(): void;
  rumble(): void;
  onPower(cellType: CellType, player: number): void;
  onBanner(player: number): void;
  onGameOver(message: string): void;
}

export interface RemovedCell {
  cell: Cell;
  player: number;
}

export interface SessionStats {
  removals: number;
  multipliers: number;
  crumbles: number;
  rotations: number;
  turns: number;
}

const VIEW_NAMES = ["Front", "Right", "Back", "Left", "Top", "Bottom"] as const;

const FACE_FROM_VEC: Record<string, string> = {
  "0,0,1": "Front",
  "0,0,-1": "Back",
  "1,0,0": "Right",
  "-1,0,0": "Left",
  "0,-1,0": "Top",
  "0,1,0": "Bottom",
};

export function createViewName(front: Vec3): string {
  return FACE_FROM_VEC[front.join(",")] ?? "Front";
}

export const PLAYER_COLORS: readonly Vec3[] = [
  [0.2, 0.85, 0.8],
  [0.75, 0.45, 0.9],
];

const noopView: SessionView = {
  boardChanged() {},
  statusChanged() {},
  selectionChanged() {},
  animateRotation(_axis, _angle, _seconds, done) {
    done();
  },
  setOrientation() {},
  animateYaw() {},
  shake() {},
  rumble() {},
  onPower() {},
  onBanner() {},
  onGameOver() {},
};

/**
 * Port of game/game_root.py's GameScreenManager: turn order, scoring, crumble,
 * multiplier cascades and the AI player. Rendering is delegated to SessionView.
 */
export class GameSession {
  cube: CubeModel;
  view: SessionView;

  phase: Phase = "menu";
  gridSize: number;
  playerCount = 1;
  demoMode = false;
  tutorialMode = false;
  multipliersEnabled = true;
  multiplierDensity: Density = "normal";
  crumbleRate = 2;

  scores = [0, 0];
  wins = [0, 0];
  multiplierCounts: number[][] = [
    [0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0],
  ];
  currentPlayer = -1;
  gameOver = false;
  aiInProgress = false;

  front: Vec3 = [0, 0, 1];
  up: Vec3 = [0, -1, 0];
  right: Vec3 = [1, 0, 0];
  viewIndex = 0;
  isRotating = false;

  selected: Cell | null = null;
  selectedNormal: Vec3 | null = null;

  removedThisTurn: RemovedCell[] = [];
  removedLastTurn: RemovedCell[] = [];
  removedCells: RemovedCell[] = [];
  triggeredMultipliers = new Set<string>();
  showRemovedBorders = false;
  showClearedOnly = false;
  inputEnabled = true;

  stats: SessionStats = { removals: 0, multipliers: 0, crumbles: 0, rotations: 0, turns: 0 };

  private pendingRemovals = 0;
  private sequenceActive = false;
  private removalPauseSteps = 0;
  private turnsSinceShrink = 0;
  private shrinkFrontier = new Map<string, Cell>();
  private shrinkRemoved = new Set<string>();
  private timers = new Set<ReturnType<typeof setTimeout>>();

  constructor(view: SessionView = noopView, size = 10) {
    this.view = view;
    this.gridSize = size;
    this.cube = new CubeModel(size);
    this.resetOrientation();
  }

  private get eventMode(): "tutorial" | "demo" | "1p" | "2p" {
    if (this.tutorialMode) return "tutorial";
    if (this.demoMode) return "demo";
    return this.playerCount === 1 ? "1p" : "2p";
  }

  private emitSessionStart(): void {
    emitGameEvent("session.start", {
      mode: this.eventMode,
      size: this.gridSize,
      playerCount: this.playerCount,
      multipliers: this.multipliersEnabled,
      density: this.multiplierDensity,
      crumbleRate: this.crumbleRate,
    });
  }

  private emitTurnStart(): void {
    emitGameEvent("turn.start", {
      mode: this.eventMode,
      player: this.currentPlayer,
      turn: this.stats.turns + 1,
      scores: [...this.scores],
      crumbleIn: this.crumbleIn,
      view: this.viewName,
    });
  }

  private emitMoveComplete(): void {
    const player = this.currentPlayer;
    emitGameEvent("move.complete", {
      mode: this.eventMode,
      player,
      cleared: this.removedThisTurn.length,
      cells: this.removedThisTurn.map(({ cell }) => cell),
      points: this.removedThisTurn.length,
      score: player >= 0 ? this.scores[player] : 0,
      scores: [...this.scores],
      crumbleIn: this.crumbleIn,
      view: this.viewName,
    });
  }

  // ---------------------------------------------------------------- lifecycle

  openMenu(): void {
    this.phase = "menu";
    this.tutorialMode = false;
    this.clearTimers();
    this.currentPlayer = -1;
    this.aiInProgress = false;
    this.clearSelection();
    this.view.statusChanged();
  }

  startGame(
    size: number,
    playerCount: number,
    multipliersEnabled: boolean,
    multiplierDensity: Density,
    crumbleRate: number,
  ): void {
    this.playerCount = playerCount;
    this.demoMode = false;
    this.tutorialMode = false;
    this.configure(size, multipliersEnabled, multiplierDensity, crumbleRate);
    this.beginRound();
  }

  startDemo(size: number, multipliersEnabled: boolean, multiplierDensity: Density, crumbleRate: number): void {
    this.playerCount = 2;
    this.demoMode = true;
    this.tutorialMode = false;
    this.configure(size, multipliersEnabled, multiplierDensity, crumbleRate);
    this.beginRound();
  }

  /**
   * A short guided round on a 3-cube: no shell animation, one hand-placed
   * multiplier behind the centre block, human starts, crumble after two turns.
   */
  startTutorial(): void {
    this.tutorialMode = true;
    this.playerCount = 2;
    this.demoMode = false;
    this.configure(3, true, "few", 2);
    this.beginRound();

    for (const plane of this.cube.cellTypes) {
      for (const row of plane) row.fill(CellType.Normal);
    }
    this.cube.cellTypes[1][1][1] = CellType.Multi2x;

    this.currentPlayer = 0;
    this.aiInProgress = false;
    this.clearSelection();
    this.view.boardChanged();
    this.refreshStatus();
  }

  private configure(size: number, multipliersEnabled: boolean, density: Density, crumbleRate: number): void {
    this.multipliersEnabled = multipliersEnabled;
    this.multiplierDensity = density;
    this.crumbleRate = crumbleRate;
    if (size !== this.gridSize) {
      this.gridSize = size;
      this.cube = new CubeModel(size, multipliersEnabled, density);
    } else {
      this.cube.multipliersEnabled = multipliersEnabled;
      this.cube.multiplierDensity = density;
    }
  }

  private beginRound(): void {
    this.phase = "playing";
    this.clearTimers();
    this.emitSessionStart();
    this.newGame();
  }

  newGame(): void {
    this.cube.reset();
    this.scores = [0, 0];
    this.currentPlayer = -1;
    this.stats = { removals: 0, multipliers: 0, crumbles: 0, rotations: 0, turns: 0 };
    this.turnsSinceShrink = 0;
    this.shrinkFrontier = this.initialShrinkFrontier();
    this.shrinkRemoved = new Set();
    this.gameOver = false;
    this.aiInProgress = false;
    this.pendingRemovals = 0;
    this.sequenceActive = false;
    this.removalPauseSteps = 0;
    this.multiplierCounts = [
      [0, 0, 0, 0, 0],
      [0, 0, 0, 0, 0],
    ];
    this.removedThisTurn = [];
    this.removedLastTurn = [];
    this.removedCells = [];
    this.triggeredMultipliers = new Set();
    this.showClearedOnly = false;
    this.showRemovedBorders = false;
    this.clearSelection();
    this.resetOrientation();
    this.view.boardChanged();
    this.refreshStatus();
    if (this.tutorialMode) this.pickStartingPlayer();
    else this.animateNewGame();
  }

  // ---------------------------------------------------------------- geometry

  private resetOrientation(): void {
    this.front = [0, 0, 1];
    this.up = [0, -1, 0];
    this.right = [1, 0, 0];
    this.viewIndex = 0;
    this.view.setOrientation(this.front, this.up, this.right);
  }

  playerColor(player: number): Vec3 {
    return PLAYER_COLORS[player] ?? [1, 1, 1];
  }

  get viewName(): string {
    return VIEW_NAMES[this.viewIndex];
  }

  aiEnabled(): boolean {
    return !this.tutorialMode && (this.playerCount === 1 || this.demoMode);
  }

  /** Turns left before the next crumble, or Infinity when crumble is off. */
  get crumbleIn(): number {
    if (this.crumbleRate <= 0) return Number.POSITIVE_INFINITY;
    return Math.max(0, this.crumbleRate - this.turnsSinceShrink);
  }

  /** Cells a click on `cell` would clear, used for the aim preview. */
  previewCells(cell: Cell, normal: Vec3): Cell[] {
    const dir: Vec3 = [-normal[0], -normal[1], -normal[2]];
    return collectRay(this.cube.alive, this.gridSize, cell, dir);
  }

  // ---------------------------------------------------------------- input

  handleBoardClick(cell: Cell, normal: Vec3): void {
    if (!this.canInteract()) return;
    if (this.selected && sameCell(this.selected, cell)) {
      const usedNormal = this.selectedNormal ?? normal;
      const target = this.selected;
      this.clearSelection();
      this.removeRay(target, usedNormal);
      return;
    }
    this.selected = cell;
    this.selectedNormal = normal;
    this.view.selectionChanged();
  }

  canInteract(): boolean {
    return this.inputEnabled && !this.gameOver && this.phase === "playing";
  }

  get busy(): boolean {
    return this.isRotating || this.sequenceActive || this.aiInProgress;
  }

  get viewNormal(): Vec3 {
    return viewFaceNormal(this.front);
  }

  clearSelection(): void {
    this.selected = null;
    this.selectedNormal = null;
    this.view.selectionChanged();
  }

  rotate(direction: "up" | "down" | "left" | "right"): void {
    if (this.isRotating || this.gameOver) return;
    const { axis, angle } =
      direction === "left" || direction === "right"
        ? { axis: this.up, angle: direction === "right" ? 90 : -90 }
        : { axis: this.right, angle: direction === "up" ? 90 : -90 };

    const target = {
      front: rotateVec(this.front, axis, angle),
      up: rotateVec(this.up, axis, angle),
      right: rotateVec(this.right, axis, angle),
    };

    this.isRotating = true;
    this.stats.rotations += 1;
    this.view.animateRotation(axis, angle, 0.25, () => {
      this.front = target.front;
      this.up = target.up;
      this.right = target.right;
      this.viewIndex = VIEW_NAMES.indexOf(createViewName(this.front) as (typeof VIEW_NAMES)[number]);
      if (this.viewIndex < 0) this.viewIndex = 0;
      this.isRotating = false;
      this.clearSelection();
      this.view.statusChanged();
    });
  }

  // ---------------------------------------------------------------- removal

  removeRay(cell: Cell, normal: Vec3, ignoreGaps = false, startOffset = 0): void {
    const dir: Vec3 = [-normal[0], -normal[1], -normal[2]];
    const cells = collectRay(this.cube.alive, this.gridSize, cell, dir, { startOffset, ignoreGaps });
    if (cells.length === 0) return;

    this.sequenceActive = true;
    this.pendingRemovals += cells.length;
    let delay = 0;
    for (const target of cells) {
      delay += 0.05;
      if (this.removalPauseSteps > 0) {
        delay += this.removalPauseSteps * 0.05;
        this.removalPauseSteps = 0;
      }
      this.after(() => this.removeOne(target), delay * 1000);
    }
  }

  private removeOne(cell: Cell): void {
    const { x, y, z } = cell;
    const cellType = this.cube.cellTypes[z][y][x];
    this.cube.remove(x, y, z);

    if (this.currentPlayer >= 0) {
      this.cube.markNeighborFaces(x, y, z, this.currentPlayer);
      const record = { cell: { x, y, z }, player: this.currentPlayer };
      this.removedThisTurn.push(record);
      this.removedCells.push(record);
      if (cellType !== CellType.Normal) this.triggeredMultipliers.add(cellKey(cell));
      this.scores[this.currentPlayer] += 1;
      this.stats.removals += 1;
    }

    if (cellType === CellType.Normal && this.hasAdjacentSpecial(cell)) this.view.rumble();

    this.triggerMultiplier(cell, cellType);

    if (this.pendingRemovals > 0) this.pendingRemovals -= 1;
    const finished = this.sequenceActive && this.pendingRemovals === 0;
    if (finished) this.sequenceActive = false;

    this.view.boardChanged();
    this.refreshStatus();

    if (finished) {
      this.emitMoveComplete();
      this.advanceTurn();
    }
  }

  private hasAdjacentSpecial(cell: Cell): boolean {
    for (const [dx, dy, dz] of [
      [0, 0, -1],
      [0, 0, 1],
      [-1, 0, 0],
      [1, 0, 0],
      [0, -1, 0],
      [0, 1, 0],
    ]) {
      const nx = cell.x + dx;
      const ny = cell.y + dy;
      const nz = cell.z + dz;
      if (!this.cube.inBounds(nx, ny, nz)) continue;
      if (this.cube.alive[nz][ny][nx] && this.cube.cellTypes[nz][ny][nx] !== CellType.Normal) return true;
    }
    return false;
  }

  private triggerMultiplier(cell: Cell, cellType: CellType): void {
    if (cellType === CellType.Normal) return;

    if (this.currentPlayer >= 0) this.multiplierCounts[this.currentPlayer][cellType] += 1;
    this.stats.multipliers += 1;
    this.view.onPower(cellType, this.currentPlayer);
    emitGameEvent("multiplier.trigger", {
      mode: this.eventMode,
      player: this.currentPlayer,
      cellType,
      cell,
      scores: [...this.scores],
    });

    this.removalPauseSteps = Math.max(this.removalPauseSteps, 4);
    const axes: Vec3[] = [this.normalizeAxis(this.right)];
    if (cellType === CellType.Multi4x || cellType === CellType.Multi4xPower) {
      axes.push(this.normalizeAxis(this.up));
    }
    const ignoreGaps = cellType === CellType.Multi2xPower || cellType === CellType.Multi4xPower;

    for (const axis of axes) {
      if (axis[0] === 0 && axis[1] === 0 && axis[2] === 0) continue;
      this.removeRay(cell, axis, ignoreGaps, 1);
      this.removeRay(cell, [-axis[0], -axis[1], -axis[2]], ignoreGaps, 1);
    }
  }

  private normalizeAxis(vec: Vec3): Vec3 {
    return [Math.round(vec[0]), Math.round(vec[1]), Math.round(vec[2])];
  }

  // ---------------------------------------------------------------- turns

  private advanceTurn(): void {
    this.currentPlayer = 1 - this.currentPlayer;
    this.stats.turns += 1;
    this.clearSelection();
    this.removedLastTurn = this.removedThisTurn;
    this.removedThisTurn = [];
    this.aiInProgress = false;
    this.turnsSinceShrink += 1;

    this.view.onBanner(this.currentPlayer);
    this.view.boardChanged();

    if (this.crumbleRate > 0 && this.turnsSinceShrink >= this.crumbleRate) {
      this.turnsSinceShrink = 0;
      this.applyAutoShrink();
    }

    this.refreshStatus();
    if (this.checkGameOver()) return;
    this.emitTurnStart();
    this.maybeStartAiTurn(this.demoMode ? 1.2 : 0.6);
  }

  refreshStatus(): void {
    if (this.gameOver || this.demoMode || (this.aiEnabled() && this.currentPlayer === 1)) {
      this.inputEnabled = false;
    } else {
      this.inputEnabled = true;
    }
    const yaw = this.currentPlayer === 0 ? 5 : this.currentPlayer === 1 ? -5 : 0;
    this.view.animateYaw(yaw);
    this.view.statusChanged();
  }

  private checkGameOver(): boolean {
    if (hasSelectableMoves(this.cube.alive, this.gridSize, this.front)) return false;

    this.gameOver = true;
    this.phase = "over";
    this.aiInProgress = false;
    this.inputEnabled = false;
    this.showClearedOnly = true;
    this.clearSelection();

    let message: string;
    if (this.scores[0] > this.scores[1]) {
      message = "Player 1 Wins";
      this.wins[0] += 1;
    } else if (this.scores[1] > this.scores[0]) {
      message = "Player 2 Wins";
      this.wins[1] += 1;
    } else {
      message = "Tie Game";
    }

    const winner =
      this.scores[0] === this.scores[1] ? null : this.scores[0] > this.scores[1] ? 0 : 1;
    const humanPlayer =
      this.playerCount === 1 && !this.demoMode && !this.tutorialMode ? 0 : null;
    let result: "win" | "loss" | "tie" | "finished";
    if (humanPlayer === null) {
      result = winner === null ? "tie" : "finished";
    } else {
      result =
        this.scores[humanPlayer] === this.scores[1 - humanPlayer]
          ? "tie"
          : this.scores[humanPlayer] > this.scores[1 - humanPlayer]
            ? "win"
            : "loss";
    }
    emitGameEvent("game.over", {
      mode: this.eventMode,
      message,
      winner,
      humanPlayer,
      result,
      scores: [...this.scores],
      stats: { ...this.stats },
      view: this.viewName,
    });

    this.view.boardChanged();
    this.refreshStatus();
    this.view.onGameOver(message);
    return true;
  }

  private applyAutoShrink(): void {
    if (this.shrinkFrontier.size === 0) return;
    const size = this.cube.size;
    const toRemove: Cell[] = [];
    for (const cell of this.shrinkFrontier.values()) {
      if (!this.cube.inBounds(cell.x, cell.y, cell.z)) continue;
      if (this.cube.alive[cell.z][cell.y][cell.x]) toRemove.push(cell);
    }
    if (toRemove.length === 0) return;

    const next = new Map<string, Cell>();
    for (const cell of toRemove) {
      this.cube.remove(cell.x, cell.y, cell.z);
      this.shrinkRemoved.add(cellKey(cell));
      for (const [dx, dy, dz] of [
        [1, 0, 0],
        [-1, 0, 0],
        [0, 1, 0],
        [0, -1, 0],
        [0, 0, 1],
        [0, 0, -1],
      ]) {
        const nx = cell.x + dx;
        const ny = cell.y + dy;
        const nz = cell.z + dz;
        if (nx < 0 || nx >= size || ny < 0 || ny >= size || nz < 0 || nz >= size) continue;
        const key = `${nx},${ny},${nz}`;
        if (this.shrinkRemoved.has(key)) continue;
        next.set(key, { x: nx, y: ny, z: nz });
      }
    }
    this.shrinkFrontier = next;
    this.stats.crumbles += 1;
    this.view.shake();
    this.view.boardChanged();
    emitGameEvent("board.crumble", {
      mode: this.eventMode,
      removed: toRemove.length,
      crumbleIn: this.crumbleIn,
      turn: this.stats.turns,
    });
  }

  private initialShrinkFrontier(): Map<string, Cell> {
    const size = this.cube.size;
    const frontier = new Map<string, Cell>();
    if (size <= 0) return frontier;
    const last = size - 1;
    for (const [x, y, z] of [
      [0, 0, 0],
      [0, 0, last],
      [0, last, 0],
      [0, last, last],
      [last, 0, 0],
      [last, 0, last],
      [last, last, 0],
      [last, last, last],
    ]) {
      frontier.set(`${x},${y},${z}`, { x, y, z });
    }
    return frontier;
  }

  // ---------------------------------------------------------------- intro

  private animateNewGame(): void {
    const size = this.cube.size;
    for (let z = 0; z < size; z += 1) {
      for (let y = 0; y < size; y += 1) {
        for (let x = 0; x < size; x += 1) this.cube.setAlive(x, y, z, false);
      }
    }

    const centerA = Math.floor(size / 2) - 1;
    const centerB = Math.floor(size / 2);
    const shells = new Map<number, Cell[]>();
    for (let z = 0; z < size; z += 1) {
      for (let y = 0; y < size; y += 1) {
        for (let x = 0; x < size; x += 1) {
          const dist = Math.max(
            Math.min(Math.abs(x - centerA), Math.abs(x - centerB)),
            Math.min(Math.abs(y - centerA), Math.abs(y - centerB)),
            Math.min(Math.abs(z - centerA), Math.abs(z - centerB)),
          );
          const bucket = shells.get(dist);
          if (bucket) bucket.push({ x, y, z });
          else shells.set(dist, [{ x, y, z }]);
        }
      }
    }

    this.view.boardChanged();
    const keys = [...shells.keys()].sort((a, b) => a - b);
    this.playShellSequence(shells, keys, 0);
  }

  private playShellSequence(shells: Map<number, Cell[]>, keys: number[], index: number): void {
    if (index >= keys.length) {
      this.resetViewOrientation();
      return;
    }
    for (const cell of shells.get(keys[index]) ?? []) {
      this.cube.setAlive(cell.x, cell.y, cell.z, true);
    }
    this.view.boardChanged();

    if (index === keys.length - 1) {
      this.resetViewOrientation();
      return;
    }
    this.after(() => this.shellRotation(shells, keys, index + 1), 120);
  }

  private shellRotation(shells: Map<number, Cell[]>, keys: number[], nextIndex: number): void {
    const axis = this.up;
    const angle = 90;
    const target = {
      front: rotateVec(this.front, axis, angle),
      up: rotateVec(this.up, axis, angle),
      right: rotateVec(this.right, axis, angle),
    };
    this.view.animateRotation(axis, angle, 0.22, () => {
      this.front = target.front;
      this.up = target.up;
      this.right = target.right;
      this.playShellSequence(shells, keys, nextIndex);
    });
  }

  private resetViewOrientation(): void {
    this.front = [0, 0, 1];
    this.up = [0, -1, 0];
    this.right = [1, 0, 0];
    this.viewIndex = 0;
    this.view.setOrientation(this.front, this.up, this.right);
    this.view.boardChanged();
    this.refreshStatus();
    this.pickStartingPlayer();
  }

  private pickStartingPlayer(): void {
    this.currentPlayer = this.tutorialMode ? 0 : Math.random() < 0.5 ? 0 : 1;
    this.view.onBanner(this.currentPlayer);
    this.refreshStatus();
    this.emitTurnStart();
    this.maybeStartAiTurn(this.demoMode ? 1.4 : 1.0);
  }

  // ---------------------------------------------------------------- AI

  maybeStartAiTurn(delay: number): void {
    if (!this.aiEnabled() || this.gameOver) return;
    if (this.phase !== "playing") return;
    if (!this.demoMode && this.currentPlayer !== 1) return;
    if (this.aiInProgress) return;
    this.aiInProgress = true;
    this.after(() => this.aiRotateSequence(Math.floor(Math.random() * 4)), delay * 1000);
  }

  private aiRotateSequence(remaining: number): void {
    if (!this.aiEnabled() || this.phase !== "playing" || this.gameOver) {
      this.aiInProgress = false;
      return;
    }
    if (!this.demoMode && this.currentPlayer !== 1) {
      this.aiInProgress = false;
      return;
    }
    if (remaining <= 0) {
      this.after(() => this.aiSelectCube(), 300);
      return;
    }
    if (this.isRotating) {
      this.after(() => this.aiRotateSequence(remaining), 100);
      return;
    }
    const directions = ["up", "down", "left", "right"] as const;
    this.rotate(directions[Math.floor(Math.random() * directions.length)]);
    const delay = 600 + Math.random() * 300;
    this.after(() => this.aiRotateSequence(remaining - 1), delay);
  }

  private aiSelectCube(): void {
    if (!this.aiEnabled() || this.phase !== "playing" || this.gameOver) {
      this.aiInProgress = false;
      return;
    }
    if (!this.demoMode && this.currentPlayer !== 1) {
      this.aiInProgress = false;
      return;
    }
    const candidates = this.selectableCells();
    if (candidates.length === 0) {
      this.aiInProgress = false;
      return;
    }
    const cell = candidates[Math.floor(Math.random() * candidates.length)];
    this.selected = cell;
    this.selectedNormal = viewFaceNormal(this.front);
    this.view.selectionChanged();
    this.after(() => this.aiConfirmCube(cell), 450);
  }

  private aiConfirmCube(cell: Cell): void {
    if (!this.aiEnabled() || this.phase !== "playing" || this.gameOver) {
      this.aiInProgress = false;
      return;
    }
    if (!this.demoMode && this.currentPlayer !== 1) {
      this.aiInProgress = false;
      return;
    }
    const normal = this.aiFaceNormal();
    this.clearSelection();
    this.removeRay(cell, normal);
  }

  selectableCells(): Cell[] {
    const cubes: Cell[] = [];
    for (let z = 0; z < this.gridSize; z += 1) {
      for (let y = 0; y < this.gridSize; y += 1) {
        for (let x = 0; x < this.gridSize; x += 1) {
          if (!this.cube.alive[z][y][x]) continue;
          if (isSelectableByView(this.cube.alive, this.gridSize, { x, y, z }, this.front)) {
            cubes.push({ x, y, z });
          }
        }
      }
    }
    return cubes;
  }

  private aiFaceNormal(): Vec3 {
    const [fx, fy, fz] = this.front;
    const ax = Math.abs(fx);
    const ay = Math.abs(fy);
    const az = Math.abs(fz);
    if (ax >= ay && ax >= az) return [Math.round(-fx), 0, 0];
    if (ay >= ax && ay >= az) return [0, Math.round(-fy), 0];
    return [0, 0, Math.round(-fz)];
  }

  // ---------------------------------------------------------------- utils

  get pendingClearCells(): Cell[] {
    if (!this.selected || !this.selectedNormal) return [];
    const dir: Vec3 = [-this.selectedNormal[0], -this.selectedNormal[1], -this.selectedNormal[2]];
    return collectRay(this.cube.alive, this.gridSize, this.selected, dir);
  }

  private after(fn: () => void, ms: number): void {
    const handle = setTimeout(() => {
      this.timers.delete(handle);
      fn();
    }, ms);
    this.timers.add(handle);
  }

  clearTimers(): void {
    for (const handle of this.timers) clearTimeout(handle);
    this.timers.clear();
  }
}
