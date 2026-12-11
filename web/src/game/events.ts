export interface GameEventDetail {
  v: 1;
  type: string;
  at: number;
  data: Record<string, unknown>;
}

/**
 * Emit a semantic game event for observers such as the INDEX avatar.
 *
 * The game must remain fully playable when nothing is listening: this helper is
 * a no-op outside a browser and never throws if dispatch fails.
 */
export function emitGameEvent(type: string, data: Record<string, unknown> = {}): void {
  try {
    if (typeof window === "undefined" || typeof CustomEvent !== "function") return;
    window.dispatchEvent(
      new CustomEvent<GameEventDetail>("seekdepth:event", {
        detail: {
          v: 1,
          type,
          at: Date.now(),
          data,
        },
      }),
    );
  } catch {
    // Observers are optional. Never let telemetry break the game.
  }
}
