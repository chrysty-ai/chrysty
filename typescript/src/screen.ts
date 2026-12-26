// Its face on any screen, through your own function. The screen of its computer is window.ts: only a program on a computer
// loads that, never a page in a browser.
import { Drawn, FRAME } from './face.ts';

/** What every face has: it is told what your product does, how it feels, how loud it speaks, and how it looks. */
export type Shown = { shows(does: string, feels: string): void; look(look: unknown): void; loud(level: number): void; close(): void };
export type Log = (words: string) => void;
/** A picture of the whole screen: three bytes a dot, red, green and blue. `rows`: those that changed, from, and up to. */
export type Show = (picture: Uint8Array, rows: { from: number; to: number }) => unknown;

/** On a screen that your function fills. It is drawn once your product starts. */
export function drawing(wide: number, high: number, show: Show, log: Log): Shown {
  if (![wide, high].every((one) => Number.isInteger(one) && one > 0 && one <= 4_096) || typeof show !== 'function') throw new Error('face(240, 240, show): how many dots its screen has, across and down, and your function that shows them');
  const now = { does: 'idle', feels: 'neutral', loud: 0, at: 0 };
  const drawn = new Drawn(wide, high);
  let [clock, before, busy, told]: [NodeJS.Timeout | null, number, boolean, string] = [null, Date.now(), false, ''];
  const draw = async () => {
    if (busy) return;
    const seconds = Math.min(0.2, (Date.now() - before) / 1_000);
    before = Date.now();
    drawn.live(seconds, now.does, now.feels, now.does === 'speaking' && before - now.at < 150 ? now.loud : 0);
    const rows = drawn.draw();
    if (!rows) return;
    busy = true;
    try {
      await show(drawn.dots, { from: rows[0], to: rows[1] });
    } catch (error) {
      const said = `face: ${(error as Error)?.message ?? error}`;
      if (said !== told) log(said);
      told = said;
    } finally { busy = false; }
  };
  return {
    shows(does, feels) {
      Object.assign(now, { does, feels });
      clock ??= setInterval(() => void draw(), FRAME);
    },
    look: (look) => drawn.look(look),
    loud: (level) => { Object.assign(now, { loud: level, at: Date.now() }); },
    close: () => { if (clock) clearInterval(clock); },
  };
}
