// The maker's server: it knows who is signed in, and gives the page a token for them.
//   CHRYSTY_KEY=chrysty_sk_… node server.mjs
import { createReadStream, readdirSync } from 'node:fs';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';

import { server } from 'chrysty/server';

const chrysty = server(process.env.CHRYSTY_KEY);
const port = Number(process.env.PORT ?? 4800);

/** Your own sign-in goes here. This one believes what the page says: never do that. */
const signedIn = (url) => url.searchParams.get('user') || null;

/** The kit, as it is: a page with a bundler imports 'chrysty/app' instead. */
const kit = new URL('.', import.meta.resolve('chrysty/app'));
const files = {
  '/': [new URL('index.html', import.meta.url), 'text/html; charset=utf-8'],
  ...Object.fromEntries(readdirSync(fileURLToPath(kit)).filter((name) => name.endsWith('.js')).map((name) => [`/chrysty/${name}`, [new URL(name, kit), 'text/javascript; charset=utf-8']])),
};

createServer(async (request, response) => {
  const url = new URL(request.url, `http://${request.headers.host}`);
  const say = (status, words) => response.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' }).end(words);
  try {
    if (url.pathname === '/token') {
      const user = signedIn(url);
      return user ? say(200, await chrysty.token(user, { language: request.headers['accept-language']?.split(',')[0] })) : say(401, '');
    }
    const [file, type] = files[url.pathname] ?? [];
    if (!file) return say(404, 'There is nothing here.');
    response.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-cache' });
    createReadStream(fileURLToPath(file)).pipe(response);
  } catch (error) {
    console.error(error.message);
    say(502, '');
  }
}).listen(port, () => console.log(`Your app: http://127.0.0.1:${port}`));
