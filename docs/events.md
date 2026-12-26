# Webhook events

What your server hears when something happens, as a signed POST to the address that you gave. [How to set it up](webhooks.md).

```json
{
  "type": "message",
  "timestamp": "2026-12-24T18:03:11.000Z",
  "data": {
    "user": "u_123",
    "name": "Morning joke",
    "text": "Why did the robot cross the road? It was programmed by a chicken."
  }
}
```

Answer with 200 within a few seconds. `data.user` is your own id of that person.

## Every event

| Type | When | What is in `data` |
| --- | --- | --- |
| `message` | It wrote something by itself | `user`, `name` (of its agent), `text` |
| `question` | Something waits for their yes | `user`, `id`, `text` |
| `device.added` | They added a device | `user`, `device` |
| `device.removed` | They gave it back, or somebody reset it | `user`, `device` |
| `account` | An account was connected, must be connected again, or is gone | `user`, `name`, `status`: `on`, `again` or `gone` |
| `limit` | They reached the most that you allow for a month | `user`, `month_usd` |
| `problem` | They told you about a problem | `user`, `id`, `words` |
| `worry` | A child said that [it may need help](children.md#3-somebody-of-yours-reads-the-worries) | `user`, `id`, `words` |
| `shared` | Somebody wants to share what they made, and you look first | `user`, `id`, `name` |
| `money` | Your credit comes to its end | `left_usd`, `rests` |

`money` is about you, so it has no `user`. With `rests: true` your credit is used up, and your devices use no AI until you add some in the Studio.

## Is it from Chrysty?

`chrysty.event(…)` checks it, and gives you the event. In another language, any library for
[Standard Webhooks](https://www.standardwebhooks.com) does the same, with your secret `whsec_…`. Three headers come with
each event:

| Header | What it is |
| --- | --- |
| `webhook-id` | The same one when an event comes again: so you can leave out the second |
| `webhook-timestamp` | When it was sent. Older than five minutes: refuse it |
| `webhook-signature` | `v1,` and the signature of `id.timestamp.body` |

## When your server doesn't answer

The event comes again after 5 seconds, 5 minutes, half an hour, 2 hours, and so on: ten times in all, for three days.
