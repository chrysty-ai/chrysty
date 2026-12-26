# Your app

The people who buy your device get in your app what you have in the Playground: they talk to it, write to it, and make games and agents for it. Every screen is yours. Chrysty has no page and no name in it.

> Every evening at 8, tell Leo a story about his day.

A mother writes this in the Jarvis app. Her Jarvis does it from then on. Nobody at the company that makes Jarvis wrote a
line for that.

## How the parts go together

| Part | It has | It does |
| --- | --- | --- |
| Your device | The device key | Shows a short code for its first owner |
| Your server | Your secret key | Knows who somebody is, and gives your app a token |
| Your app | A token for this person | Everything else |

[A small one that works](examples.md#your-own-app) has all three, to try and to take from.

## 1. Make a secret key

In [the Studio](https://intelligence.chrysty.dev/studio), open **API keys**, and create a secret key. It goes to your
server, and nowhere else:

```bash
CHRYSTY_KEY=chrysty_sk_…
```

> [!WARNING]
> It opens the devices of all your users. Never put it in an app, a page or a public project.

## 2. Your server says who somebody is

People sign in with you, as always. Then your server gets a token for them. Chrysty never asks who they are: it knows only
the id that you give.

**Node.js**

```js
import { server } from 'chrysty/server';
const chrysty = server(process.env.CHRYSTY_KEY);

app.get('/jarvis-token', yourOwnSignIn, async (req, res) => {
  res.send(await chrysty.token(req.user.id));
});
```

**Python**

```python
from chrysty.server import Server
chrysty = Server(os.environ["CHRYSTY_KEY"])

@app.get("/jarvis-token")
def jarvis_token():
    return chrysty.token(current_user.id)
```

**cURL**

```bash
curl https://intelligence.chrysty.dev/v1/tokens \
  -H "Authorization: Bearer $CHRYSTY_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user": "u_123"}'
```

## 3. Connect your app

A web page, React Native, Expo, Electron: anything with `fetch` and `WebSocket`.

```js
import { connect } from 'chrysty/app';

const getToken = async () => (await fetch('/jarvis-token')).text();
const jarvis = connect(getToken);

await jarvis.add('QZTN-GAX3-2RTZ'); // the code on their device
```

A token is a short text, good for an hour. The kit asks for a new one by itself, and needs no address: the token says where
Chrysty is. In Swift, Kotlin or Flutter, use [the endpoints](api.md). Each
one is a plain request.

> [!TIP]
> A page without a bundler takes the same kit from us, in a `<script type="module">`:
> `import { connect } from 'https://intelligence.chrysty.dev/kit/app.js';`

## 4. Let them write

```js
const answer = await jarvis.chat('Dance when I come home');
show(answer);
```

This alone is enough for a whole app. A message has `text`, and more when there is more. Show what your app wants:

| It has | You show |
| --- | --- |
| `did` | What it did, in the words of your code: "Dance for a while" |
| `made` | A picture, a film, music or a file: its address |
| `changed`, `undo` | What is new, and an Undo button: `jarvis.undo(message.undo)` |
| `question` | **Two buttons.** It does nothing before `jarvis.answer(question.id, 'yes')` |
| `play` | A Play button: `jarvis.start(play.key)` |
| `link` | A button that opens the browser: they sign in to their mail or their calendar |

## 5. Let them talk

In a browser, from a click:

```js
const talk = await jarvis.talk({
  onWords: (from, text) => addLine(from, text),
});

talk.end();
```

The kit opens the microphone, plays the voice, and lets people interrupt it. A phone app with a microphone of its own
sends [the sound](sound.md) itself.

## 6. Show what happens

An agent speaks, a game asks, a battery is low. It all comes to `on`:

```js
jarvis.on('message', ({ message }) => show(message));
jarvis.on('question', ({ question }) => ask(question));
jarvis.on('now', ({ device, readings }) => draw(device, readings));
jarvis.on('calls', (call) => ring(() => jarvis.talk({ call })));
jarvis.on('connected', async () => start(await jarvis.me()));
```

`connected` comes first, and again after each pause. `jarvis.me()` then gives all that a first screen needs, in one
answer: their devices, what they can do, what this person made, and what waits for a yes. Before they have added their
first one, `devices` and `can` are empty: show them where the code is.

## 7. A few buttons, and Stop

```js
await jarvis.do('dance', { seconds: 10 });
await jarvis.stop();
```

What is risky fails with `needs_yes`. Ask them, then say it again:

```js
try {
  await jarvis.do('open_door');
} catch (error) {
  if (error.code !== 'needs_yes') throw error;
  const yes = await askThem(error.message);
  if (yes) await jarvis.do('open_door', {}, { yes });
}
```

> [!WARNING]
> Never `jarvis.do` for something that moves without a Stop button on the same screen. And never a yes in somebody's
> name.

## Try it on your phone

Your app on the phone reaches Chrysty by itself. Your own server it reaches by your computer's address on the same Wi-Fi:
`http://192.168.1.20:3000`, not `localhost`.

## Next steps

- [Ship devices](devices.md "package"): The device key, the first owner, the reset button.
- [What people make](creations.md "sparkles"): Games and agents of theirs, and whether they may share them.
- [Webhooks](webhooks.md "webhook"): A message on their phone when your app is closed.
- [API reference](api.md "code"): Every request, with its answer.
