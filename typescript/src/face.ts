// Its face on a screen: the one its maker designs in the Studio, drawn here. It blinks, looks around, and moves its mouth
// while it speaks. A face is a few strokes on a board of 120 by 90, in the middle of the screen, as big as it goes: ovals,
// boxes, lines, hearts and stars, for each feeling (docs/protocol.md). The line sends it with the rules; without any, it is
// the first one. Each stroke is a shape with corners, filled row by row with soft edges.
//
// Nothing of Node is used here: the window of its computer (window.ts) draws with it too.

export type Look = { inks: string[]; feels: Record<string, number[][]> };
type Point = [number, number];
type Box = { left: number; top: number; right: number; bottom: number; ink: number[] };

const [WIDE, HIGH] = [120, 90];
const [OVAL, BOX, LINE, , STAR] = [0, 1, 2, 3, 4];
/** Milliseconds between two pictures. */
export const FRAME = 40;
export const FIRST = JSON.parse(
  '{"feels":{"neutral":[[1,0,1,39,38,12,20,0,6],[1,1,1,81,38,12,20,0,6],[2,2,1,54,62,66,62,0,3]],"happy":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73.7,41.2,88.3,41.2,-1'
  + '2.4,4.6],[2,2,1,50,58,70,58,9,3]],"laughing":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[0,2,1,60,60,25,24,0,0],[1,2,0,60,52,30,14,0,0]]'
  + ',"loving":[[3,0,2,39,38,22.4,22.4,0,0],[3,1,2,81,38,22.4,22.4,0,0],[2,2,1,50,58,70,58,9,3]],"sad":[[1,0,1,39,38,12,20,0,6],[1,0,0,39,26.8,22.8,12.4,-18,0],[1,1,1,81,38,12'
  + ',20,0,6],[1,1,0,81,26.8,22.8,12.4,18,0],[2,2,1,51,66,69,66,-8,3]],"angry":[[1,0,1,39,38,12,20,0,6],[1,0,0,39,26.8,22.8,12.4,18,0],[1,1,1,81,38,12,20,0,6],[1,1,0,81,26.8,2'
  + '2.8,12.4,-18,0],[2,2,1,52,63,68,63,-2,3]],"surprised":[[1,0,1,39,38,14.2,23.6,0,7.1],[1,1,1,81,38,14.2,23.6,0,7.1],[0,2,1,60,65,11,13,0,0],[0,2,0,60,65,5,7,0,0]],"confuse'
  + 'd":[[1,0,1,39,38,14.2,23.6,0,7.1],[1,1,1,81,38,12,20,0,6],[1,1,0,81,29.6,18,12.4,0,0],[2,2,1,50,63,60,63,-5,3],[2,2,1,60,63,70,63,5,3]],"sleepy":[[2,0,1,31.7,41.6,46.3,41'
  + '.6,4.4,4.6],[2,1,1,73.7,41.6,88.3,41.6,4.4,4.6],[2,2,1,56,62,64,62,0,3]],"winking":[[1,0,1,39,38,12,20,0,6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[2,2,1,50,58,70,58,9,3]]'
  + '},"inks":["101116","a4f7e6","ff8f9f"]}',
) as Look;

const isLook = (look: unknown): look is Look => {
  const { inks, feels } = (look ?? {}) as Partial<Look>;
  return Array.isArray(inks) && inks.length > 1 && inks.every((one) => /^[\da-f]{6}$/i.test(String(one))) && Array.isArray(feels?.neutral) && feels.neutral.length > 0;
};
const rgb = (ink: string) => [0, 2, 4].map((i) => Number.parseInt(String(ink).slice(i, i + 2), 16) || 0);

/** The corners of an oval, a box, a heart or a star around the middle, once around. */
function shapeOf(what: number, w: number, h: number, corner: number): Point[] {
  const all = (count: number, one: (i: number) => Point) => Array.from({ length: count }, (_, i) => one(i));
  if (what === BOX) {
    const round = Math.max(0, Math.min(corner, w, h));
    return all(28, (n) => {
      const [i, angle] = [Math.floor(n / 7), ((Math.floor(n / 7) + (n % 7) / 6) * Math.PI) / 2];
      return [(i === 0 || i === 3 ? w - round : round - w) + Math.cos(angle) * round, (i < 2 ? h - round : round - h) + Math.sin(angle) * round];
    });
  }
  if (what === STAR) return all(10, (i) => [Math.sin((i * Math.PI) / 5) * w * (i % 2 ? 0.45 : 1), -Math.cos((i * Math.PI) / 5) * w * (i % 2 ? 0.45 : 1)]);
  return all(40, (i) => {
    const a = (i * Math.PI) / 20;
    return what === OVAL ? [Math.cos(a) * w, Math.sin(a) * h] : [Math.sin(a) ** 3 * w, (-(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)) / 16 - 0.12) * w];
  });
}

/** A stroke as a shape with corners, on the board. */
function cornersOf(what: number, at: number[]): Point[] {
  if (what === LINE) {
    const [x, y, x2, y2, bend, wide] = at;
    const [mx, my, half] = [(x + x2) / 2, (y + y2) / 2 + bend, wide / 2];
    const [there, back, ends]: [Point[], Point[], Point[][]] = [[], [], []];
    let along: Point = [1, 0];
    for (let i = 0; i <= 12; i += 1) {
      const t = i / 12;
      const u = 1 - t;
      const [dx, dy] = [u * (mx - x) + t * (x2 - mx), u * (my - y) + t * (y2 - my)];
      const long = Math.hypot(dx, dy);
      if (long > 0.01) along = [dx / long, dy / long];
      const [px, py] = [u * u * x + 2 * u * t * mx + t * t * x2, u * u * y + 2 * u * t * my + t * t * y2];
      there.push([px - along[1] * half, py + along[0] * half]);
      back.unshift([px + along[1] * half, py - along[0] * half]);
      if (i && i < 12) continue;
      // Its two ends are round.
      const way = i ? half : -half;
      ends.push([1, 2, 3, 4, 5, 6, 7].map((k) => {
        const [c, s] = [Math.cos((k * Math.PI) / 8), Math.sin((k * Math.PI) / 8)];
        return [px + way * (along[0] * s - along[1] * c), py + way * (along[0] * c + along[1] * s)];
      }));
    }
    return [...there, ...ends[1], ...back, ...ends[0]];
  }
  const [x, y, w, h, wide] = [at[0], at[1], at[2] / 2, at[3] / 2, at[6] ?? 0];
  const shape = shapeOf(what, w, h, at[5]);
  if (wide > 0) {
    // Only its outline: once around, over to the inside, and back around that the other way.
    const [first, ...rest] = shapeOf(what, Math.max(0, w - wide), Math.max(0, h - wide), at[5] - wide);
    shape.push(shape[0], first, ...rest.reverse(), first);
  }
  const [c, s] = [Math.cos((at[4] * Math.PI) / 180), Math.sin((at[4] * Math.PI) / 180)];
  return shape.map(([px, py]) => [x + px * c - py * s, y + px * s + py * c]);
}

function boxOf(what: number, at: number[]): Omit<Box, 'ink'> {
  if (what !== LINE) return { left: at[0] - at[2] / 2, top: at[1] - at[3] / 2, right: at[0] + at[2] / 2, bottom: at[1] + at[3] / 2 };
  const [x, y, x2, y2, bend, wide] = at;
  return { left: Math.min(x, x2) - wide / 2, top: Math.min(y, y2) + Math.min(0, bend / 2) - wide / 2, right: Math.max(x, x2) + wide / 2, bottom: Math.max(y, y2) + Math.max(0, bend / 2) + wide / 2 };
}

/** Its face, as it is at one moment, on a screen of so many dots. `dots`: the whole picture, three bytes a dot. */
export class Drawn {
  readonly wide: number;
  readonly high: number;
  readonly dots: Uint8Array;
  back: number[] = [];
  readonly #cover: Float32Array;
  readonly #scale: number;
  readonly #at: Point;
  #look = FIRST;
  #strokes: { part: number; ink: number[]; corners: Point[] }[] = [];
  #boxes: (Box | undefined)[] = [];
  #feels = 'neutral';
  #moves = { shut: 0, say: 0, eyes: [0, 0], blink: 2, change: 0, next: 3, glance: [0, 0] };
  #last = '';
  #rows: Point = [0, 0];
  #all = true;

  constructor(wide: number, high: number) {
    [this.wide, this.high] = [wide, high];
    this.dots = new Uint8Array(wide * high * 3);
    this.#cover = new Float32Array(wide + 1);
    this.#scale = Math.min(wide / WIDE, high / HIGH);
    this.#at = [(wide - WIDE * this.#scale) / 2, (high - HIGH * this.#scale) / 2];
    this.#learn();
  }

  look(look: unknown): void {
    this.#look = isLook(look) ? look : FIRST;
    this.#all = true;
    this.#learn();
  }

  #learn(): void {
    const { inks, feels } = this.#look;
    this.back = rgb(inks[0]);
    [this.#strokes, this.#boxes] = [[], []];
    for (const [what, part, ink, ...at] of feels[this.#feels] ?? feels.neutral) {
      if (!(what >= OVAL && what <= STAR) || at.length < 6 || !at.every(Number.isFinite)) continue;
      const stroke = { part, ink: rgb(inks[ink] ?? inks[1]), corners: cornersOf(what, at) };
      this.#strokes.push(stroke);
      if (part > 2 || ink < 1) continue; // what is cut away doesn't count
      const [box, was] = [boxOf(what, at), this.#boxes[part]];
      this.#boxes[part] = was ? { left: Math.min(was.left, box.left), top: Math.min(was.top, box.top), right: Math.max(was.right, box.right), bottom: Math.max(was.bottom, box.bottom), ink: was.ink } : { ...box, ink: stroke.ink };
    }
  }

  /**
   * How it moves by itself, so many seconds later: it blinks, looks around, looks up while it thinks, moves its mouth with
   * its voice, and closes its eyes for a moment to feel something else.
   */
  live(seconds: number, does: string, feels: string, loud: number): void {
    const now = this.#moves;
    if (feels !== this.#feels && now.change <= 0) now.change = 0.24;
    const was = now.change;
    now.change = Math.max(0, was - seconds);
    if (was > 0.12 && now.change <= 0.12) {
      this.#feels = feels;
      this.#learn();
    }
    if ((now.blink -= seconds) < -0.16) now.blink = 1.8 + Math.random() * 4;
    if ((now.next -= seconds) < 0) {
      now.next = 1.6 + Math.random() * 4;
      now.glance = Math.random() < 0.45 ? [0, 0] : [(Math.random() - 0.5) * 9, (Math.random() - 0.5) * 4];
    }
    const to = does === 'thinking' ? [5, -5] : does === 'idle' ? now.glance : [0, 0];
    now.eyes = now.eyes.map((at, i) => at + (to[i] - at) * (1 - Math.exp(-seconds / 0.09)));
    now.say += (Math.min(1, loud * 8) - now.say) * (1 - Math.exp(-seconds / 0.045));
    now.shut = Math.max(now.change ? Math.sin((now.change / 0.24) * Math.PI) : 0, now.blink < 0 ? Math.sin((-now.blink / 0.16) * Math.PI) : 0);
  }

  /** The rows that changed (the first one, and the one after the last), or null: nothing did. */
  draw(): Point | null {
    const { shut, say, eyes } = this.#moves;
    const mouth = this.#boxes[2];
    const says = say > 0.04 && mouth !== undefined;
    const now = [shut.toFixed(2), says ? say.toFixed(2) : 0, eyes[0].toFixed(1), eyes[1].toFixed(1), this.#feels].join(' ');
    if (now === this.#last && !this.#all) return null;
    this.#last = now;
    const shapes = this.#strokes.filter(({ part }) => !(part === 2 && says)).map(({ part, ink, corners }) => {
      const box = part < 2 ? this.#boxes[part] : undefined;
      if (!box) return { ink, corners };
      const [mx, my, w, h] = [(box.left + box.right) / 2, (box.top + box.bottom) / 2, 1 + shut * 0.08, 1 - shut * 0.92];
      return { ink, corners: corners.map(([x, y]): Point => [mx + eyes[0] + (x - mx) * w, my + eyes[1] + (y - my) * h]) };
    });
    if (says) {
      // While it speaks, its mouth is one that opens, where the other one was.
      const wide = Math.max(13, Math.min(34, (mouth.right - mouth.left) * 0.72));
      shapes.push({ ink: mouth.ink, corners: cornersOf(OVAL, [(mouth.left + mouth.right) / 2, (mouth.top + mouth.bottom) / 2, wide * (1 + say * 0.2), 3 + say * Math.max(15, wide * 0.9), 0, 0]) });
    }
    let [top, bottom] = [this.high, 0];
    for (const shape of shapes) {
      shape.corners = shape.corners.map(([x, y]) => [this.#at[0] + x * this.#scale, this.#at[1] + y * this.#scale]);
      for (const [, y] of shape.corners) [top, bottom] = [Math.min(top, y), Math.max(bottom, y)];
    }
    [top, bottom] = [Math.max(0, Math.floor(top) - 1), Math.min(this.high, Math.ceil(bottom) + 1)];
    const rows: Point = this.#all ? [0, this.high] : [Math.min(top, this.#rows[0]), Math.max(bottom, this.#rows[1])];
    this.#rows = [top, bottom];
    this.#all = false;
    for (let i = rows[0] * this.wide * 3; i < rows[1] * this.wide * 3; i += 3) [this.dots[i], this.dots[i + 1], this.dots[i + 2]] = this.back;
    for (const { ink, corners } of shapes) this.#fill(corners, ink);
    return rows;
  }

  /** The dots inside of these corners, with soft edges: each row is cut by four thin lines. */
  #fill(corners: Point[], [r, g, b]: number[]): void {
    const { wide, dots } = this;
    const cover = this.#cover;
    const all = corners.map(([, y]) => y);
    const last = Math.min(this.high, Math.ceil(Math.max(...all)));
    for (let y = Math.max(0, Math.floor(Math.min(...all))); y < last; y += 1) {
      let [from, to] = [wide, 0];
      for (let k = 0; k < 4; k += 1) {
        const at = y + (k * 2 + 1) / 8;
        const cuts: Point[] = [];
        for (let i = 0; i < corners.length; i += 1) {
          const [one, next] = [corners[i], corners[(i + 1) % corners.length]];
          if ((one[1] <= at) !== (next[1] <= at)) cuts.push([one[0] + ((at - one[1]) * (next[0] - one[0])) / (next[1] - one[1]), one[1] <= at ? 1 : -1]);
        }
        cuts.sort((one, other) => one[0] - other[0]);
        let turns = 0;
        for (let i = 0; i + 1 < cuts.length; i += 1) {
          if (!(turns += cuts[i][1])) continue;
          const [start, end] = [Math.max(0, cuts[i][0]), Math.min(wide, cuts[i + 1][0])];
          if (end <= start) continue;
          const [first, stop] = [Math.floor(start), Math.floor(end)];
          if (first === stop) cover[first] += end - start;
          else {
            cover[first] += first + 1 - start;
            for (let x = first + 1; x < stop; x += 1) cover[x] += 1;
            cover[stop] += end - stop;
          }
          [from, to] = [Math.min(from, first), Math.max(to, Math.min(wide, stop + 1))];
        }
      }
      for (let x = from; x < to; x += 1) {
        const [part, i] = [Math.min(1, cover[x] / 4), (y * wide + x) * 3];
        dots[i] += (r - dots[i]) * part;
        dots[i + 1] += (g - dots[i + 1]) * part;
        dots[i + 2] += (b - dots[i + 2]) * part;
      }
      cover.fill(0, from, to + 1);
    }
  }
}
