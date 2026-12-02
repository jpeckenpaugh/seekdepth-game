import "./styles.css";
import { BoardRenderer } from "./render/renderer";
import { GameSession, type SessionView } from "./game/session";
import { CellType, type Vec3 } from "./game/types";
import { Hud } from "./ui/hud";
import { Menu, type MenuState } from "./ui/menu";

const canvas = document.querySelector<HTMLCanvasElement>("#board")!;
const menuEl = document.querySelector<HTMLElement>("#menu")!;
const hudEl = document.querySelector<HTMLElement>("#hud")!;
const splashEl = document.querySelector<HTMLElement>("#splash")!;

const renderer = new BoardRenderer(canvas);

let session: GameSession;
let lastState: MenuState | null = null;

const hud = new Hud(hudEl, {
  onAgain: () => {
    if (lastState) startRound(lastState, session.demoMode);
    else openMenu();
  },
  onMenu: () => openMenu(),
});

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
  },
  statusChanged() {
    if (!session) return;
    hud.update(session);
    renderer.setPlayerColor(session.currentPlayer >= 0 ? session.currentPlayer : null);
  },
  selectionChanged() {
    if (!session) return;
    renderer.setSelection(session.selected);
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

const menu = new Menu(menuEl, {
  onStart: (state) => startRound(state, false),
  onDemo: (state) => startRound(state, true),
});

function startRound(state: MenuState, demo: boolean): void {
  lastState = state;
  menu.hide();
  hud.hideEndgame();
  hud.show();
  document.body.classList.add("playing");
  if (demo) session.startDemo(state.size, state.multipliers, state.density, state.crumble);
  else session.startGame(state.size, state.mode, state.multipliers, state.density, state.crumble);
  renderer.pulse();
}

function openMenu(): void {
  session.openMenu();
  renderer.setHover(null);
  hud.hide();
  hud.hideEndgame();
  document.body.classList.remove("playing", "gameover", "demo");
  menu.show(lastState ?? undefined);
}

// -------------------------------------------------------------------- pointer

let hoverFrame = 0;

canvas.addEventListener("pointermove", (event) => {
  if (event.pointerType !== "mouse" || hoverFrame) return;
  hoverFrame = requestAnimationFrame(() => {
    hoverFrame = 0;
    if (!session.canInteract() || session.showClearedOnly) {
      renderer.setHover(null);
      canvas.style.cursor = "default";
      return;
    }
    const hit = renderer.pick(event.clientX, event.clientY);
    renderer.setHover(hit?.cell ?? null);
    canvas.style.cursor = hit ? "pointer" : "default";
  });
});

canvas.addEventListener("pointerleave", () => {
  renderer.setHover(null);
  canvas.style.cursor = "default";
});

canvas.addEventListener("pointerdown", (event) => {
  if (event.pointerType === "mouse" && event.button !== 0) return;
  if (!session.canInteract() || session.showClearedOnly) return;
  const hit = renderer.pick(event.clientX, event.clientY);
  if (!hit) return;
  renderer.setHover(null);
  session.handleBoardClick(hit.cell, hit.normal);
});

canvas.addEventListener("contextmenu", (event) => event.preventDefault());

// -------------------------------------------------------------------- keyboard

window.addEventListener("keydown", (event) => {
  const key = event.key.toLowerCase();
  const inMenu = session.phase === "menu";

  if (inMenu) {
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
    }
    return;
  }

  if (event.key === "Shift") {
    if (!session.gameOver && !session.showClearedOnly) {
      session.showClearedOnly = true;
      renderer.setHover(null);
      view.boardChanged();
    }
    return;
  }

  if (key === "n" || key === "escape") {
    openMenu();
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
  if (!session.gameOver && session.showClearedOnly) {
    session.showClearedOnly = false;
    view.boardChanged();
  }
});

window.addEventListener("blur", () => {
  if (!session.gameOver && session.showClearedOnly) {
    session.showClearedOnly = false;
    view.boardChanged();
  }
});

// -------------------------------------------------------------------- controls

for (const button of document.querySelectorAll<HTMLButtonElement>("#rotate-controls button")) {
  button.addEventListener("click", () => {
    const direction = button.dataset.dir as "up" | "down" | "left" | "right" | undefined;
    if (direction && session.canInteract()) session.rotate(direction);
  });
}

// -------------------------------------------------------------------- boot

renderer.start();
session.openMenu();
menu.show();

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
      selectableCells: () => ReturnType<GameSession["selectableCells"]>;
    };
  }
}

window.__seekdepth = {
  session: () => session,
  renderer,
  menu,
  selectableCells: () => session.selectableCells(),
};
