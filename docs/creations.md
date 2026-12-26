# User creations

"Make a game where you make a face and I guess the feeling." The people who have your device make such things with a sentence, in your app. What they make is theirs alone, on all of their devices.

## They ask for it

It is a message like any other:

```js
const { play } = await jarvis.chat('Make a game where I guess your feeling');

if (play) showPlayButton(play.name, () => jarvis.start(play.key));
```

The game is written, played once by itself to see that it works, and then it is there. It takes about a minute. Meanwhile
your app hears [`working`](live.md#what-comes).

| They write | What they get | In your app |
| --- | --- | --- |
| "Make a game where…" | A game | A Play button |
| "When someone claps, light up" | A behaviour, always on | A switch |
| "Every morning at 7, wake me with a joke" | An agent | Its next time |
| "When it is under 18 degrees, heat to 20" | A rule | A line of text |

## Show what they have

```js
for (const one of await jarvis.creations()) {
  addRow(one.name, one.about, one.on);
}
```

`start` and `end` begin and end one, `remove` deletes it.

## They play it

With their voice, or with buttons of yours. A game that asks something comes as `play`:

```js
jarvis.on('play', ({ what, key, text, options }) => {
  if (what === 'ask') showButtons(text, options, (words) => jarvis.say(key, words));
  if (what === 'off') hideGame();
});

await jarvis.start('app:emotions');
await jarvis.talk({ start: 'app:emotions' }); // or out loud
```

`play` is whole each time: draw what stands in it.

A quiz for the whole family opens on [a TV](tv.md), and the phones are the buttons.

## Let people share

As it comes, nothing leaves the person who made it. Under **Settings** in the Studio you choose:

| | What it means |
| --- | --- |
| **No** | Everything stays with who made it |
| **After your review** | They may share it with everybody who has the same device. You look at each one first |
| **Yes** | The same, without your review |

Somebody who shares sees first what the others will get. Their name, and what is private, is taken out.

```js
const question = await jarvis.share('app:emotions'); // shows what others will see
await jarvis.answer(question.id, 'yes');

const [first] = await jarvis.shared(); // what the others share
await jarvis.take(first.id);           // a copy of their own
```

So your device gets its own catalogue: one person makes a game, and the others add it with one click.

## It stays safe

- A game can use what your code can do, and nothing else.
- What is risky asks for a yes each time, in a game too.
- Stop ends everything that runs.
