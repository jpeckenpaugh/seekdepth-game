import type { GameSession } from "../game/session";
import { CellType } from "../game/types";

const FLASH_COLORS: Record<number, string> = {
  [CellType.Multi2x]: "#40e699",
  [CellType.Multi4x]: "#ffd933",
  [CellType.Multi2xPower]: "#59bfff",
  [CellType.Multi4xPower]: "#ff8c33",
};

type ElementKey =
  | "p1-score"
  | "p1-wins"
  | "p2-score"
  | "p2-wins"
  | "p1-m2"
  | "p1-m4"
  | "p1-m2p"
  | "p1-m4p"
  | "p2-m2"
  | "p2-m4"
  | "p2-m2p"
  | "p2-m4p";

export class Hud {
  private root: HTMLElement;
  private p1Card: HTMLElement;
  private p2Card: HTMLElement;
  private p1Name: HTMLElement;
  private p2Name: HTMLElement;
  private p1Multi: HTMLElement;
  private p2Multi: HTMLElement;
  private bannerEl: HTMLElement;
  private endgameEl: HTMLElement;
  private endgameTitle: HTMLElement;
  private viewChip: HTMLElement;
  private crumbChip: HTMLElement;
  private fields = new Map<ElementKey, HTMLElement>();

  constructor(root: HTMLElement, callbacks: { onAgain: () => void; onMenu: () => void }) {
    this.root = root;
    this.p1Card = root.querySelector("#p1-card")!;
    this.p2Card = root.querySelector("#p2-card")!;
    this.p1Name = root.querySelector("#p1-name")!;
    this.p2Name = root.querySelector("#p2-name")!;
    this.p1Multi = root.querySelector("#p1-multi")!;
    this.p2Multi = root.querySelector("#p2-multi")!;
    this.bannerEl = root.querySelector("#banner")!;
    this.endgameEl = root.querySelector("#endgame")!;
    this.endgameTitle = root.querySelector("#endgame-title")!;
    this.viewChip = root.querySelector("#view-chip")!;
    this.crumbChip = root.querySelector("#crumb-chip")!;

    for (const key of [
      "p1-score",
      "p1-wins",
      "p2-score",
      "p2-wins",
      "p1-m2",
      "p1-m4",
      "p1-m2p",
      "p1-m4p",
      "p2-m2",
      "p2-m4",
      "p2-m2p",
      "p2-m4p",
    ] as ElementKey[]) {
      const el = root.querySelector<HTMLElement>(`#${key}`);
      if (el) this.fields.set(key, el);
    }

    root.querySelector<HTMLButtonElement>("#again-btn")!.addEventListener("click", callbacks.onAgain);
    root.querySelector<HTMLButtonElement>("#menu-btn")!.addEventListener("click", callbacks.onMenu);
  }

  show(): void {
    this.root.classList.remove("hidden");
  }

  hide(): void {
    this.root.classList.add("hidden");
  }

  update(session: GameSession): void {
    this.set("p1-score", session.scores[0]);
    this.set("p2-score", session.scores[1]);
    this.set("p1-wins", session.wins[0]);
    this.set("p2-wins", session.wins[1]);

    for (const [player, prefix] of [
      [0, "p1"],
      [1, "p2"],
    ] as const) {
      const counts = session.multiplierCounts[player];
      this.set(`${prefix}-m2` as ElementKey, counts[CellType.Multi2x]);
      this.set(`${prefix}-m4` as ElementKey, counts[CellType.Multi4x]);
      this.set(`${prefix}-m2p` as ElementKey, counts[CellType.Multi2xPower]);
      this.set(`${prefix}-m4p` as ElementKey, counts[CellType.Multi4xPower]);
    }

    this.p1Card.classList.toggle("active", session.currentPlayer === 0 && !session.gameOver);
    this.p2Card.classList.toggle("active", session.currentPlayer === 1 && !session.gameOver);

    this.p1Name.textContent = "Player 1";
    this.p2Name.textContent = session.playerCount === 1 && !session.demoMode ? "Computer" : "Player 2";

    const showMultipliers = session.multipliersEnabled;
    this.p1Multi.classList.toggle("hidden", !showMultipliers);
    this.p2Multi.classList.toggle("hidden", !showMultipliers);

    document.body.classList.toggle("demo", session.demoMode);

    this.viewChip.textContent = `${session.viewName} view`;
    if (session.crumbleRate > 0) {
      const turns = session.crumbleIn;
      this.crumbChip.textContent =
        turns <= 1 ? "Crumble next turn" : `Crumble in ${turns} turns`;
      this.crumbChip.classList.toggle("warn", turns <= 1);
    } else {
      this.crumbChip.textContent = "Crumble off";
      this.crumbChip.classList.remove("warn");
    }
  }

  banner(player: number): void {
    const label = player === 0 ? "Player 1" : "Player 2";
    this.bannerEl.textContent = label;
    this.bannerEl.style.color = player === 0 ? "var(--p1)" : "var(--p2)";
    this.bannerEl.classList.remove("show");
    void this.bannerEl.offsetWidth;
    this.bannerEl.classList.add("show");
  }

  flash(player: number, cellType: CellType): void {
    const card = player === 0 ? this.p1Card : this.p2Card;
    card.style.setProperty("--flash", FLASH_COLORS[cellType] ?? "#ffffff");
    card.classList.remove("flashing");
    void card.offsetWidth;
    card.classList.add("flashing");
  }

  showEndgame(title: string): void {
    this.endgameTitle.textContent = title;
    this.endgameEl.classList.remove("hidden");
    document.body.classList.add("gameover");
  }

  hideEndgame(): void {
    this.endgameEl.classList.add("hidden");
    document.body.classList.remove("gameover");
  }

  private set(key: ElementKey, value: number): void {
    const el = this.fields.get(key);
    if (el && el.textContent !== String(value)) el.textContent = String(value);
  }
}
