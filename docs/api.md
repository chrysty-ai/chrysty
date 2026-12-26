# API reference

Everything your app and your server can do is a plain HTTPS request. The kits for JavaScript and Python send it for you, and any other language can, too.

**Address**

```text
https://intelligence.chrysty.dev
```

## Three ways to ask

Each request says who asks, in the header `Authorization: Bearer …`:

| Who | With | What it may do |
| --- | --- | --- |
| **Your app** | The token of one person: `chrysty_ut_…` | All that this person may: talk, write, make, connect |
| **Your server** | Your secret key: `chrysty_sk_…` | All that is yours. With `Chrysty-User: u_123` also what this person may |
| **A phone in a game** | The token of a guest: `chrysty_gt_…` | Answer in that game |

Your secret key comes from [the Studio](https://intelligence.chrysty.dev/studio), under **API keys**. The two tokens
come from your server.

> [!WARNING]
> Never put the secret key in an app or a page. It opens the devices of all your users. A request with it from a web page
> is refused.

## The first request

Your server asks for a token for one of your users. You choose the id: it is the one that you have already.

**Node.js**

```js
import { server } from 'chrysty/server';
const chrysty = server(process.env.CHRYSTY_KEY);

const token = await chrysty.token('u_123');
```

**Python**

```python
from chrysty.server import Server
chrysty = Server(os.environ["CHRYSTY_KEY"])

token = chrysty.token("u_123")
```

**cURL**

```bash
curl https://intelligence.chrysty.dev/v1/tokens \
  -H "Authorization: Bearer $CHRYSTY_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user": "u_123"}'
```

Then your app writes for them. One endpoint is enough for a whole app:

**Browser**

```js
import { connect } from 'chrysty/app';
const jarvis = connect(getToken);

const answer = await jarvis.chat('Wake me at 7 with a joke');
```

**cURL**

```bash
curl https://intelligence.chrysty.dev/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"words": "Wake me at 7 with a joke"}'
```

## What comes back

JSON, with status 200:

```json
{
  "message": {
    "id": 812,
    "from": "product",
    "text": "Done! I wake you at 7 with a joke, every morning.",
    "at": "2026-12-24T18:03:11.000Z",
    "changed": [
      { "what": "Agent", "value": "Morning joke", "note": "every day at 07:00" }
    ],
    "undo": 14
  }
}
```

When it doesn't work, the status is another one, and the answer says why:

```json
{
  "ok": false,
  "error": "needs_yes",
  "message": "\"Open the front door\" needs a yes from the person each time. …"
}
```

`error` is for your code, and stays the same. `message` is for you. [Every error](errors.md).

## More than requests

- [Live updates](live.md "zap"): What happens, as it happens, on one WebSocket.
- [Webhook events](events.md "webhook"): What your server hears when your app is closed.
- [The sound of a talk](sound.md "audio-lines"): For a phone app with its own microphone.
- [Errors](errors.md "triangle-alert"): Each one, and what to do.

## How often

| Who | Requests a minute |
| --- | --- |
| Each person, with their token | 240 |
| Your server, with your secret key | 1,200 |
| A phone in a game | 120 |

More than that answers `slow_down`. To see what is new, don't ask again and again: open [the live line](live.md).

## For programs

- `https://intelligence.chrysty.dev/v1/openapi.json` describes all of it, for Postman, for a tool that writes a client, or
  for your AI.
- [One long page](https://intelligence.chrysty.dev/docs/guide/endpoints.md) has every endpoint as text.
