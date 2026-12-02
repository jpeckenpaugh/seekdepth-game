export interface RulesCallbacks {
  onTutorial: () => void;
}

/** "How to Play" modal, opened from the title screen, the ? button and the pause path. */
export class Rules {
  private isOpenFlag = false;

  constructor(
    private root: HTMLElement,
    callbacks: RulesCallbacks,
  ) {
    root.querySelector("#rules-close")?.addEventListener("click", () => this.close());
    root.querySelector("#rules-done")?.addEventListener("click", () => this.close());
    root.querySelector("#rules-tutorial")?.addEventListener("click", () => {
      this.close();
      callbacks.onTutorial();
    });
    root.addEventListener("pointerdown", (event) => {
      if (event.target === root) this.close();
    });
  }

  open(): void {
    this.root.classList.remove("hidden");
    this.isOpenFlag = true;
  }

  close(): void {
    this.root.classList.add("hidden");
    this.isOpenFlag = false;
  }

  isOpen(): boolean {
    return this.isOpenFlag;
  }

  toggle(): void {
    if (this.isOpenFlag) this.close();
    else this.open();
  }
}
