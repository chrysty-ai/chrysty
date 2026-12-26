# Webhooks

Your app is closed, and an agent has something to say? Chrysty tells your server, and your server sends the message to their phone.

## 1. Give the address of your server

In the Studio, under **Webhooks**. Or from your code:

**Node.js**

```js
const secret = await chrysty.listen('https://jarvis.example/chrysty');
```

**Python**

```python
url = "https://jarvis.example/chrysty"
secret = chrysty.ask("PUT", "/v1/webhook", {"url": url})["secret"]
```

It gives a secret, once. Keep it on your server as `CHRYSTY_WEBHOOK_SECRET`.

## 2. Hear what happens

**Node.js**

```js
app.post('/chrysty', express.raw({ type: '*/*' }), (req, res) => {
  // It throws when this isn't from Chrysty.
  const { type, data } = chrysty.event(req.body, req.headers);
  if (type === 'message') push(data.user, data.text);
  if (type === 'question') push(data.user, data.text);
  res.sendStatus(200);
});
```

**Python**

```python
@app.post("/chrysty")
def chrysty_event():
    # It raises when this isn't from Chrysty.
    event = chrysty.event(request.data, request.headers)
    if event["type"] in ("message", "question"):
        push(event["data"]["user"], event["data"]["text"])
    return ""
```

`event` takes the secret from `CHRYSTY_WEBHOOK_SECRET`. Answer with 200 within a few seconds. Without it, the event comes
again later.

> [!WARNING]
> Give `event` the body exactly as it came, not parsed. The signature is about these bytes.

## What comes

| Type | When |
| --- | --- |
| `message` | It wrote something by itself: an agent, a rule |
| `question` | Something waits for their yes |
| `limit` | They reached the most you allow for a month |
| `problem` | They told you about a problem |
| `worry` | A child said that [it may need help](children.md#3-somebody-of-yours-reads-the-worries) |

[All of them, with what is in each](events.md). They are about your users. What you try yourself in the Playground sends none.

## It didn't answer?

Without a 200 within 20 seconds, the event comes again: after 5 seconds, 5 minutes, half an hour, and so on, for three
days. Under **Webhooks** you see how the last ones went.

## Try it on your computer

Chrysty can't reach `localhost`. `example` makes an event like ours, signed with your own secret. Any secret will do for
this, the same on both sides: `CHRYSTY_WEBHOOK_SECRET=whsec_dHJ5`.

**Node.js**

```js
const event = { user: 'u_123', text: 'May I open the front door?' };
const { body, headers } = chrysty.example('question', event);

await fetch('http://localhost:3000/chrysty', { method: 'POST', body, headers });
```

**Python**

```python
event = {"user": "u_123", "text": "May I open the front door?"}
body, headers = chrysty.example("question", event)

requests.post("http://localhost:3000/chrysty", data=body, headers=headers)
```

For the real ones, a tunnel gives your computer a public address while you build, as with any other webhook:
`cloudflared tunnel --url http://localhost:3000`, or `ngrok http 3000`.
