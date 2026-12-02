import type { Density } from "../game/types";

export interface MenuState {
  size: number;
  mode: number;
  multipliers: boolean;
  density: Density;
  crumble: number;
}

export interface MenuCallbacks {
  onStart(state: MenuState): void;
  onDemo(state: MenuState): void;
}

const SIZES = [5, 6, 7, 8, 9, 10];
const MODES: Array<{ id: number; label: string }> = [
  { id: 1, label: "1 Player" },
  { id: 2, label: "2 Player" },
];
const CRUMBLE: Array<{ id: number; label: string }> = [
  { id: 1, label: "Every 1 Turn" },
  { id: 2, label: "Every 2 Turns" },
  { id: 3, label: "Every 3 Turns" },
];
const DENSITY: Array<{ id: Density; label: string }> = [
  { id: "few", label: "Few" },
  { id: "normal", label: "Normal" },
  { id: "lots", label: "Lots" },
];

function makeButton(label: string, className = "btn"): HTMLButtonElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = label;
  return button;
}

export class Menu {
  state: MenuState = {
    size: 10,
    mode: 1,
    multipliers: true,
    density: "normal",
    crumble: 2,
  };

  private root: HTMLElement;
  private callbacks: MenuCallbacks;
  private sizeButtons = new Map<number, HTMLButtonElement>();
  private modeButtons = new Map<number, HTMLButtonElement>();
  private crumbleButtons = new Map<number, HTMLButtonElement>();
  private densityButtons = new Map<Density, HTMLButtonElement>();
  private multiplierToggle: HTMLButtonElement;

  constructor(root: HTMLElement, callbacks: MenuCallbacks) {
    this.root = root;
    this.callbacks = callbacks;

    const sizeRow = root.querySelector<HTMLElement>("#size-row")!;
    for (const size of SIZES) {
      const button = makeButton(`${size} x ${size} x ${size}`);
      button.addEventListener("click", () => this.setSize(size));
      this.sizeButtons.set(size, button);
      sizeRow.append(button);
    }

    const modeRow = root.querySelector<HTMLElement>("#mode-row")!;
    for (const mode of MODES) {
      const button = makeButton(mode.label);
      button.addEventListener("click", () => this.setMode(mode.id));
      this.modeButtons.set(mode.id, button);
      modeRow.append(button);
    }

    const crumbleRow = root.querySelector<HTMLElement>("#crumble-row")!;
    for (const rate of CRUMBLE) {
      const button = makeButton(rate.label);
      button.addEventListener("click", () => this.setCrumble(rate.id));
      this.crumbleButtons.set(rate.id, button);
      crumbleRow.append(button);
    }

    const densityRow = root.querySelector<HTMLElement>("#density-row")!;
    for (const density of DENSITY) {
      const button = makeButton(density.label);
      button.addEventListener("click", () => this.setDensity(density.id));
      this.densityButtons.set(density.id, button);
      densityRow.append(button);
    }

    this.multiplierToggle = root.querySelector<HTMLButtonElement>("#multiplier-toggle")!;
    this.multiplierToggle.addEventListener("click", () => this.toggleMultipliers());

    root.querySelector<HTMLButtonElement>("#start-btn")!.addEventListener("click", () => this.start());
    root.querySelector<HTMLButtonElement>("#demo-btn")!.addEventListener("click", () => this.demo());

    this.sync();
  }

  show(state?: Partial<MenuState>): void {
    if (state) this.state = { ...this.state, ...state };
    this.sync();
    this.root.classList.remove("hidden");
  }

  hide(): void {
    this.root.classList.add("hidden");
  }

  setSize(size: number): void {
    if (!SIZES.includes(size)) return;
    this.state.size = size;
    this.sync();
  }

  setMode(mode: number): void {
    this.state.mode = mode;
    this.sync();
  }

  setCrumble(rate: number): void {
    this.state.crumble = rate;
    this.sync();
  }

  setDensity(density: Density): void {
    this.state.density = density;
    this.sync();
  }

  toggleMultipliers(): void {
    this.state.multipliers = !this.state.multipliers;
    this.sync();
  }

  start(): void {
    this.callbacks.onStart({ ...this.state });
  }

  demo(): void {
    this.callbacks.onDemo({ ...this.state });
  }

  private sync(): void {
    for (const [size, button] of this.sizeButtons) {
      button.classList.toggle("active", size === this.state.size);
    }
    for (const [mode, button] of this.modeButtons) {
      button.classList.toggle("active", mode === this.state.mode);
    }
    for (const [rate, button] of this.crumbleButtons) {
      button.classList.toggle("active", rate === this.state.crumble);
    }
    for (const [density, button] of this.densityButtons) {
      button.classList.toggle("active", density === this.state.density && this.state.multipliers);
      button.disabled = !this.state.multipliers;
    }
    this.multiplierToggle.textContent = this.state.multipliers ? "Enabled" : "Disabled";
    this.multiplierToggle.classList.toggle("active", this.state.multipliers);
  }
}
