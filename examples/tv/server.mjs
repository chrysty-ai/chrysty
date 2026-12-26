// The server of whoever makes the TV. It gives the page on the TV its token, and lets phones join a game.
//   CHRYSTY_KEY=chrysty_sk_… node server.mjs
import { randomUUID } from 'node:crypto';
import { createSocket } from 'node:dgram';
import { createReadStream, readdirSync } from 'node:fs';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';

import { server } from 'chrysty/server';

const chrysty = server(process.env.CHRYSTY_KEY);
const port = Number(process.env.PORT ?? 4801);
/** With CHRYSTY_PHONE=1, phones on the same Wi-Fi come in. Without it, other windows on this computer. */
const wifi = Boolean(process.env.CHRYSTY_PHONE);
const near = () => new Promise((resolve) => { const socket = createSocket('udp4').connect(53, '192.0.2.1', () => { resolve(socket.address().address); socket.close(); }); });
const address = `http://${wifi ? await near() : '127.0.0.1'}:${port}`;

/** Your own sign-in goes here. In this example, whoever has the address of the TV, with this in it, lives there. */
const HOME = process.env.HOME_KEY ?? randomUUID();

const files = { '/': 'tv.html', '/phone': 'phone.html' };
/** The kit, as it is: a page with a bundler imports 'chrysty/app' instead. */
const kit = new URL('.', import.meta.resolve('chrysty/app'));
const parts = readdirSync(fileURLToPath(kit)).filter((name) => name.endsWith('.js'));

async function bodyOf(request) {
  let text = '';
  for await (const piece of request) if ((text += piece).length > 1_000) break;
  return JSON.parse(text);
}

createServer(async (request, response) => {
  const url = new URL(request.url, address);
  const say = (status, words) => response.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' }).end(words);
  const home = url.searchParams.get('with') === HOME;
  try {
    // The TV, and the phone of somebody who lives there.
    if (url.pathname === '/token') return home ? say(200, await chrysty.token('the-living-room', { language: request.headers['accept-language']?.split(',')[0] })) : say(401, 'Open the address that the server of the TV has printed.');
    if (url.pathname === '/tv') return home ? say(200, JSON.stringify({ phones: address, code: process.env.CHRYSTY_CODE, line: process.env.CHRYSTY_LINE })) : say(401, '');
    // Anybody who sees the TV: the code on it, and a name.
    if (url.pathname === '/join' && request.method === 'POST') {
      const { code, name } = await bodyOf(request);
      return say(200, await chrysty.join(String(code), String(name)));
    }
    const page = files[url.pathname];
    const part = parts.find((name) => url.pathname === `/chrysty/${name}`);
    if (!page && !part) return say(404, 'There is nothing here.');
    const file = page ? new URL(page, import.meta.url) : new URL(part, kit);
    response.writeHead(200, { 'Content-Type': page ? 'text/html; charset=utf-8' : 'text/javascript; charset=utf-8', 'Cache-Control': 'no-cache' });
    createReadStream(fileURLToPath(file)).pipe(response);
  } catch (error) {
    // A code that is wrong, a game that is full: the message says it, for people.
    if (!error.status) console.error(error.message);
    say(error.status || 502, error.status ? error.message : 'Try it again in a moment.');
  }
}).listen(port, wifi ? '0.0.0.0' : '127.0.0.1', () => console.log(`The TV:  ${address}/?with=${HOME}\nA phone: ${address}/phone`));
