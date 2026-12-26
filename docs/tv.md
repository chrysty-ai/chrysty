# Games on a TV

"Make a quiz about the series we just watched, for four players." It opens on the TV, and the phones are the buttons. Nobody needs an account to join.

![The TV asks which planet is the biggest in our solar system. Four coloured answers, and the points of Anna, Ben, Nora and Leo.](images/tv.webp)

The app of a TV is a web page, so this is [the kit for your app](app.md). It runs as it is on LG and Samsung TVs from 2020
on. [One that works](examples.md#a-game-on-a-tv) runs in a window on your computer.

## How many play

Their sentence decides, while the page of your TV is open (step 1). That page is how Chrysty knows of a big screen:

| They say | It is a game for |
| --- | --- |
| "Make a quiz about space" | Whoever joins with a phone, one or more |
| "Make a quiz about space for four players" | Four: it begins by itself as soon as they are there |
| "Make a quiz about space for me alone" | One, with the remote. No code, and no phone |

With no TV open, "Make a quiz about space" is for one person, out loud.

## 1. Say that this page is a screen

From then on every game opens here, wherever somebody asked for it, and speaks here:

```js
import { connect } from 'chrysty/app';
const tv = connect(getToken);

tv.screen((play) => draw(play));
```

`play` is whole each time. Draw what stands in it:

| It has | You show |
| --- | --- |
| `name`, `text` | The game, and what it says or asks. The voice says the answers to choose from, too; here they are only in `options` |
| `code` | Others can join now: five letters, and a QR code |
| `players` | Who plays, with their points, and who has `answered` |
| `options`, `seconds` | The answers to choose from, and the time that is left |

`what` says what is new: `on` when a game begins, `players` while others can join, `say` and `ask`, and `off` when it is
over.

They ask for a game out loud with `tv.talk()`, from a button on the remote, or in writing:

```js
const answer = await tv.chat('Make a quiz about space');

if (answer.play) await tv.start(answer.play.key); // your Play button
```

A new game is ready in about a minute, and `play` is there. One that they have already begins on the TV by itself.

## 2. Show the code

A phone that points its camera at the TV opens your page, with the code in its address:

```js
import { qr } from 'chrysty/qr';

picture.innerHTML = qr(`https://your.page/join?code=${play.code}`);
```

## 3. Let phones join

Your server lets them in, with the code and a name:

**Node.js**

```js
import { server } from 'chrysty/server';
const chrysty = server(process.env.CHRYSTY_KEY);

app.post('/join', async (req, res) => {
  res.send(await chrysty.join(req.body.code, req.body.name));
});
```

**Python**

```python
from chrysty.server import Server
chrysty = Server(os.environ["CHRYSTY_KEY"])

@app.post("/join")
def join():
    return chrysty.join(request.json["code"], request.json["name"])
```

## 4. Draw their buttons

```js
import { guest } from 'chrysty/app';
const phone = guest(token); // keep it: after a reload it is the same seat

phone.on((play) => drawButtons(play.options, play.you));

await phone.answer('Jupiter');
```

`play.you` is their own seat: whether the game waits for them, whether they have answered, and their points. This page can
do nothing else with your device.

When everybody is there, somebody presses "We are all here": `phone.begin()`, or `tv.begin(play.key)` on the TV. A game
for four begins by itself, as soon as four have joined. While somebody is missing, `begin` is refused, and its message
says how many.

## Try it at home

A phone can't open `localhost`. Put your computer's address on the same Wi-Fi in the QR code, for example
`http://192.168.1.20:3000/join?code=…`.

> [!TIP]
> A page without a bundler takes both parts from us, in a `<script type="module">`:
> `https://intelligence.chrysty.dev/kit/app.js` and `https://intelligence.chrysty.dev/kit/qr.js`.

## Without a TV

The same game asks for their names out loud, and then one after the other. You write nothing for that.

## One who plays alone

The remote is enough. A button answers with `tv.say(play.key, 'Jupiter')`.
