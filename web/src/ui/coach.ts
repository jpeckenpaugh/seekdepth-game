export interface CoachCallbacks {
  onNext: () => void;
  onSkip: () => void;
}

/** The tutorial's floating instruction card. */
export class Coach {
  private stepEl: HTMLElement;
  private titleEl: HTMLElement;
  private bodyEl: HTMLElement;
  private nextBtn: HTMLButtonElement;

  constructor(private root: HTMLElement, callbacks: CoachCallbacks) {
    this.stepEl = root.querySelector("#coach-step")!;
    this.titleEl = root.querySelector("#coach-title")!;
    this.bodyEl = root.querySelector("#coach-body")!;
    this.nextBtn = root.querySelector<HTMLButtonElement>("#coach-next")!;

    this.nextBtn.addEventListener("click", callbacks.onNext);
    root.querySelector<HTMLButtonElement>("#coach-skip")!.addEventListener("click", callbacks.onSkip);
  }

  show(index: number, total: number, title: string, body: string, nextLabel = "Next"): void {
    this.stepEl.textContent = `${index} / ${total}`;
    this.titleEl.textContent = title;
    this.bodyEl.textContent = body;
    this.nextBtn.textContent = nextLabel;
    this.root.classList.remove("hidden");
  }

  hide(): void {
    this.root.classList.add("hidden");
  }

  isVisible(): boolean {
    return !this.root.classList.contains("hidden");
  }
}
