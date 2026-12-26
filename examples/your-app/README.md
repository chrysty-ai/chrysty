# Your app, as small as it can be

A robot called Jarvis, a server, and a page for its users. The page isn't designed, on purpose: yours will look like
yours. Each part shows one thing your app can do.

1. In the Studio, on the page **API keys**: create a **secret key** and a **device key**.
2. `npm install`, then the server, with the secret key: `CHRYSTY_KEY=chrysty_sk_… node server.mjs`
3. In a second terminal a robot, with the device key: `CHRYSTY_CODE=… node robot.mjs`. It prints the code for its first
   owner.
4. Open http://127.0.0.1:4800, add that code, and write: "Make a game where you turn your light to a colour and I name it."

On Windows: `$env:CHRYSTY_KEY = "chrysty_sk_…"; node server.mjs`, and the same way for the robot.

| File | What it is |
| --- | --- |
| [`robot.mjs`](robot.mjs) | The program on the robot: what it can do, and the device key |
| [`server.mjs`](server.mjs) | Your server: it has the secret key, and gives each user a token of their own |
| [`index.html`](index.html) | The page of a user: add a robot, talk, write, see what was made |

[How it all goes together](../../skills/chrysty/app.md) · [every endpoint](../../skills/chrysty/endpoints.md)
