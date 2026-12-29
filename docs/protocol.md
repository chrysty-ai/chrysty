# Protocol

Version 1. The four kits do all of this for you. Read this page to write a kit in another language, or to see what
goes over the wire: text messages on one WebSocket.

```text
your product  ──▶  the line  ◀──  the Studio, a talk
                                  (they never reach the product itself)
```

## 1. The first time: a code, then a key

1. **A code.** The Studio shows one, for the product that is open there (Connect a device): `K7Q-29F`. It works once, for
   ten minutes. The program gets it in `CHRYSTY_CODE`, or asks for it in the terminal. Its line is
   `https://intelligence.chrysty.dev`, or the address in `CHRYSTY_LINE`.
2. **The key.** The line trades the code for the product's own key:

   ```http
   POST <line>/v1/pair
   User-Agent: chrysty-rust/0.1.0
   {"code": "K7Q-29F", "name": "Product", "lib": "rust/0.1.0", "about": "A home robot with wheels"}
   ```

   | Answer | Means |
   | --- | --- |
   | `200 {"ok": true, "key": "cdk1.…", "name": "Nora", "line": "ws://…/v1/line"}` | Keep the key: it is said once |
   | `400 {"error": "bad_code"}` | Unknown, used or too old: ask for another code |
   | `403 {"error": "…"}` | Refused |
   | `429 {"error": "slow_down"}` | More than 30 tries in a minute from one address. Wait a little longer each time |
   | `503 {"error": "try_later"}` | Try again |

**One that people buy** starts with its maker's *device key* instead: the same code in every one of them, and it works
again and again. Each one gets a key of its own, and a code for its owner:

```json
{"ok": true, "key": "cdk1.…", "name": "Jarvis", "line": "ws://…/v1/line", "unit": true, "claim": "MLPN-3867-QMN9"}
```

Keep `claim` with the key. It never changes: it can be printed on the product. Section 8 says how it finds its owner.

Always send a `User-Agent` with your kit's name: some networks refuse a library's own.

**Where the key is kept.** In the person's own folder, never in the project, readable by them only (a chip: in its own
memory). The four kits share one place: `~/.chrysty/products/<20 hex>.json`, with `{"line": "https://…", "key": "cdk1.…"}`,
and `claim` and `next` when it has them. The name is the start of the SHA-256 of the program's full path, so the same
program started again is the same product. Keep a mark of the code, too (a hash, never the code): a program that is started
with *another* code is connected anew. Not one with a `claim`: it stays its owner's.

## 2. The line

Open `<line>/v1/line` as a WebSocket, with the subprotocol `chrysty.v1` and the key in `Authorization: Bearer <key>`.
Where headers can't be set, the key goes in a second subprotocol: `key.<key>`. The first message, within 10 seconds, is
the hello:

```json
{"t": "hello", "v": 1, "lib": "rust/0.1.0", "name": "Product", "about": "A home robot with wheels", "beat": 5000, "moving": false,
 "commands": [
   {"name": "drive", "about": "Drive to a room: kitchen, living room or bedroom", "args": ["room"], "kinds": ["text"], "moves": true, "limit": 30},
   {"name": "light", "about": "Turn your light to a colour", "args": ["colour"], "kinds": ["text"], "values": {"colour": ["red", "green", "blue"]}, "moves": false},
   {"name": "open_door", "about": "Open the front door", "args": [], "risky": true, "moves": false}
 ],
 "readings": [{"name": "battery", "about": "Battery left, in %", "unit": "%"}],
 "events": [{"name": "stuck", "about": "It can't move any more"}]}
```

| Field | Rule |
| --- | --- |
| `commands` | What it can do, 50 at most. `name`: small letters, digits and `_`, starting with a letter, 32 at most. `about`: 300 characters at most |
| `args`, `kinds` | At most 8 names, and for each its kind: `text`, `number`, `bool` or `any`, with a `?` when it can be left out |
| `values` | For each value that is one of a few, its list: 1 to 100 texts or numbers, 60 characters each at most. The kit looks at it too: "Hot water" reaches the function as `hot_water`, and anything else is an error before the function runs |
| `risky` | `true`: always asked first. `false`: never. Left out: Chrysty reads `about` and decides; until then it is asked first |
| `moves` | `true` when left out: running it needs the two-second stop (section 5) |
| `limit` | Seconds it may take, 1 to 600 (30 when left out) |
| `readings` | What it reads, 32 at most. `about`: 200 characters at most. `unit`: 16 |
| `events` | What it tells by itself, 30 at most. `about`: 200 characters at most |
| `beat` | Milliseconds between two `ping` when nothing moves, 500 to 30,000 |

The line answers with a welcome, and its limits:

```json
{"t": "welcome", "v": 1, "name": "Nora", "time": 1797255850136,
 "limits": {"messagesPerSecond": 50, "ackMs": 3000, "stopAfterMs": 2000, "pingMovingMs": 500, "pingIdleMs": 5000, "photoMaxBytes": 524288, "photoMinMs": 1000}}
```

A second program with the same key replaces the first.

## 3. The messages

| The product says | When |
| --- | --- |
| `ping` (the word alone, not JSON) | Every 0.5 s while something that moves runs, else every `beat`. The line answers `pong` |
| `{"t": "r", "r": {"battery": 81}}` | A reading changed: a number, `true` or `false`, a text of 120 characters at most, or `null`. 20 names a message at most |
| `{"t": "e", "n": "stuck", "d": {"where": "hallway"}}` | Something happened. `d`: 2,048 bytes at most |
| `{"t": "ack", "id": "…"}` | A command came: at once, before it runs |
| `{"t": "done", "id": "…", "ok": true, "v": "arrived"}` | It is done. `v`: a short answer, or left out |
| `{"t": "done", "id": "…", "ok": false, "err": "the lock is stuck"}` | It didn't work. `err`: 200 characters at most |
| `{"t": "moving", "on": true}` | It moves by itself, or no longer does |
| `{"t": "ruled", "id": "heating", "ok": true}` | One of its rules ran, now or while the line was away (section 7). `err` when it didn't work |
| `{"t": "live?", "id": "…"}` | Somebody said its name, or pressed its button: may they talk? `id`: a new UUID (section 9) |

| The line says | What to do |
| --- | --- |
| `{"t": "do", "id": "…", "name": "drive", "args": {"room": "kitchen"}, "limit": 30, "by": "Maya"}` | Answer `ack` at once, run it, then answer `done` |
| `{"t": "stop", "by": "Lina"}` | Stop now what runs, and drop what waits |
| `{"t": "name", "name": "Olive"}` | Its new name |
| `{"t": "rules", "rules": [ … ]}` | What it does by itself from now on: keep them, and follow them (section 7) |
| `{"t": "live", "id": "…", "state": "ready", "url": "ws://…"}` | The talk is there: open `url` (section 9). `"state": "failed"` with `why`: not now |
| `{"t": "unclaimed"}` | Instead of the welcome: nobody has it yet (section 8). Stay connected |
| `{"t": "key", "key": "cdk1.…"}` | Its new key: keep it, close with 1000, and open again with it (section 8) |
| `{"t": "slow"}` | Too many messages: some were dropped. Say the readings again a second later |
| `{"t": "err", "why": "bad_readings"}` | One message was refused. The line stays open |
| `{"t": "bye", "why": "…"}` | The line closes next (section 6) |

Commands run one after the other; only `snap` (section 4) and `senses` (section 9) run beside them. The `ack` must come
within 3 seconds and the `done` within `limit`, else the person hears that it didn't answer. A command never waits for a
product that isn't there.

A message or a field you don't know: leave it.

## 4. Photos

One binary message: 4 bytes (the header's length, the biggest byte first), the header as JSON, then the picture.

```text
[00 00 00 34] {"t":"photo","type":"image/jpeg","w":640,"h":480} [the JPEG's bytes…]
```

JPEG, PNG or WebP, 512 KiB at most, one second apart at least. Send one only when the picture changed. Take out what the
camera hides in it: the place, its serial number.

**A photo when it is asked.** A product that sees has one more command: `{"name": "snap", "about": "Take a photo of what it
sees now", "risky": false, "moves": false}`. The line runs it when a question needs its eyes, also while something else
runs: "what do you see?" is asked while it drives. Send the photo first, then `done`. No photo: `done` with `"ok": false`
and why, and the person hears it. Nothing else may take the place of a fresh photo, not even the last one.

## 5. The two-second stop

**While something that moves runs, a product that hears nothing from the line for 2 seconds stops by itself.** It sends
`ping` every half second then, and each one is answered, so two seconds are four answers missed. A robot that goes on
driving on a dead line is the one thing this protocol must never allow.

Count the two seconds from the line's last word, or from the moment the product started to move if that is later. At rest
the line may have been quiet for five seconds, and that is fine.

**Nothing you send may hold this up.** While something moves, a photo on a slow connection has one second to leave, and never
goes past the two: then close the connection, and what moves stops.

This comes on top of the product's own safety. It never replaces it.

## 6. When the line closes

| Code | `bye` | Means | Then |
| --- | --- | --- | --- |
| 4001 | `replaced` | The same product was started twice | Stop, and say so |
| 4002 | | A message broke the rules | Fix it |
| 4003 | `bad_key` | The key opens nothing any more | Delete it, and start again at section 1 |
| 4004 | `removed` | It was removed in the Studio, or its project was deleted | Delete the key, stop, and say so |
| 4007 | `slow` | Far too many messages | Come back later |
| 4008 | `silent` | The line heard nothing from it | Come back |
| 4009 | `off` | Turned off for now | Come back in a minute |
| 4010 | `bad_hello` | Its hello can't be read: `detail` says what | Fix it |
| 4011 | `hello_timeout` | No hello within 10 seconds | Come back |
| 4012 | `claimed` | Somebody has just added it | Come back at once |
| 4013 | `released` | It is nobody's any more | Come back at once |
| other | | The network | Come back |

Come back after half a second, then twice as long each time, with a little chance in it: 5 seconds at most on the same
computer, 30 over the internet.

## 7. What it does by itself

"Under 18 degrees, the heating goes to 20": its builder writes that in the Studio's chat, and the product follows it by
itself, with the line or without it. The line sends all its rules after the welcome, and again when they change:

```json
{"t": "rules", "rules": [
  {"id": "heating", "tells": "", "when": [{"reading": "temperature", "is": "below", "value": 18}], "can": "heating", "args": {"degrees": 20}},
  {"id": "ring", "tells": "bell", "when": [{"reading": "door", "is": "equal", "value": "closed"}], "can": "light", "args": {"on": true}}
]}
```

- **Keep them**, whole, next to the key: `~/.chrysty/products/<20 hex>.rules.json`. They take the place of the ones it had.
  An empty list takes them all away. Started with no line at all, it follows the ones it kept.
- **When.** `is`: `below`, `above`, `equal` or `not_equal`. All the conditions must be true. A reading that nobody knows
  yet makes none of them true. So go on looking at what it reads while the line is away.
- **Without `tells`**, a rule runs once when its conditions turn true, and again only after they were false. One that came
  again unchanged goes on where it was. **With `tells`**, it runs each time the product tells this, while they are true.
- **Five seconds** at least between two times of the same rule: a value goes up and down around its limit. One with
  `tells` rests 0.3 seconds, and doesn't start while its last time still waits or goes on: a lamp answers each press of
  its button.
- **It runs like something that was asked**: in its turn, within its time, and Stop stops it. Then say `ruled`, now or when
  the line is back.
- **Never what is risky**: nobody is there to say yes. The line leaves those rules out, and so does the kit.
- **What moves waits for the line**: without it, nobody could stop it. The rule then runs when the line is back, if its
  conditions are still true.

## 8. One that people buy finds its owner

```text
starts ──▶ unclaimed ──▶ somebody adds it in the maker's app ──▶ 4012 ──▶ a new key ──▶ welcome
               ▲                                                                            │
               └──────────────── 4013 ◀── its reset button, or its owner gives it back ◀────┘
```

1. **Nobody has it.** After its hello comes `unclaimed`, and no welcome. Show its `claim` code: on its screen, as a QR
   code, or out loud. Keep the line open, with its `ping`. Drop the rules of whoever had it, and what waited to be told.
2. **Somebody adds it** with that code. The line closes with 4012: come back at once.
3. **A new key.** After the hello comes `key`. Keep it as `next` beside the old one, close with 1000, and open again with
   it. Once it was welcomed with `next`, that is its key, and the old one opens nothing any more. If `next` is refused
   (4003), drop it: the old one still opens.
4. **It is theirs.** Take the code off its screen.
5. **Its reset button**: `POST <line>/v1/reset` with `Authorization: Bearer <key>` and `{}`. The answer is
   `{"ok": true, "released": true}`, or `false` when nobody had it. The line closes with 4013, and it is at 1 again, with
   the same code. `403 {"error": "not_unit"}`: it came from the Studio, not from a device key.

## 9. People talk with it by its own microphone

A product with a microphone and a loudspeaker says `"live": true` in its hello, and has one more command there:

```json
{"name": "senses", "about": "talks, face", "args": ["at", "feels"], "kinds": ["text?", "text?"], "risky": false, "moves": false, "limit": 20}
```

`about` says what it has: `talks`, `talks, face` or `face`. This command runs beside the others.

1. **A talk begins.** Somebody pressed its button, or said its name: it asks with `live?`, and the line answers with `live`.
   `url` is the address of the sound. `"state": "failed"`: say `why` in plain words, and wait two seconds before you ask
   again. Or the other side begins: `senses` comes with `at`, the address. Answer `done` once it is open.
2. **Open the address** as a WebSocket within 15 seconds, with `?rate=16000&ahead=2` behind it: the samples a second that it
   plays, and how many seconds of its voice it can keep (from 0.2). [The sound of a talk](sound.md) says what goes over it.
   With these two the voice comes in that rate, in its order, and as it is played: step 5 of that page isn't needed. An
   address on `127.0.0.1` is the computer of the Studio: take the host and the port of the line in its place.
3. **It must not hear itself.** It can't take its own voice out of its microphone? Then it sends silence while it speaks, and
   for 0.4 seconds more.
4. **Its button, during a talk.** While it speaks: send `{"t": "cut"}`, throw away what is left, and listen. More of that
   sentence may still be on its way: each piece begins with its number, so throw that away, too. While it listens: send
   `{"t": "bye"}`, and close.
5. **Its face.** What it does is yours to know: `listening` from `ready` on, `thinking` after `you`, `speaking` while its
   voice is heard, `idle` with no talk. How it feels comes as `senses` with `feels`: `neutral`, `happy`, `laughing`, `loving`,
   `sad`, `angry`, `surprised`, `confused`, `sleepy` or `winking`. It stays until the next one. With no talk it is `neutral`.
   [How that looks on a screen](#11-its-face-on-a-screen) is in section 11.

## 10. One that notices things by itself

It looks and listens on the device, and measures signals: `body.knee`, `hand.thumb_up`, `thing.dog`,
`sound.Baby cry, infant cry`, `word.lights off`. All of them are in `python/chrysty/signals.json`, and are written exactly
as there. No picture and no sound goes over the line for this.

**It says so** in the `about` of `senses`: `eyes`, `ears`, `voice`, those of the three it has, and `alone` when it talks with
no internet too. With `ears` and `voice` people talk with it as in section 9. The command takes two values more, `says` and
`language`: then it says those words in its own voice. With nothing, it answers with what it measured in the last minute.

**What to notice** comes with its rules, for such a product only, and is kept with them:

```json
{"t": "rules", "rules": [], "language": "en", "self": {"name": "Jarvis", "job": "…", "manner": "…", "language": "English", "can": ["light"]},
 "notices": [
  {"id": "squats", "count": {"from": [{"reading": "body.knee", "is": "below", "value": 105}], "to": [{"reading": "body.knee", "is": "above", "value": 145}]}, "again": 30, "says": "{n}", "lang": "en"},
  {"id": "asleep", "when": [{"reading": "face.eyes_closed", "is": "above", "value": 0.6}], "for": 3},
  {"id": "plank", "lasts": [{"reading": "body.back", "is": "above", "value": 60}]},
  {"id": "people", "shows": "thing.person"}
]}
```

- **`when`**: it is true once all of them have been true `for` so many seconds; with `"any": true`, one is enough.
- **`count`**: one more each time `from` was true and then `to` is. After `again` seconds with none, the next is number 1.
- **`lasts`**: for how many seconds they have all been true.
- **`shows`**: the signal itself.
- **Each `id` becomes something it reads**, and something it tells when it happens (`{"t": "e", "n": "squats", "d": {"n": 4}}`).
  So rules, agents and other notices can wait for it. `says` is what it then says aloud, with the number in place of `{n}`.
- **Only what is needed is on**: with nothing that needs the camera, the camera is off.
- `self` is what it needs to know of itself to talk when there is no internet. `can`: its functions that need no yes.
  `children`: when it is true, children use this product, and then it never talks without the line.

## 11. Its face on a screen

Its maker designs a face in the Studio. It comes with the rules (section 7) to a product whose `senses` says `face`, and is
kept with them. Every kit draws the very same:

```json
{"t": "rules", "rules": [], "look": {
  "inks": ["101116", "a4f7e6", "ff8f9f"],
  "feels": {
    "neutral": [[1, 0, 1, 39, 38, 12, 20, 0, 6], [1, 1, 1, 81, 38, 12, 20, 0, 6], [2, 2, 1, 54, 62, 66, 62, 0, 3]],
    "loving": [[3, 0, 2, 39, 38, 22, 22, 0, 0], [3, 1, 2, 81, 38, 22, 22, 0, 0], [2, 2, 1, 50, 58, 70, 58, 9, 3]]
  }
}}
```

- **The board** is 120 wide and 90 high, in the middle of the screen, as big as it goes. The first of the `inks` fills the
  whole screen.
- **A stroke** is `[shape, part, ink, …]`, and they are painted in this order.
- **Shapes**: 0 is an oval, 1 a box, 3 a heart, 4 a star. Six numbers follow: `x` and `y` of its middle, how wide, how high,
  turned by how many degrees, how round its corners are. A seventh one: only its outline is there, so thick.
  2 is a line: `x`, `y`, `x2`, `y2`, how far its middle bends down, how thick.
- **Parts**: 0 is the left eye, 1 the right one, 2 the mouth, 3 what is around them.
- **A feeling that isn't there** looks like `neutral`. With no `look` at all, show a face of your own.
- **It lives.** Every two to six seconds the eyes close for a moment, each one around its middle. They look around while it is
  `idle`, up while it is `thinking`, else straight ahead. While it speaks, its mouth is one oval, as open as its voice is
  loud. To feel something else it closes its eyes, and opens them with the other face.
