// The two small programs that run beside a page's sound (AudioWorklet): the microphone on its way to Chrysty, and the
// product's voice on its way to the loudspeaker. No sound passes through the page itself, so it never stutters.
//
// A browser loads them as a file of their own; as a text, they come along with any page, however it is built.
export const SOUND = `
/** The microphone at the rate Chrysty listens at (16 kHz, 16 bits), 32 milliseconds at a time. */
class Mic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / 16000;
    this.sum = 0;
    this.count = 0;
    this.next = this.step;
    this.at = 0;
    this.piece = new Int16Array(512);
    this.filled = 0;
  }

  process([input]) {
    const sound = input[0];
    if (!sound) return true;
    for (let i = 0; i < sound.length; i += 1) {
      // Each new sample is the middle of the ones it stands for: that keeps the high notes from turning into noise.
      this.sum += sound[i];
      this.count += 1;
      this.at += 1;
      if (this.at < this.next) continue;
      this.next += this.step;
      const value = Math.max(-1, Math.min(1, this.sum / this.count));
      this.sum = 0;
      this.count = 0;
      this.piece[this.filled] = value < 0 ? value * 32768 : value * 32767;
      this.filled += 1;
      if (this.filled === this.piece.length) {
        this.port.postMessage(this.piece.buffer, [this.piece.buffer]);
        this.piece = new Int16Array(512);
        this.filled = 0;
      }
    }
    if (this.at > 1e9) {
      this.next -= this.at;
      this.at = 0;
    }
    return true;
  }
}

/** The voice: pieces one after the other. It tells how far it is, so Chrysty knows what was really heard. */
class Voice extends AudioWorkletProcessor {
  constructor() {
    super();
    /** { id, rate, sounds: Int16Array[], length, ended, told } */
    this.pieces = [];
    this.at = 0;
    this.held = false;
    this.volume = 1;
    this.sinceTold = 0;
    this.soon = 0;
    this.port.onmessage = ({ data }) => {
      if (data.t === 'sound') this.of(data.id, data.rate).add(new Int16Array(data.sound));
      else if (data.t === 'end') this.of(data.id, 24000).ended = true;
      else if (data.t === 'soon') this.soon = data.id;
      else if (data.t === 'hold') {
        this.held = true;
        this.tell();
      } else if (data.t === 'on') this.held = false;
      else if (data.t === 'cut') {
        this.tell();
        this.pieces = [];
        this.at = 0;
        this.held = false;
      }
    };
  }

  of(id, rate) {
    let piece = this.pieces.find((one) => one.id === id);
    if (!piece) {
      piece = {
        id, rate, sounds: [], length: 0, ended: false, begun: false,
        add(sound) {
          this.sounds.push(sound);
          this.length += sound.length;
        },
        value(at) {
          for (const sound of this.sounds) {
            if (at < sound.length) return sound[at];
            at -= sound.length;
          }
          return 0;
        },
      };
      // News is next: it doesn't wait behind the sentences that are still to come.
      if (id === this.soon) this.pieces.splice(this.pieces[0]?.begun ? 1 : 0, 0, piece);
      else this.pieces.push(piece);
    }
    return piece;
  }

  tell() {
    const [piece] = this.pieces;
    this.sinceTold = 0;
    // How long the piece is, is known once all of it is here: until then, only the seconds that were heard.
    if (piece?.begun) this.port.postMessage({ id: piece.id, seconds: this.at / piece.rate, part: piece.ended && piece.length ? Math.min(0.999, this.at / piece.length) : null });
  }

  process(_inputs, [output]) {
    const left = output[0];
    // It fades in and out of a pause in a few milliseconds: a sound cut at once makes a click.
    const fade = 1 / (sampleRate * 0.012);
    for (let i = 0; i < left.length; i += 1) {
      this.volume = Math.max(0, Math.min(1, this.volume + (this.held ? -fade : fade)));
      left[i] = this.volume > 0 ? this.sample() * this.volume : 0;
    }
    for (let other = 1; other < output.length; other += 1) output[other].set(left);
    this.sinceTold += left.length;
    if (this.sinceTold > sampleRate * 0.2) this.tell();
    return true;
  }

  sample() {
    const [piece] = this.pieces;
    if (!piece) return 0;
    if (!piece.begun && (piece.length || piece.ended)) {
      piece.begun = true;
      this.port.postMessage({ id: piece.id, part: 0 });
    }
    if (this.at >= piece.length - 1) {
      // Its next sound is on its way, or it is over.
      if (!piece.ended) return 0;
      this.port.postMessage({ id: piece.id, part: 1 });
      this.pieces.shift();
      this.at = 0;
      return 0;
    }
    const low = Math.floor(this.at);
    // What was heard is let go.
    while (piece.sounds.length > 1 && low >= piece.sounds[0].length + (piece.gone ?? 0) + 1) piece.gone = (piece.gone ?? 0) + piece.sounds.shift().length;
    const from = low - (piece.gone ?? 0);
    const value = piece.value(from) + (piece.value(from + 1) - piece.value(from)) * (this.at - low);
    this.at += piece.rate / sampleRate;
    return value / 32768;
  }
}

registerProcessor('mic', Mic);
registerProcessor('voice', Voice);
`;
