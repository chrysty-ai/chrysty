// Talking with a product out loud, in a browser: the microphone goes to Chrysty, and the pieces of the product's voice
// come back, on one line. The sound itself is handled beside the page (sound.ts).
import { SOUND } from './sound.ts';

export type LiveTalk = { id: string; end(): void; mute(on: boolean): void; loud(): { product: number; you: number } };
/** `sound`: the address of its sound, ws:// or wss://. */
export type Opened = { ok: true; talk: string; sound: string } | { ok: false; why: string };

/** The longest wait for the product's voice, once the line is open. */
const THERE_MS = 15_000;
/** How fast a voice speaks, about: to know how far it is in a sentence whose end is still on its way. */
const LETTERS_A_SECOND = 14;
/** A sentence with fewer letters is shown together with the next one. */
const SHORT = 40;

const no = (why: string) => Object.assign(new Error(why), { why });

/** Of what it says, the sentence that is being heard: as the words under a film. */
export function sentenceAt(text: string, part: number): string {
  let from = 0;
  let to = 0;
  for (const { segment } of new Intl.Segmenter(undefined, { granularity: 'sentence' }).segment(text)) {
    to += segment.length;
    if (to - from < SHORT) continue;
    if (to >= part * text.length) break;
    from = to;
  }
  return text.slice(from, to).trim();
}

async function microphone(): Promise<MediaStream> {
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
  } catch (error) {
    throw no((error as DOMException)?.name === 'NotFoundError' ? 'no_mic' : 'mic');
  }
}

type News = { t: 'ready' } | { t: 'words'; id: number; text: string } | { t: 'end' | 'soon'; id: number } | { t: 'hold' | 'on' | 'cut' } | { t: 'you'; text: string } | { t: 'over'; why: string };

/** Where the sound's two programs are: beside the page, unless it has them as a file (a page that forbids `blob:`). */
const programs = () => URL.createObjectURL(new Blob([SOUND], { type: 'text/javascript' }));

/** `gaveUp`: they changed their mind while it was starting, or it was refused. */
export async function startTalk(given: {
  gaveUp: AbortSignal;
  open: () => Promise<Opened>;
  end: (talk: string) => void;
  onWords: (from: 'you' | 'product', text: string) => void;
  onEnd: () => void;
  program?: string;
}): Promise<LiveTalk> {
  // The loudspeaker is opened in the click itself, or a browser keeps it closed; the microphone before the line: without
  // it, no talk is opened.
  const sound = new AudioContext({ latencyHint: 'interactive' });
  let mic: MediaStream | null = null;
  let line: WebSocket | null = null;
  let over = false;
  const close = () => {
    if (over) return;
    over = true;
    for (const track of mic?.getTracks() ?? []) track.stop();
    line?.close();
    void sound.close().catch(() => {});
  };
  given.gaveUp.addEventListener('abort', close, { once: true });
  const stillWanted = () => { if (given.gaveUp.aborted) throw no(''); };
  let talk = '';
  try {
    mic = await microphone();
    stillWanted();
    await Promise.all([sound.resume(), sound.audioWorklet.addModule(given.program ?? programs())]);
    stillWanted();
    const opened = await given.open().catch(() => ({ ok: false as const, why: 'failed' }));
    if (!opened.ok) throw no(opened.why);
    talk = opened.talk;
    stillWanted();

    const ears = new AudioWorkletNode(sound, 'mic', { numberOfInputs: 1, numberOfOutputs: 0 });
    const voice = new AudioWorkletNode(sound, 'voice', { numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [1] });
    const mine = meter(sound);
    const theirs = meter(sound);
    const source = sound.createMediaStreamSource(mic);
    source.connect(ears);
    source.connect(mine.node);
    voice.connect(theirs.node);
    voice.connect(sound.destination);

    const to = new WebSocket(opened.sound);
    to.binaryType = 'arraybuffer';
    line = to;
    const tell = (what: ArrayBuffer | object) => { if (to.readyState === WebSocket.OPEN) to.send(what instanceof ArrayBuffer ? what : JSON.stringify(what)); };

    // The words of each piece are shown when it is heard, not when it is made.
    const words = new Map<number, string>();
    type Told = { id: number; part: number | null; seconds?: number };
    let now: Told = { id: 0, part: 0 };
    /** How far they are in it: by the seconds they have heard, until its end is known. Its words may still grow. */
    const part = () => now.part ?? Math.min(0.95, (now.seconds ?? 0) / Math.max(1, (words.get(now.id) ?? '').length / LETTERS_A_SECOND));
    let shown = '';
    /** The pieces up to this one were stopped. */
    let stopped = 0;
    const show = () => {
      const text = now.id > stopped ? sentenceAt(words.get(now.id) ?? '', part()) : '';
      if (!text || text === shown) return;
      shown = text;
      given.onWords('product', text);
    };
    voice.port.onmessage = ({ data }: MessageEvent<Told>) => {
      now = data;
      tell({ t: 'at', id: now.id, part: part() });
      show();
    };
    ears.port.onmessage = ({ data }: MessageEvent<ArrayBuffer>) => tell(data);

    await new Promise<void>((resolve, reject) => {
      const late = setTimeout(() => reject(no('failed')), THERE_MS);
      to.onmessage = ({ data }: MessageEvent<ArrayBuffer | string>) => {
        if (data instanceof ArrayBuffer) {
          const [id, rate] = new Uint32Array(data, 0, 2);
          const piece = data.slice(8);
          voice.port.postMessage({ t: 'sound', id, rate, sound: piece }, [piece]);
          return;
        }
        const news = JSON.parse(data) as News;
        if (news.t === 'ready') {
          clearTimeout(late);
          resolve();
        } else if (news.t === 'words') {
          words.set(news.id, news.text);
          if (news.id === now.id) show();
        } else if (news.t === 'you') {
          shown = '';
          given.onWords('you', news.text);
        } else if (news.t !== 'over') {
          if (news.t === 'cut') stopped = Math.max(0, ...words.keys());
          voice.port.postMessage(news);
        }
      };
      to.onclose = () => {
        clearTimeout(late);
        reject(no('failed'));
        if (over) return;
        close();
        given.onEnd();
      };
    });
    const muted = () => !mic!.getAudioTracks()[0]?.enabled;
    return {
      id: talk,
      end() {
        if (over) return;
        tell({ t: 'bye' });
        close();
      },
      mute(on) {
        for (const track of mic!.getAudioTracks()) track.enabled = !on;
      },
      loud: () => ({ product: over ? 0 : theirs.level(), you: over || muted() ? 0 : mine.level() }),
    };
  } catch (error) {
    close();
    if (talk) given.end(talk);
    throw (error as { why?: string }).why === undefined ? no('failed') : error;
  }
}

/** How loud a sound is, 0 to 1. */
function meter(sound: AudioContext) {
  const node = sound.createAnalyser();
  node.fftSize = 512;
  const values = new Float32Array(node.fftSize);
  return {
    node,
    level() {
      node.getFloatTimeDomainData(values);
      let sum = 0;
      for (const value of values) sum += value * value;
      return Math.min(1, Math.sqrt(sum / values.length) * 3.2);
    },
  };
}
