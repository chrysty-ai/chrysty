// A QR code as a picture (SVG), for a TV: people point their phone at it, and join.
//
//   import { qr } from 'chrysty/qr';
//   place.innerHTML = qr(`https://tv.example/play?code=${play.code}`);
//
// It holds 106 letters, enough for a link. Up to a seventh of it may be hidden or dirty, and it is still read.

/** For each size: how many bytes there are, how many of a block repair it, and how many blocks (level M). */
const SIZES = [[26, 10, 1], [44, 16, 1], [70, 26, 1], [100, 18, 2], [134, 24, 2], [172, 16, 4]] as const;

/** Numbers of one byte that are multiplied so that a missing one can be worked out from the others (GF(256), 0x11d). */
const times = (a: number, b: number): number => {
  let all = 0;
  for (let bit = 7; bit >= 0; bit -= 1) all = (all << 1) ^ ((all >> 7) * 0x11d) ^ (((b >> bit) & 1) * a);
  return all;
};
/** What repairs a block. */
function repair(block: readonly number[], many: number): number[] {
  const by: number[] = Array(many - 1).fill(0).concat(1);
  for (let i = 0, root = 1; i < many; i += 1, root = times(root, 2)) {
    for (let j = 0; j < many; j += 1) by[j] = times(by[j], root) ^ (by[j + 1] ?? 0);
  }
  const rest: number[] = Array(many).fill(0);
  for (const one of block) {
    const first = one ^ rest.shift()!;
    rest.push(0);
    for (let j = 0; j < many; j += 1) rest[j] ^= times(by[j], first);
  }
  return rest;
}

const MASKS: ((x: number, y: number) => boolean)[] = [
  (x, y) => (x + y) % 2 === 0, (_, y) => y % 2 === 0, (x) => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
  (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => ((x * y) % 2) + ((x * y) % 3) === 0,
  (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2 === 0, (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2 === 0,
];

/** How hard it is to read: long lines, blocks of one colour, and what looks like one of its three corners. */
function hard(dots: readonly (readonly number[])[]): number {
  const size = dots.length;
  const lines = dots.map((row) => row.join('')).concat(dots.map((_, x) => dots.map((row) => row[x]).join('')));
  let all = 0;
  for (const line of lines) {
    for (const run of line.match(/0{5,}|1{5,}/g) || []) all += run.length - 2;
    all += 40 * (line.match(/(?=10111010000|00001011101)/g) || []).length;
  }
  for (let y = 1; y < size; y += 1) for (let x = 1; x < size; x += 1) if (dots[y][x] === dots[y - 1][x] && dots[y][x] === dots[y][x - 1] && dots[y][x] === dots[y - 1][x - 1]) all += 3;
  const dark = lines.slice(0, size).join('').replace(/0/g, '').length / (size * size);
  return all + 10 * Math.floor(Math.abs(dark - 0.5) * 20);
}

/** The dots, line by line: 1 is dark. */
export function dots(text: string): number[][] {
  const bytes = Array.from(new TextEncoder().encode(text));
  const version = SIZES.findIndex(([all, fix, blocks]) => bytes.length + 2 <= all - fix * blocks);
  if (version < 0) throw new Error('This is too long for a QR code: 106 letters at most.');
  const [all, fix, blocks] = SIZES[version];
  const room = all - fix * blocks;

  // What it says: a sign for "bytes", how many they are, the bytes, and then filling.
  const bits = `0100${bytes.length.toString(2).padStart(8, '0')}${bytes.map((one) => one.toString(2).padStart(8, '0')).join('')}0000`;
  const said = (bits.match(/.{8}/g) as string[]).map((one) => parseInt(one, 2));
  for (let i = 0; said.length < room; i += 1) said.push(i % 2 ? 0x11 : 0xec);
  const pieces = Array.from({ length: blocks }, (_, i) => said.slice((i * room) / blocks, ((i + 1) * room) / blocks));
  const mixed = [pieces, pieces.map((one) => repair(one, fix))].map((some) => some[0].map((_, i) => some.map((one) => one[i])));
  const stream = mixed.map((some) => some.map((one) => one.map((byte) => byte.toString(2).padStart(8, '0')).join('')).join('')).join('');

  // What never changes: three corners, the dotted lines between them, and a small square.
  const size = 21 + 4 * version;
  const fixed: (number | undefined)[][] = Array.from({ length: size }, () => Array(size).fill(undefined));
  const square = (cx: number, cy: number, reach: number, light: (far: number) => boolean) => {
    for (let y = Math.max(0, cy - reach); y <= Math.min(size - 1, cy + reach); y += 1) {
      for (let x = Math.max(0, cx - reach); x <= Math.min(size - 1, cx + reach); x += 1) fixed[y][x] = light(Math.max(Math.abs(x - cx), Math.abs(y - cy))) ? 0 : 1;
    }
  };
  for (let i = 0; i < size; i += 1) fixed[6][i] = fixed[i][6] = i % 2 ? 0 : 1;
  for (const [x, y] of [[3, 3], [size - 4, 3], [3, size - 4]]) square(x, y, 4, (far) => far === 2 || far === 4);
  if (version) square(size - 7, size - 7, 2, (far) => far === 1);

  /** Which mask it has, written twice around the corners. */
  const label = (into: (number | undefined)[][], mask: number) => {
    let rest = mask;
    for (let i = 0; i < 10; i += 1) rest = (rest << 1) ^ ((rest >> 9) * 0x537);
    const word = ((mask << 10) | rest) ^ 0x5412;
    const bit = (i: number) => (word >> i) & 1;
    for (let i = 0; i < 15; i += 1) {
      const [x, y] = i < 6 ? [8, i] : i === 6 ? [8, 7] : i === 7 ? [8, 8] : i === 8 ? [7, 8] : [14 - i, 8];
      into[y][x] = bit(i);
      if (i < 8) into[8][size - 1 - i] = bit(i);
      else into[size - 15 + i][8] = bit(i);
    }
    into[size - 8][8] = 1;
  };
  label(fixed, 0);

  // The rest is filled in two lines at a time, up and down, from the right.
  const places: [x: number, y: number][] = [];
  for (let right = size - 1, up = true; right > 0; right -= 2, up = !up) {
    if (right === 6) right = 5;
    for (let i = 0; i < size; i += 1) for (const x of [right, right - 1]) if (fixed[up ? size - 1 - i : i][x] === undefined) places.push([x, up ? size - 1 - i : i]);
  }
  const masked = MASKS.map((mask, which) => {
    const whole = fixed.map((row) => row.slice());
    places.forEach(([x, y], i) => { whole[y][x] = Number(stream[i] || 0) ^ (mask(x, y) ? 1 : 0); });
    label(whole, which);
    return whole as number[][];
  });
  const marks = masked.map(hard);
  return masked[marks.indexOf(Math.min(...marks))];
}

/** The picture: black on white, with the white edge that phones need. It is as big as the place you give it. */
export function qr(text: string): string {
  const all = dots(text);
  const size = all.length + 8;
  const dark = all.map((row, y) => row.map((one, x) => (one ? `M${x + 4} ${y + 4}h1v1h-1z` : '')).join('')).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" shape-rendering="crispEdges" role="img" aria-label="QR code"><path fill="#fff" d="M0 0h${size}v${size}H0z"/><path d="${dark}"/></svg>`;
}
