# Games on a TV, and phones as the buttons

Somebody writes "A quiz about space, for four players" on their phone. The game opens on the TV and speaks there. The
others point their phones at it, and answer. Nobody wrote that quiz before.

Here the TV is a window on your computer: 1920 x 1080, with the arrow keys, Enter and Escape as its remote. It uses only
what LG and Samsung TVs from 2020 on know.

1. In the Studio, on the page **API keys**: create a **secret key** and a **device key**.
2. `npm install`, then `CHRYSTY_KEY=chrysty_sk_… CHRYSTY_CODE=… npm start`. It prints two addresses. On Windows:
   `$env:CHRYSTY_KEY = "chrysty_sk_…"; $env:CHRYSTY_CODE = "…"; npm start`.
3. Open the one of **the TV**, and press a key once: a browser is silent until then.
4. Open the one of **a phone** in other windows, one for each player.

**With real phones** on the same Wi-Fi: `CHRYSTY_PHONE=1` before the command. Then they point their camera at the TV.

| File | What it is |
| --- | --- |
| [`tv.html`](tv.html) | The page on the TV: the games, who joins, the question, the points |
| [`phone.html`](phone.html) | The page on a phone: a code and a name, then the buttons. For who lives there: a wish |
| [`server.mjs`](server.mjs) | The server of whoever makes the TV: it has the secret key, and lets phones join |

The device key makes the TV a device of its own: it says what was on last, so "a quiz about the film we just watched"
is one about whales.

[How it goes together](../../skills/chrysty/app.md) · [every endpoint](../../skills/chrysty/endpoints.md)
