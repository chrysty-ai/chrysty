// Olive, a kitchen screen with no hardware: its screen is a page on this computer, and it talks through the Studio's page.
//
//     npm install https://intelligence.chrysty.dev/kit/chrysty-1.0.0.tgz
//     node --experimental-strip-types olive.ts      then open http://localhost:8090
//
// Write in the Studio: "Call it Olive. Every Friday at 5 pm, suggest three dinners for four people, with a picture of each
// on your screen." Then: "Do it now, I want to see it." And: "Write the shopping list for the first one on your screen."
import { createServer } from 'node:http';

import { Product } from 'chrysty';

const olive = new Product('A kitchen screen on the wall, for the whole family');
let cards: { title: string; text?: string; picture?: string }[] = [];

olive.can('show', 'Put one more card on its screen: a title; a text, or a list with a line for each; and the address of a picture', { title: 'text', text: 'text?', picture: 'text?' }, (card) => {
  cards = [...cards, card].slice(-6); // your own code: display.draw(…)
}, { moves: false });

olive.can('clear', 'Take every card off its screen, before something new', () => {
  cards = [];
}, { moves: false });

// Its screen. Yours is your own: this page only shows what is on it.
const PAGE = `<!doctype html><meta charset="utf-8"><title>Olive</title>
<style>
  body { margin: 0; min-height: 100vh; font: 20px/1.4 system-ui; background: #20241c; color: #f4f1e6 }
  main { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 24px; padding: 32px }
  article { background: #2f3529; border-radius: 20px; overflow: hidden }
  img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; display: block }
  h2, p { margin: 0; padding: 16px 20px 0 } p { white-space: pre-line; padding-bottom: 20px }
</style><main></main>
<script type="module">
  let before = '';
  setInterval(async () => {
    const now = await (await fetch('/cards')).text().catch(() => before);
    if (now === before) return;
    before = now;
    const cards = JSON.parse(now);
    document.querySelector('main').replaceChildren(...(cards.length ? cards : [{ title: 'Good morning' }]).map(({ title, text = '', picture }) => {
      const card = document.createElement('article');
      if (picture) card.append(Object.assign(new Image(), { src: picture, alt: title }));
      for (const [kind, words] of [['h2', title], ['p', text]]) card.append(Object.assign(document.createElement(kind), { textContent: words }));
      return card;
    }));
  }, 500);
</script>`;
const port = Number(process.env.PORT ?? 8090);
createServer((asked, answer) => {
  const [kind, body] = asked.url === '/cards' ? ['application/json', JSON.stringify(cards)] : ['text/html', PAGE];
  answer.writeHead(200, { 'Content-Type': `${kind}; charset=utf-8` }).end(body);
}).listen(port, '127.0.0.1', () => console.log(`Its screen: http://localhost:${port}`));

await olive.start();
