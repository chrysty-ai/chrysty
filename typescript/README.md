# Chrysty in TypeScript and JavaScript

Give powerful AI to the product you already built. Say what it can do and what it reads, and people talk to it.

```ts
import { Product } from 'chrysty';

const robot = new Product('A home robot with wheels');

robot.can('drive', 'Drive to a room: kitchen, living room or bedroom', { room: 'text' }, async ({ room }) => {
  await wheels.goTo(room); // your own code
});

robot.reads('battery', 'Battery left, in %', () => power.level()); // your own code

robot.hears(); // its microphone
robot.speaks(); // its loudspeaker

robot.onStop(() => wheels.stop()); // someone pressed Stop, or the connection was lost

await robot.start();
```

Its first start asks for a code: [the Studio](https://intelligence.chrysty.dev/studio) shows it. (With a Studio on the
same computer, it connects by itself.) Then say "Come and help me cook", and it drives to the kitchen.

Node 22 or newer. Nothing else is installed with it.

- [Every word of `Product`](https://intelligence.chrysty.dev/docs/typescript).
- [Your own app, and your server](https://intelligence.chrysty.dev/docs/app): `chrysty/app` and `chrysty/server`, for the people who buy
  your product. With a TV as its screen, too.

MIT licence. Questions: support@chrysty.dev.
