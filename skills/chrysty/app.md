# Your own app

The people who buy your product get what you have in the Studio, in **your** app: they talk to it, write to it, and make
games, agents and behaviours for it with a sentence. Every screen is yours. Chrysty has no page and no name in it.

> A mother opens the Jarvis app and writes: "Every evening at 8, tell Leo a story about his day." Her Jarvis does it from
> then on. Nobody at the company that makes Jarvis wrote a line for that.

- **What someone makes is theirs alone**, on all of their products. Others get it only when you allow it (below).
- **You decide** what your app shows of all this: only a chat, only a talk button, or everything.

## 1. Your device shows a code

The page "API keys" of the Studio gives a **device key**. The same one goes into every device you sell. Each one then waits
for its first owner, with a short code of its own:

```python
@robot.on_unclaimed
def show(code):                 # "QZTN-GAX3-2RTZ"; None once somebody has it
    screen.show(code or "")     # or a QR code, or it says it out loud

robot.start(code="YOUR-DEVICE-KEY")
```

`robot.reset()` belongs to its reset button: it is nobody's any more, and waits for the next owner. In the others:

| | Its code | The device key | Its reset button |
| --- | --- | --- | --- |
| TypeScript | `robot.onUnclaimed((code) => …)`, `null` once somebody has it | `robot.start({ code })` | `await robot.reset()` |
| C++ | `robot.onUnclaimed([&](const std::string& code) { … })`, `""` once somebody has it | `robot.code("…")` | `robot.reset()` |
| C | `chrysty_on_unclaimed(robot, show, NULL)`, `NULL` once somebody has it | `chrysty_code(robot, "…", NULL)` | `chrysty_reset(robot)` |

The code can also come from outside of your program: `CHRYSTY_CODE=… ./robot`.

## 2. Your server says who somebody is

Your users sign in with you, as always. Chrysty never asks who they are: it knows only the id you give. The page
"API keys" of the Studio makes a **secret key** for your server. It stays where your server keeps its other secrets, here as `CHRYSTY_KEY`,
and never goes into an app or a page.

```js
import { server } from 'chrysty/server';
const chrysty = server(process.env.CHRYSTY_KEY);

app.get('/jarvis-token', yourOwnSignIn, async (req, res) => {
  res.send(await chrysty.token(req.user.id));
});
```

```python
from chrysty.server import Server
chrysty = Server(os.environ["CHRYSTY_KEY"])

@app.get("/jarvis-token")
def jarvis_token():
    return chrysty.token(current_user.id)
```

`token` gives the token itself: a text, good for an hour. The kit in the app asks for the next one by itself. In another
language it is one request: `POST /v1/tokens` with `{"user": "<their id>"}`.

## 3. Your app

A web page, React Native, Expo, Electron: anything with `fetch` and `WebSocket`. **Build on the kit, not on the endpoints**:
it opens the microphone, plays the voice, lets people interrupt it, and comes back by itself after a lost connection. It
needs no address: the token says where Chrysty is.

```js
import { connect } from 'chrysty/app';
const jarvis = connect(() => fetch('/jarvis-token').then((answer) => answer.text()));

await jarvis.add('QZTN-GAX3-2RTZ');  // the code on their device
const answer = await jarvis.chat('Dance when I come home');  // they write
// Out loud, in a browser:
const talk = await jarvis.talk({ onWords: (from, text) => … });
```

- **A page without a bundler** takes the same kit from us, in a `<script type="module">`:
  `import { connect } from 'https://intelligence.chrysty.dev/kit/app.js';`, and `qr` from `…/kit/qr.js`.
- **Swift, Kotlin or Flutter**: [the endpoints](endpoints.md). Each one is a plain request.

**A message** has `text`, and more when there is more. Show what your app wants:

| It has | You show |
| --- | --- |
| `did` | What it did, in the words of your code: "Dance for a while" |
| `made` | A picture, a film, music, a file: its address |
| `changed`, `undo` | What is new ("Agent: Evening story, every day at 20:00"), and an Undo button: `jarvis.undo(message.undo)` |
| `question` | **Two buttons**: `jarvis.answer(question.id, 'yes')`. It does nothing before that |
| `play` | A Play button: `jarvis.start(play.key)`, or out loud `jarvis.talk({ start: play.key })` |
| `link` | A button that opens the browser: they sign in to their mail, their calendar… |

**What happens by itself** comes to `on`: an agent that speaks, a game that asks, a yes that is needed, a battery.

```js
jarvis.on('message', ({ message }) => show(message));
jarvis.on('question', ({ question }) => ask(question));
jarvis.on('calls', (call) => ring(() => jarvis.talk({ call })));  // it calls them
jarvis.on('play', ({ key, what, text, options }) => …);  // a game: say, ask, off
jarvis.on('connected', async () => draw(await jarvis.me()));  // and after a pause
```

`jarvis.me()` gives everything a first screen needs: `product` (its `name`, `''` until its maker gave it one), `devices`,
`can`, `creations`, `questions`. Before they have added their first device, `devices` and `can` are empty.

**Buttons** for what your code can do: `jarvis.do('dance', { seconds: 10 })`. What is risky fails with `needs_yes`: ask
them, then `jarvis.do('open_door', {}, { yes: true })`. And **a Stop button, always in reach**: `jarvis.stop()`.

## Games, apps and behaviours

"Make a game where you make a face and I guess the feeling": it is written, played once by itself to see that it works,
and it is there, with a Play button. They play it with their voice, or with buttons of yours: a game that asks something
comes as `play` with `what: 'ask'`; `jarvis.say(key, 'happy')` answers. "When someone claps, light up" is a behaviour: it
runs by itself. All of it uses only what your code can do, reads and tells. What is risky asks for a yes each time.

## Games on a TV

"Make a quiz about the series we just watched, for four players": it opens on the TV, and the phones are the buttons. The
app of a TV is a web page, so this is the same kit. It runs as it is on LG and Samsung TVs from 2020 on.

**The page on the TV** says that it is a screen. From then on every game opens there, wherever it was asked for, and
speaks there:

```js
jarvis.screen((play) => draw(play));
```

**Who plays** is in their sentence: "Make a quiz about space" is for whoever joins with a phone, one or more; "for four
players" begins by itself with the fourth; "for me alone" has no code, and the remote answers. For that, this page must be
open when they ask: it is how Chrysty knows of a big screen. With none open, "Make a quiz about space" is for one person.

**It begins** when they say so ("play the quiz"), or with your Play button: a new game gives `message.play`, and
`jarvis.start(message.play.key)` starts it. "Make a quiz about space" again, and the one they have begins by itself. On the
TV they ask out loud with `jarvis.talk()`, from a button of the remote. `play.what` says what is new: `on`, `players` while
others can join, `say`, `ask`, and `off` at the end.

`play` is whole each time: draw what stands in it.

| It has | You show |
| --- | --- |
| `name`, `text` | The game, and what it says or asks. The voice says the answers to choose from, too; here they are only in `options` |
| `code` | Others can join now: the five letters, and a QR code: `box.innerHTML = qr('https://your.page/join?code=' + play.code)`, with `qr` of `chrysty/qr`: it gives an SVG |
| `players` | Who plays, with their points, and who has `answered` |
| `options`, `seconds` | The answers to choose from, and the time that is left |

A button of the remote answers for one who plays alone: `jarvis.say(play.key, 'Jupiter')`. "We are all here" is
`jarvis.begin(play.key)`: refused (`too_few`) while somebody is missing, and its message says how many.

**The phones** need no account and no app: a page of yours. A phone can't open `localhost`: while you build, your
computer's address on the same Wi-Fi goes into the QR code. Your server lets them in, with `chrysty` as above (Python has
`chrysty.join`, too):

```js
app.post('/join', async (req, res) => {
  res.send(await chrysty.join(req.body.code, req.body.name));
});
```

```js
import { guest } from 'chrysty/app';
const phone = guest(token);  // keep the token: after a reload it is the same seat
phone.on((play) => draw(play, play.you));  // you: asked, answered, points
await phone.answer('Jupiter');
```

**To see it play** before you have a TV and phones, pretend them, on the server's side. An AI writes the quiz: a minute,
and some cents.

```js
// try-quiz.mjs: node --env-file=.env try-quiz.mjs
import { connect, guest } from 'chrysty/app';
import { server } from 'chrysty/server';
const chrysty = server(process.env.CHRYSTY_KEY);
const tv = connect(() => chrysty.token('user_who_tries'));
let phones = 0;
tv.screen(async (play) => {
  console.log(play.what, play.text, play.options);
  if (!play.code || phones) return;
  phones = 2;
  for (const name of ['Anna', 'Ben']) {
    const phone = guest(await chrysty.join(play.code, name));
    phone.on(({ what, options, you }) => { if (what === 'ask' && you?.asked) void phone.answer(options[0] ?? 'Mars'); });
  }
});
const { play, text } = await tv.chat('Make a quiz about space for two players');
console.log(text);
if (play) await tv.start(play.key);
setTimeout(() => process.exit(), 90_000);
```

**The same game without a TV** asks for their names out loud, and then one after the other. You write nothing for that.

[A TV and its phones, to try and to take from](../../examples/tv/README.md).

## Sharing is yours to allow

As it comes, nothing leaves the person who made it. In the chat of the Studio, or in its Settings, you choose:

- **no**: everything stays with who made it.
- **looked**: they may share a creation with everybody who has the same device. You look at each one first.
- **yes**: the same, without your look.

They see before their yes what the others will get: their names and what is private are taken out. Then `jarvis.shared()`
lists what others share, and `jarvis.take(id)` adds a copy of their own.

## A new version, when you say so

What you change in the Studio reaches your users only when you send it: to a few first, then to all, or back again
(`chrysty.release('few')`, or in the Studio). What they changed themselves stays theirs.

## Their mail, their calendar

"What's in my mails?": they connect the account once, on its own sign-in page, in the browser of their phone. Neither you
nor Chrysty sees a password. What sends, deletes or pays waits for their yes. For what costs no money they may answer
"always" (`question.always`).

```js
// Open this address in their browser.
const { url } = await jarvis.signIn('gmail', 'jarvis://signed-in');
// They come back to jarvis://signed-in?account=…&code=…
await jarvis.signedIn(account, code);
```

## Its camera

The first time something needs its camera ("what is this plant?", "count my squats", a game that looks), they are asked
once, out loud or as a `question`. Until their yes it stays closed. `jarvis.allowed()` lists every yes that holds for each
time, and `jarvis.askAgain('camera')` takes one back: a good place is the settings of your app.

## Messages when your app is closed

Give the address of your server on the page "Webhooks" (or once from your server: `await chrysty.listen(url)` gives the
secret). It then gets what happens, signed. `message` and `question` are what a phone should show:

```js
// The body as it came, not parsed. The secret is in CHRYSTY_WEBHOOK_SECRET.
app.post('/chrysty', express.raw({ type: '*/*' }), (req, res) => {
  const { type, data } = chrysty.event(req.body, req.headers);
  if (type === 'message' || type === 'question') push(data.user, data.text);
  res.sendStatus(200);
});
```

```python
@app.post("/chrysty")
def chrysty_event():
    event = chrysty.event(request.data, request.headers)
    if event["type"] in ("message", "question"):
        push(event["data"]["user"], event["data"]["text"])
    return ""
```

Chrysty can't reach `localhost`. To try the route, send it an event like ours, made with any secret, the same on both sides
(`CHRYSTY_WEBHOOK_SECRET=whsec_dHJ5`): `chrysty.example('question', { user: 'u_1', text: 'May I open the door?' })` gives
`{ body, headers }`; in Python `body, headers = chrysty.example("question", {…})`. [Every event](endpoints.md).

## When children use it

The grown-up agrees first, and your app is for them. The child gets a token of its own, that talks and plays, and no more:
[that page](children.md) has all of it.

## Try it with a phone

The phone reaches Chrysty by itself: the token says where it is. Your own server it reaches by your computer's address on
the same Wi-Fi: `http://192.168.1.20:3000`, not `localhost`.

## All of it at once

[A small app that works](../../examples/your-app/README.md): its server, its page and a pretended robot, to read and to
take from.

## Never

- Never the secret key in an app, a page or a public project. It opens the products of all your users.
- Never a yes in their name: `yes: true` and `answer(…, 'yes')` only after they pressed it.
- Never `jarvis.do` for something that moves without a Stop button on the same screen.
