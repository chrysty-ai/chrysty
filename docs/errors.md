# Errors

An answer whose status isn't 200 says what is wrong: a short name for your code, and a sentence for you that says what to do.

```json
{
  "ok": false,
  "error": "month_limit",
  "message": "This person has reached the most you allow for a month."
}
```

In the kits it is a `ChrystyError`, with the same words:

**JavaScript**

```js
try {
  await jarvis.do('open_door');
} catch (error) {
  if (error.code === 'needs_yes') ask(error.message);
}
```

**Python**

```python
from chrysty.server import ChrystyError

try:
    chrysty.token("u_123")
except ChrystyError as error:
    print(error.code, error)
```

## Who asks

| Error | Status | What to do |
| --- | --- | --- |
| `no_key` | 401 | Send `Authorization: Bearer …`, with a token or your secret key |
| `bad_token` | 401 | The token is over, or was signed out. Your app asks your server for a new one. The kit does so by itself |
| `bad_key` | 401 | This secret key was ended in the Studio, or a letter is missing |
| `key_in_app` | 403 | The secret key came from a page or an app, where anybody can read it. Take it out, and make a new one |
| `needs_key` | 403 | Only your own server may do this |
| `which_user` | 400 | This is about one person. Add `Chrysty-User: <their id>` |
| `grown_up` | 403 | This was the token of a child, and only the grown-up may do this |
| `consent` | 403 | [Children use this device](children.md), and no grown-up has agreed yet |

## It waits for somebody

| Error | Status | What to do |
| --- | --- | --- |
| `needs_yes` | 409 | It is risky. Ask the person, then send the same with `"yes": true` |
| `offline` | 409 | Their device isn't connected right now |
| `not_connected` | 409 | The account could not be connected. The message says why |
| `busy` | 409 | It is still answering the message before |

## Limits

| Error | Status | What to do |
| --- | --- | --- |
| `month_limit` | 402 | This person reached the most that you allow for a month. You change it in the Studio |
| `maker_limit` | 402 | Your credit is used up. Add some in the Studio, under your account |
| `day_limit` | 429 | What may be used for free today is used up. It goes on tomorrow |
| `slow_down` | 429 | [Too many requests](api.md#how-often) in a minute, or too many wrong codes |
| `busy` | 429 | Too much is going on at once. Try again in a moment |
| `too_many` | 409 | You have as many devices or people as you may have now. The message says what helps |

## Its own functions

| Error | Status | What it means |
| --- | --- | --- |
| `cannot` | 404 | Your device has no function with this name. The message names the ones it has |
| `bad_args` | 400 | A value is missing or wrong. The message says which |
| `failed` | 502 | Your own function ended with an error. Its words are in the message |
| `timeout` | 502 | It didn't answer in time |
| `stopped` | 502 | Somebody pressed Stop before the end |

## Games and what people make

| Error | Status | What it means |
| --- | --- | --- |
| `asks_nothing` | 409 | The game has asked nothing just now |
| `no_game` | 404 | No game has this code |
| `begun`, `full` | 409 | Too late to join, or every place is taken |
| `too_few` | 409 | More people must join first. The message says how many |
| `over` | 404, 409 | The game is over, or this question was answered already |
| `by_itself` | 409 | A rule can't be started: it runs when its time comes |
| `nothing_changed` | 409 | It was so already. The message says why |
| `sharing_off` | 403 | You don't let people share. You change it in the Studio |
| `not_shared` | 409 | It can't be shared as it is. The message says why |

## What you sent

| Error | Status | What to do |
| --- | --- | --- |
| `missing` | 400 | Something that must be there isn't. The message names it |
| `not_found` | 404 | There is no such thing, or it isn't this person's |
| `bad_code` | 404, 409 | The code is wrong, or over |
| `claimed`, `yours`, `too_many` | 409 | The device belongs to somebody already, is theirs already, or they have too many |
| `bad_answer`, `bad_to`, `bad_url`, `bad_user`, `bad_photo`, `bad_return_to` | 400 | This value has another form. The message says which |
| `not_for_children` | 409 | Say first, in the chat of the Playground, that children use this device |

## Not our day

A status of 500 or more is ours: try again after a moment, and wait longer each time. `no_voice` and `no_ai` (503)
mean that no AI answers right now. The kits come back by themselves.
