# Live updates

Your app hears what happens as it happens, on one WebSocket: an agent speaks, a game asks, a battery goes down. The kit keeps the line open for you.

**With the kit**

```js
const deaf = jarvis.on('message', ({ message }) => show(message));

deaf(); // hears it no more
```

**Without it**

```js
const line = new WebSocket(
  'wss://intelligence.chrysty.dev/v1/live',
  ['chrysty', token],
);

line.onmessage = ({ data }) => {
  const news = JSON.parse(data);
  if (news.type === 'message') show(news.message);
};
```

The second subprotocol is the person's token. When the token is over, the line closes with `4401`: open it again with a new
one.

## What comes

| Type | What it says |
| --- | --- |
| `message` | It wrote, or did something by itself: an agent, a rule. Also what they wrote on another phone |
| `now` | How a device is, when something about it is new: once a second at most |
| `question` | Something waits for a yes, or was answered |
| `play` | A game: what it says, what it asks, who plays |
| `calls` | It wants to talk now |
| `working` | It needs a moment. `on` says for what: `app` (it writes a game), `agent` (it tries out an agent) or `try` |
| `account` | An account was connected, or must be connected again |
| `rule` | A rule ran, and whether it worked |
| `learned` | What it remembers now, and what it forgot |
| `problem` | Your answer to a problem that they sent |
| `changed` | Something else is new: ask [`/v1/me`](https://intelligence.chrysty.dev/docs/api/get-everything-at-once) again |

The kit has one of its own: `connected`, also after a pause. Ask `jarvis.me()` again then, because something may have
happened in between.

## How a device is

```json
{
  "type": "now",
  "device": "6f1c…",
  "online": true,
  "moving": false,
  "readings": { "battery": 82 }
}
```

## It calls

An agent wants to say something out loud: "Good morning! Shall I read you the news?" Let the phone ring, and answer with a
[talk](sound.md):

```js
jarvis.on('calls', (call) => ring(call.name, () => jarvis.talk({ call })));
```

```json
{
  "type": "calls",
  "name": "Morning joke",
  "talk": "5a90…",
  "sound": "wss://intelligence.chrysty.dev/v1/talks/5a90…/sound"
}
```

It calls only an app that listens for it. Without the kit, say so on this line: `{"type": "calls", "on": true}`. Else it
writes what it wanted to say.

## A game

```json
{
  "type": "play",
  "key": "app:emotions",
  "name": "Emotions",
  "what": "ask",
  "text": "How do I feel?",
  "options": ["happy", "sad"],
  "players": [],
  "seconds": 20
}
```

It is whole each time, so draw what stands in it. A page that opens in the middle of a game gets it at once.

| Field | What it says |
| --- | --- |
| `what` | What is new: `on`, `say`, `ask`, `players` or `off` |
| `options` | The answers to choose from. Empty: they answer in their own words |
| `seconds` | How long there still is for an answer |
| `players` | `[{"name": "Anna", "points": 2, "here": true, "asked": true, "answered": true}]` |

### On a TV

A page that shows games says `{"type": "screen", "on": true}` on this line (`tv.screen(…)` does it). Games open there from
then on, and `play` has two more fields:

- `sound`: its voice, an address of `audio/wav` that comes while it is made. Empty: stop it, everybody has answered.
- `code`: others can join now, with these five letters.

The phone of somebody who joined opens the same line with its own token. It hears only `play`, of its own game. The line
closes with `4404` when the game is over. [How games on a TV work](tv.md).
