import "./styles.css";
import { BoardRenderer, type PickResult } from "./render/renderer";
import { GameSession, type SessionView } from "./game/session";
import { CellType, type Vec3 } from "./game/types";
import { Coach } from "./ui/coach";
import { Hud } from "./ui/hud";
import { Menu, type MenuState } from "./ui/menu";
import { Rules } from "./ui/rules";
import { Tutorial } from "./ui/tutorial";
import { emitGameEvent } from "./game/events";

const canvas = document.querySelector<HTMLCanvasElement>("#board")!;
const titleEl = document.querySelector<HTMLElement>("#title")!;
const menuEl = document.querySelector<HTMLElement>("#menu")!;
const hudEl = document.querySelector<HTMLElement>("#hud")!;
const rulesEl = document.querySelector<HTMLElement>("#rules")!;
const coachEl = document.querySelector<HTMLElement>("#coach")!;
const splashEl = document.querySelector<HTMLElement>("#splash")!;
const previewTip = document.querySelector<HTMLElement>("#preview-tip")!;

const renderer = new BoardRenderer(canvas);

let session!: GameSession;
let lastState: MenuState | null = null;
let screen: "title" | "setup" | "game" | "tutorial" = "title";
let hover: PickResult | null = null;
let xrayHeld = false;
let xrayPinned = false;

// ------------------------------------------------------------------ session view

const view: SessionView = {
  boardChanged() {
    if (!session) return;
    renderer.setBoard(session.cube, {
      thisTurn: session.removedThisTurn,
      lastTurn: session.removedLastTurn,
      all: session.removedCells,
      triggered: session.triggeredMultipliers,
      showHistory: session.showRemovedBorders,
      xray: session.showClearedOnly,
    });
    renderer.setSelection(session.selected);
    syncPreview();
  },
  statusChanged() {
    if (!session) return;
    hud.update(session);
    renderer.setPlayerColor(session.currentPlayer >= 0 ? session.currentPlayer : null);
  },
  selectionChanged() {
    if (!session) return;
    renderer.setSelection(session.selected);
    syncPreview();
  },
  animateRotation(axis: Vec3, angle: number, seconds: number, done: () => void) {
    renderer.animateRotation(axis, angle, seconds, done);
  },
  setOrientation(front: Vec3, up: Vec3, right: Vec3) {
    renderer.setOrientation(front, up, right);
  },
  animateYaw(target: number) {
    renderer.animateYaw(target);
  },
  shake() {
    renderer.shake();
  },
  rumble() {
    renderer.rumble();
  },
  onPower(cellType: CellType, player: number) {
    if (player >= 0) hud.flash(player, cellType);
  },
  onBanner(player: number) {
    hud.banner(player);
  },
  onGameOver(message: string) {
    window.setTimeout(() => hud.showEndgame(message), 420);
  },
};

session = new GameSession(view, 10);

// ------------------------------------------------------------------ autoplay

let autoplayActive = false;
let autoplayUntil = 0;
let autoplayMoves = 0;
let autoplayTimer: ReturnType<typeof window.setTimeout> | null = null;

function scheduleAutoplay(delay = 400): void {
  if (!autoplayActive) return;
  if (autoplayTimer) window.clearTimeout(autoplayTimer);
  autoplayTimer = window.setTimeout(autoplayStep, delay);
}

function stopAutoplay(reason = "manual"): void {
  if (!autoplayActive) return;
  autoplayActive = false;
  if (autoplayTimer) {
    window.clearTimeout(autoplayTimer);
    autoplayTimer = null;
  }
  emitGameEvent("autoplay.stop", { reason, player: 0 });
}

function autoplayStep(): void {
  autoplayTimer = null;
  if (!autoplayActive) return;
  if (Date.now() >= autoplayUntil) {
    stopAutoplay("timeout");
    return;
  }
  if (!session || screen !== "game" || session.gameOver || session.phase !== "playing") {
    stopAutoplay(session?.gameOver ? "game-over" : "screen");
    return;
  }
  if (session.currentPlayer !== 0 || !session.canInteract() || session.busy) {
    scheduleAutoplay(320);
    return;
  }

  const normal = session.viewNormal;
  const moves = session.selectableCells().map((cell) => ({
    cell,
    count: session.previewCells(cell, normal).length,
  }));
  if (moves.length === 0) {
    scheduleAutoplay(400);
    return;
  }

  autoplayMoves += 1;
  if (autoplayMoves % 4 === 0) {
    const directions = ["left", "right", "up", "down"] as const;
    const direction =
      directions[Math.floor(Math.random() * directions.length)];
    emitGameEvent("autoplay.input", {
      input: `rotate-${direction}`,
      direction,
      player: 0,
    });
    session.rotate(direction);
    scheduleAutoplay(620);
    return;
  }

  moves.sort((left, right) => right.count - left.count);
  const target = moves[0].cell;
  emitGameEvent("autoplay.input", { input: "press", player: 0 });
  session.handleBoardClick(target, normal);
  session.handleBoardClick(target, normal);
  scheduleAutoplay(680);
}

function startAutoplay(seconds = 60): boolean {
  if (autoplayActive) return true;
  if (screen !== "game" || !session || session.phase !== "playing" || session.gameOver) {
    return false;
  }
  if (session.playerCount !== 1 || session.demoMode || session.tutorialMode) {
    return false;
  }
  autoplayActive = true;
  autoplayUntil = Date.now() + Math.max(5, seconds) * 1000;
  autoplayMoves = 0;
  emitGameEvent("autoplay.start", { seconds, player: 0 });
  scheduleAutoplay(260);
  return true;
}

function stopAutoplayOnUser(event: Event): void {
  if (!autoplayActive) return;
  const target = event.target;
  if (target instanceof Element && target.closest("#idx-agent, #idx-avatar-stage")) {
    return;
  }
  stopAutoplay("user");
}

window.addEventListener("pointerdown", stopAutoplayOnUser, true);
window.addEventListener("keydown", stopAutoplayOnUser, true);

// ------------------------------------------------------------------ ui

const hud = new Hud(hudEl, {
  onAgain: () => {
    if (lastState) startRound(lastState, session.demoMode);
    else showSetup();
  },
  onMenu: () => showSetup(),
});

const menu = new Menu(menuEl, {
  onStart: (state) => startRound(state, false),
  onDemo: (state) => startRound(state, true),
});

let tutorial!: Tutorial;
const rules = new Rules(rulesEl, { onTutorial: () => startTutorial() });
const coach = new Coach(coachEl, {
  onNext: () => tutorial.next(),
  onSkip: () => tutorial.exit(),
});

tutorial = new Tutorial({
  session: () => session,
  coach,
  onFinish: () => showSetup(),
  onExit: () => showSetup(),
});

// ------------------------------------------------------------------ screens

function showTitle(): void {
  stopAutoplay("screen");
  tutorial.stop();
  resetXray();
  rules.close();
  session.openMenu();
  hud.hide();
  hud.hideEndgame();
  hover = null;
  renderer.setHover(null);
  renderer.setPreview(null);
  previewTip.classList.add("hidden");
  document.body.classList.remove("playing", "tutorial", "gameover", "demo");
  titleEl.classList.remove("hidden");
  menuEl.classList.add("hidden");
  screen = "title";
}

function showSetup(): void {
  stopAutoplay("screen");
  tutorial.stop();
  resetXray();
  rules.close();
  session.openMenu();
  hud.hide();
  hud.hideEndgame();
  hover = null;
  renderer.setHover(null);
  renderer.setPreview(null);
  previewTip.classList.add("hidden");
  document.body.classList.remove("playing", "tutorial", "gameover", "demo");
  titleEl.classList.add("hidden");
  menuEl.classList.remove("hidden");
  menu.show(lastState ?? undefined);
  screen = "setup";
}

function startRound(state: MenuState, demo: boolean): void {
  stopAutoplay("screen");
  lastState = state;
  tutorial.stop();
  resetXray();
  rules.close();
  titleEl.classList.add("hidden");
  menuEl.classList.add("hidden");
  hud.hideEndgame();
  hud.show();
  renderer.setFrame(1, 0.03);
  document.body.classList.add("playing");
  document.body.classList.remove("tutorial", "gameover");
  screen = "game";
  if (demo) session.startDemo(state.size, state.multipliers, state.density, state.crumble);
  else session.startGame(state.size, state.mode, state.multipliers, state.density, state.crumble);
  renderer.pulse();
}

function startTutorial(): void {
  stopAutoplay("screen");
  rules.close();
  resetXray();
  titleEl.classList.add("hidden");
  menuEl.classList.add("hidden");
  hud.hideEndgame();
  hud.show();
  renderer.setFrame(1.35, 0.1);
  document.body.classList.add("playing", "tutorial");
  document.body.classList.remove("gameover");
  screen = "tutorial";
  tutorial.start();
}

// ------------------------------------------------------------------ aim preview

function syncPreview(): void {
  if (!session || (screen !== "game" && screen !== "tutorial")) {
    renderer.setPreview(null);
    return;
  }
  if (session.selected) {
    renderer.setPreview(session.pendingClearCells);
    previewTip.classList.add("hidden");
    return;
  }
  if (hover) renderer.setPreview(session.previewCells(hover.cell, hover.normal));
  else renderer.setPreview(null);
}

function showHoverTip(event: PointerEvent): void {
  if (!hover || session.selected) {
    previewTip.classList.add("hidden");
    return;
  }
  const cells = session.previewCells(hover.cell, hover.normal);
  if (cells.length === 0) {
    previewTip.classList.add("hidden");
    return;
  }
  previewTip.textContent = `Clears ${cells.length} block${cells.length === 1 ? "" : "s"}`;
  previewTip.style.left = `${event.clientX}px`;
  previewTip.style.top = `${event.clientY}px`;
  previewTip.classList.remove("hidden");
}

function isPlaying(): boolean {
  return screen === "game" || screen === "tutorial";
}

function refreshXray(): void {
  const on = xrayHeld || xrayPinned;
  document.querySelector("#xray-btn")?.classList.toggle("active", on);
  if (!session || session.gameOver) return;
  if (session.showClearedOnly === on) return;
  session.showClearedOnly = on;
  view.boardChanged();
}

function resetXray(): void {
  xrayHeld = false;
  xrayPinned = false;
  refreshXray();
}

// ------------------------------------------------------------------ pointer

let hoverFrame = 0;

canvas.addEventListener("pointermove", (event) => {
  if (screen === "title" || screen === "setup" || rules.isOpen()) return;
  if (event.pointerType !== "mouse" || hoverFrame) return;
  hoverFrame = requestAnimationFrame(() => {
    hoverFrame = 0;
    if (!session.canInteract()) {
      hover = null;
      renderer.setHover(null);
      renderer.setPreview(null);
      previewTip.classList.add("hidden");
      canvas.style.cursor = "default";
      return;
    }
    hover = renderer.pick(event.clientX, event.clientY);
    renderer.setHover(hover?.cell ?? null);
    canvas.style.cursor = hover ? "pointer" : "default";
    syncPreview();
    showHoverTip(event);
  });
});

canvas.addEventListener("pointerleave", () => {
  hover = null;
  renderer.setHover(null);
  renderer.setPreview(null);
  previewTip.classList.add("hidden");
  canvas.style.cursor = "default";
});

canvas.addEventListener("pointerdown", (event) => {
  if (!isPlaying() || rules.isOpen()) return;
  if (event.pointerType === "mouse" && event.button !== 0) return;
  if (!session.canInteract()) return;
  const hit = renderer.pick(event.clientX, event.clientY);
  if (!hit) return;
  hover = hit;
  renderer.setHover(null);
  previewTip.classList.add("hidden");
  session.handleBoardClick(hit.cell, hit.normal);
});

canvas.addEventListener("contextmenu", (event) => event.preventDefault());

// ------------------------------------------------------------------ keyboard

window.addEventListener("keydown", (event) => {
  const key = event.key.toLowerCase();

  if (rules.isOpen()) {
    if (key === "escape") rules.close();
    return;
  }

  if (screen === "title") {
    if (key === "enter" || key === " " || key === "s" || key === "p") {
      showSetup();
      event.preventDefault();
    } else if (key === "h" || key === "?") {
      rules.open();
    } else if (key === "t") {
      startTutorial();
    }
    return;
  }

  if (screen === "setup") {
    if (key === "1" || key === "2") {
      menu.setMode(Number(key));
      event.preventDefault();
    } else if (/^[5-9]$/.test(key)) {
      menu.setSize(Number(key));
      event.preventDefault();
    } else if (key === "0") {
      menu.setSize(10);
      event.preventDefault();
    } else if (key === "s" || key === "enter") {
      menu.start();
      event.preventDefault();
    } else if (key === "d") {
      menu.demo();
      event.preventDefault();
    } else if (key === "escape" || key === "backspace") {
      showTitle();
      event.preventDefault();
    }
    return;
  }

  if (event.key === "Shift") {
    xrayHeld = true;
    refreshXray();
    return;
  }

  if (key === "x") {
    xrayPinned = !xrayPinned;
    refreshXray();
    return;
  }

  if (key === "n" || key === "escape") {
    if (screen === "tutorial") tutorial.exit();
    else showSetup();
    event.preventDefault();
    return;
  }

  if (key === "d") {
    if (!session.gameOver) {
      session.showRemovedBorders = !session.showRemovedBorders;
      view.boardChanged();
    }
    return;
  }

  const directions: Record<string, "up" | "down" | "left" | "right"> = {
    arrowup: "up",
    arrowdown: "down",
    arrowleft: "left",
    arrowright: "right",
  };
  const direction = directions[key];
  if (direction && session.canInteract()) {
    session.rotate(direction);
    event.preventDefault();
  }
});

window.addEventListener("keyup", (event) => {
  if (event.key !== "Shift") return;
  xrayHeld = false;
  refreshXray();
});

window.addEventListener("blur", () => {
  xrayHeld = false;
  refreshXray();
});

// ------------------------------------------------------------------ buttons

document.querySelector("#play-btn")?.addEventListener("click", () => showSetup());
document.querySelector("#howto-btn")?.addEventListener("click", () => rules.open());
document.querySelector("#tutorial-btn")?.addEventListener("click", () => startTutorial());
document.querySelector("#setup-back")?.addEventListener("click", () => showTitle());
document.querySelector("#help-btn")?.addEventListener("click", () => rules.open());
document.querySelector("#xray-btn")?.addEventListener("click", () => {
  xrayPinned = !xrayPinned;
  refreshXray();
});

for (const button of document.querySelectorAll<HTMLButtonElement>("#rotate-controls button")) {
  button.addEventListener("click", () => {
    const direction = button.dataset.dir as "up" | "down" | "left" | "right" | undefined;
    if (direction && session.canInteract()) session.rotate(direction);
  });
}

// ------------------------------------------------------------------ boot

renderer.start();
showTitle();

requestAnimationFrame(() => {
  window.setTimeout(() => splashEl.classList.add("done"), 420);
});

// Exposed for automated smoke tests.
declare global {
  interface Window {
    __seekdepth?: {
      session: () => GameSession;
      renderer: BoardRenderer;
      menu: Menu;
      rules: Rules;
      tutorial: Tutorial;
      screen: () => string;
      selectableCells: () => ReturnType<GameSession["selectableCells"]>;
    };
    seekdepth?: {
      version: number;
      control: {
        startAutoplay: (seconds?: number) => boolean;
        stopAutoplay: (reason?: string) => void;
        isAutoplaying: () => boolean;
      };
      actions: {
        openRules: () => boolean;
        startQuickGame: () => boolean;
        startTutorial: () => boolean;
        takeWheel: (seconds?: number) => boolean;
        getScreen: () => string;
      };
    };
  }
}

window.__seekdepth = {
  session: () => session,
  renderer,
  menu,
  rules,
  tutorial,
  screen: () => screen,
  selectableCells: () => session.selectableCells(),
};

window.seekdepth = {
  version: 1,
  control: {
    startAutoplay,
    stopAutoplay,
    isAutoplaying: () => autoplayActive,
  },
  actions: {
    openRules: () => {
      rules.open();
      return true;
    },
    startQuickGame: () => {
      startRound(lastState ?? menu.state, false);
      return true;
    },
    startTutorial: () => {
      startTutorial();
      return true;
    },
    takeWheel: (seconds = 60) => {
      startRound(lastState ?? menu.state, false);
      return startAutoplay(seconds);
    },
    getScreen: () => screen,
  },
};
