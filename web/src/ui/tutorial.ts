import type { GameSession, SessionStats } from "../game/session";
import type { Coach } from "./coach";

interface Step {
  title: string;
  body: string;
  nextLabel?: string;
  /** Auto-advance once this becomes true (unless it was already true on entry). */
  done?: (session: GameSession) => boolean;
}

export interface TutorialOptions {
  session: () => GameSession;
  coach: Coach;
  onFinish: () => void;
  onExit: () => void;
}

const EMPTY_STATS: SessionStats = {
  removals: 0,
  multipliers: 0,
  crumbles: 0,
  rotations: 0,
  turns: 0,
};

/**
 * A short guided round on a 3-cube. Every step can be advanced by its action or
 * by the Next button, so a player can never get stuck in the tutorial.
 */
export class Tutorial {
  active = false;

  private options: TutorialOptions;
  private index = 0;
  private baseline: SessionStats = { ...EMPTY_STATS };
  private handle: ReturnType<typeof setInterval> | null = null;
  private autoArmed = false;
  private pendingSince = 0;
  private total: number;

  private steps: Step[] = [
    {
      title: "You and a rival share one cube",
      body:
        "Each block you clear is a point. Clear more than your rival before the cube is gone. This is a 3x3 practice cube — let's make a move.",
      nextLabel: "Let's go",
    },
    {
      title: "Rotate the cube",
      body:
        "Turn it with the arrow keys, or the pad at the bottom of the screen. Every face you turn to exposes a fresh set of runs.",
      done: (session) => session.stats.rotations > this.baseline.rotations,
    },
    {
      title: "Select a block",
      body: "Click a block on the face in front of you. It lights up in your colour and the run behind it is outlined.",
      done: (session) =>
        session.selected !== null || session.stats.turns > this.baseline.turns,
    },
    {
      title: "Click again to clear",
      body:
        "That clears the block and every block directly behind it, in one run. The outline shows exactly how deep it goes before you commit.",
      done: (session) => session.stats.turns > this.baseline.turns,
    },
    {
      title: "Points and turns",
      body:
        "Three blocks cleared, three points. Turns always alternate, so the turn marker has moved to the other player — that is your rival in a real match.",
      nextLabel: "Next",
    },
    {
      title: "Multipliers",
      body:
        "Some blocks are multipliers: clearing one flashes your card and clears a cross-shaped run through the cube. They look like any other block until they fire. Try the middle of the front face.",
      done: (session) => session.stats.multipliers > 0,
    },
    {
      title: "The crumble",
      body:
        "Every few turns the outer corners crumble away. Those blocks score for nobody, so the cube is a clock — the chip at the bottom counts down to the next collapse.",
      done: (session) => session.stats.crumbles > 0,
    },
    {
      title: "That's the whole loop",
      body:
        "Rotate for better runs, hunt multipliers, and beat the crumble to the points. The cube is glass, so you can always see inside — hold Shift for an even clearer view. Ready for a real cube?",
      nextLabel: "Play now",
    },
  ];

  constructor(options: TutorialOptions) {
    this.options = options;
    this.total = this.steps.length;
  }

  start(): void {
    this.active = true;
    this.index = 0;
    this.options.session().startTutorial();
    this.enter();

    if (this.handle) clearInterval(this.handle);
    this.handle = setInterval(() => this.poll(), 180);
  }

  stop(): void {
    this.active = false;
    if (this.handle) {
      clearInterval(this.handle);
      this.handle = null;
    }
    this.options.coach.hide();
  }

  next(): void {
    if (!this.active) return;
    if (this.index >= this.total - 1) {
      this.stop();
      this.options.onFinish();
      return;
    }
    this.index += 1;
    this.enter();
  }

  exit(): void {
    if (!this.active) return;
    this.stop();
    this.options.onExit();
  }

  private enter(): void {
    const session = this.options.session();
    const step = this.steps[this.index];
    this.baseline = { ...session.stats };
    // If the player already did this before we asked, do not skip past the text.
    this.autoArmed = !(step.done?.(session) ?? false);
    this.pendingSince = 0;
    this.options.coach.show(
      this.index + 1,
      this.total,
      step.title,
      step.body,
      step.nextLabel ?? "Next",
    );
  }

  private poll(): void {
    if (!this.active) return;
    const session = this.options.session();

    if (session.gameOver && this.index < this.total - 1) {
      this.index = this.total - 1;
      this.enter();
      this.autoArmed = false;
      return;
    }

    const step = this.steps[this.index];
    if (this.autoArmed && step.done?.(session)) {
      if (this.pendingSince === 0) this.pendingSince = performance.now();
      else if (performance.now() - this.pendingSince > 700) this.next();
    }
  }
}
