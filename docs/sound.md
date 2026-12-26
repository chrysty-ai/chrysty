# The sound of a talk

In a browser and in a web view, `jarvis.talk()` does all of this. In your device, [`hears` and `speaks`](face.md) do. A phone app with a microphone of its own does it on one WebSocket, and so does a device in a language that has no kit.

## 1. Begin a talk

[`POST /v1/talk`](https://intelligence.chrysty.dev/docs/api/start-a-talk) gives the address of the sound (a device
[asks its line](protocol.md) for it). Open it within 15 seconds:

```json
{
  "talk": "5a90…",
  "sound": "wss://intelligence.chrysty.dev/v1/talks/5a90…/sound"
}
```

## 2. Send the microphone

16-bit PCM, one channel, 16,000 samples a second, little-endian, in pieces of 20 to 100 ms.

> [!NOTE]
> Its echo must be taken out, or it hears itself. Every phone can do that: `voiceChat` on an iPhone,
> `VOICE_COMMUNICATION` on Android.

To stop, send `{"t": "bye"}`.

## 3. Play its voice

It comes in pieces: first 8 bytes, the number of the sentence and the samples a second, as two little-endian 32-bit
numbers. Then 16-bit PCM.

**Swift**

```swift
let id = data.load(as: UInt32.self)
let rate = data.load(fromByteOffset: 4, as: UInt32.self)
play(data.dropFirst(8), of: id, at: rate)
```

**Kotlin**

```kotlin
val head = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
val id = head.int
val rate = head.int
play(data.copyOfRange(8, data.size), id, rate)
```

## 4. Follow what happens

Between the sound come short texts:

| Text | What it means |
| --- | --- |
| `{"t": "ready"}` | It listens |
| `{"t": "words", "id": 3, "text": "…"}` | What it says in sentence 3 |
| `{"t": "you", "text": "…"}` | What it heard |
| `{"t": "end", "id": 3}` | That was all of sentence 3 |
| `{"t": "hold"}` | They began to speak: wait |
| `{"t": "on"}` | It was only a cough: go on |
| `{"t": "cut"}` | They mean it: throw away what is left |
| `{"t": "over"}` | The talk is over |

## 5. Say how far they heard it

While you play, a few times a second, from 0 to 1:

```json
{ "t": "at", "id": 3, "part": 0.4 }
```

So it knows what they didn't hear when they cut in, and doesn't believe that it was said.

## A small device

A chip can't keep a whole answer, and plays at one rate. Say so behind the address:

```text
wss://intelligence.chrysty.dev/v1/talks/5a90…/sound?rate=16000&ahead=2
```

`rate` is the samples a second that it plays, `ahead` how many seconds of the voice it can keep. Now the sound comes in that
rate, piece after piece, as it is played, and step 5 isn't needed. To stop what it says and listen, send `{"t": "cut"}`, and
throw away what still comes of that sentence.
