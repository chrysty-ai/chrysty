# Every endpoint

`jarvis` is `connect(…)` of `chrysty/app`, in your app; `phone` is `guest(…)` of it, for somebody who joined a game; `chrysty` is `server(…)` of `chrysty/server`, on your server ([how they start](app.md)). In any other language, ask `https://intelligence.chrysty.dev` itself (with a key that begins with `chrysty_sk_local_`: `http://127.0.0.1:4747`). For programs, all of this is at `/v1/openapi.json`.

- **From your app**: `Authorization: Bearer <the token of this user>`.
- **From your server**: `Authorization: Bearer <your secret key>`. For one of your users, also `Chrysty-User: <their id>`, URL-encoded: then it may do all that their app may.
- **When it doesn't work**, the answer isn't 200, and says `{"ok": false, "error": "needs_yes", "message": "…"}`: `error` is for your code, `message` says what to do.
- **Its status**: 400 a value is missing or wrong · 401 the token is over, or the key is wrong · 402 a limit of money is reached · 403 this one may not · 404 there is no such thing · 409 not now, or a yes is needed first · 429 too often · 502 your own function failed · 503 no AI answers right now. [Each error by its name](https://intelligence.chrysty.dev/docs/api/errors.md).

## Start

### POST /v1/tokens

A token for one of your users, for your app. Your server asks for it once it knows who they are. The first time, this makes their own copy of the product. In the server kits, `token` gives you the token itself. *Your server only.*

```js
await chrysty.token('u_123', { language: 'fr', zone: 'Europe/Paris' })
```

- `user` (text): Their id on your server. Chrysty never asks who they are.
- `language` (text, may be left out): Theirs, like "fr": it says hello in it.
- `zone` (text, may be left out): Where they live, like "Europe/Paris": 7 o'clock is 7 o'clock there.
- `child` (yes/no, may be left out): It is for their child, in your app: it talks and plays, and can set up, change, buy or say yes to nothing ([children](children.md)).
- `seconds` (number, may be left out): How long it is good: 3600 (an hour), 86400 at most.

Gives `{"token":"chrysty_ut_…","expires_at":"2026-12-24T19:03:11.000Z"}`

### GET /v1/me

Everything your app shows first, in one answer: the product as this person has it, their devices, what it can do, what they made, what waits for their yes.

```js
await jarvis.me()
```

Gives `{"user":"u_123","product":{"name":"Jarvis","about":"a small home robot","children":null,"agreed":true},"devices":[{"id":"6f1c…","name":"Kitchen","about":"a small home robot","online":true,"moving":false,"readings":{"battery":82}}],"can":[{"name":"dance","about":"Dance for a while","takes":{"seconds":"number"},"asks":false},{"name":"light","about":"Turn your light to a colour","takes":{"colour":["red","green","blue"]},"asks":false}],"has":[{"key":"voice","what":"Voice","value":"Gentle"}],"creations":[{"key":"app:emotions","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel. Five rounds.","mine":true,"by_itself":false,"on":false,"shared":null}],"questions":[{"id":"0b7e…","text":"Shall I send \"Dinner on Friday\" to anna@example.com?","about":"Send an email","with":{"to":"anna@example.com","subject":"Dinner on Friday"},"always":true,"status":"open","result":"","until":"2026-12-31T18:03:11.000Z"}],"accounts":[{"id":"94ab…","app":"gmail","name":"Gmail (a•••@gmail.com)","status":"on"}],"sharing":false,"remembers":true}`

## Talk and chat

### POST /v1/chat

They write, it answers, and really does it: "dance", "what's in my mails?", "every morning at 7, wake me with a joke", "make a game where you make a face and I guess". This one endpoint is enough for a whole app.

```js
await jarvis.chat('Wake me at 7 with a joke', { onText: (text) => show(text) })
```

- `words` (text): What they wrote.
- `device` (text, may be left out): Which of their devices, when they mean one. Without it: the one they used last.
- `stream` (yes/no, may be left out): Tell it as it goes. Each line of the answer is one JSON: `{"type": "text"}`, `{"type": "did"}`, `{"type": "working"}`, and at the end `{"type": "done", "message": {…}}`.

Gives `{"message":{"id":812,"from":"product","text":"Done! I wake you at 7 with a joke, every morning.","at":"2026-12-24T18:03:11.000Z","changed":[{"what":"Agent","value":"Morning joke","note":"every day at 07:00"}],"undo":14}}`

### GET /v1/messages

What was written, said out loud, and done by itself: the newest last.

```js
await jarvis.messages()
```

- `before` (number, may be left out): Only older ones than this message id.

Gives `{"messages":[{"id":811,"from":"user","text":"Every morning at 7, wake me with a joke","at":"2026-12-24T18:03:02.000Z"},{"id":812,"from":"product","text":"Done! I wake you at 7 with a joke, every morning.","at":"2026-12-24T18:03:11.000Z","changed":[{"what":"Agent","value":"Morning joke","note":"every day at 07:00"}],"undo":14}]}`

### DELETE /v1/messages

Empties the chat. What it remembers of them stays: `forget` is for that.

```js
await jarvis.clear()
```

### POST /v1/undo

Takes the last change back; or, with the `undo` of a message, everything since then.

```js
await jarvis.undo()
```

- `to` (number, may be left out): The `undo` of a message.

Gives `{"message":{"id":812,"from":"product","text":"","at":"2026-12-24T18:03:11.000Z","changed":[{"what":"Agent","value":"Morning joke","gone":true}],"undo":14}}`

### POST /v1/talk

They talk with it out loud, through the phone or the computer. Open `sound` as a WebSocket within 15 seconds: your microphone goes in, its voice comes out (the kit does this for you). With `start`, one of their games begins with it.

```js
const talk = await jarvis.talk({ onWords: (from, text) => line(from, text) })
```

- `language` (text, may be left out): Theirs, like "fr".
- `device` (text, may be left out): Which of their devices. Without it: the one they used last.
- `start` (text, may be left out): The key of a game or an app: "app:emotions".

Gives `{"talk":"5a90…","sound":"wss://intelligence.chrysty.dev/v1/talks/5a90…/sound"}`

### DELETE /v1/talks/{id}

Hangs up.

```js
talk.end()
```

## Devices

### GET /v1/devices

Their devices, and what each one reads now.

```js
await jarvis.devices()
```

Gives `{"devices":[{"id":"6f1c…","name":"Kitchen","about":"a small home robot","online":true,"moving":false,"readings":{"battery":82}}]}`

### POST /v1/devices

Adds a device they have, with the code on its sticker or its screen. From now on it is theirs, and everything they made works on it.

```js
await jarvis.add('QZTN-GAX3-2RTZ', 'Kitchen')
```

- `code` (text): The code of the device, with or without its dashes.
- `name` (text, may be left out): What they call it: "Kitchen".

Gives `{"device":{"id":"6f1c…","name":"Kitchen","about":"a small home robot","online":true,"moving":false,"readings":{"battery":82}}}`

### POST /v1/devices/{id}

Gives one of their devices a name of its own.

```js
await jarvis.rename(device.id, 'Kitchen')
```

- `name` (text): "Kitchen"

Gives `{"device":{"id":"6f1c…","name":"Kitchen","about":"a small home robot","online":true,"moving":false,"readings":{"battery":82}}}`

### DELETE /v1/devices/{id}

Gives a device back: before they sell it or pass it on. It waits for its next owner with its code, and takes nothing of theirs with it.

```js
await jarvis.giveBack(device.id)
```

### POST /v1/do

Runs one of its functions at once, with no AI: for a button of your app that a person presses ("Dance", "Come here"). One that needs a yes is refused with needs_yes: ask them, then send it again with yes.

```js
await jarvis.do('dance', { seconds: 10 })
```

- `name` (text): The name of the function, as `GET /v1/me` gives it in `can`.
- `args` (object, may be left out): What it takes: `{"room": "kitchen"}`.
- `yes` (yes/no, may be left out): They were asked just now, and said yes.
- `device` (text, may be left out): Which of their devices. Without it: the one they used last.

Gives `{"done":true,"result":"The coffee is ready."}`

### POST /v1/stop

Stops everything that moves, at once, and every game and behaviour that is on. Put it where a thumb finds it.

```js
await jarvis.stop()
```

- `device` (text, may be left out): Only this one. Without it: all of theirs.

## What they make

### GET /v1/creations

Its games and apps, its agents, its rules, and what its own senses notice. `mine`: this person made it or changed it. All of it is theirs alone, and on all of their devices. They make new ones with their words: `POST /v1/chat`.

```js
await jarvis.creations()
```

Gives `{"creations":[{"key":"app:emotions","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel. Five rounds.","mine":true,"by_itself":false,"on":false,"shared":null}]}`

### POST /v1/creations/{key}/start

Starts it now. A game or an app plays in your app: what it says and asks comes on the live line as `play`, and in `GET /v1/creations` as `asks`. To play it out loud: `POST /v1/talk`, with `start`.

```js
await jarvis.start('app:emotions')
```

- `device` (text, may be left out): On which of their devices.

Gives `{"creation":{"key":"app:emotions","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel. Five rounds.","mine":true,"by_itself":false,"on":true,"shared":null,"asks":{"question":"How do I feel now?","options":["happy","sad","angry"]}}}`

### POST /v1/creations/{key}/stop

Ends a game or an app that is on.

```js
await jarvis.end('app:emotions')
```

Gives `{"creation":{"key":"app:emotions","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel. Five rounds.","mine":true,"by_itself":false,"on":false,"shared":null}}`

### POST /v1/creations/{key}/answer

What they answered to a game or an app that has asked something: a button they pressed, or words of their own.

```js
await jarvis.say('app:emotions', 'happy')
```

- `words` (text): Their answer.

### DELETE /v1/creations/{key}

Takes it away. `undo` brings it back.

```js
await jarvis.remove('app:emotions')
```

Gives `{"message":{"id":812,"from":"product","text":"","at":"2026-12-24T18:03:11.000Z","changed":[{"what":"Agent","value":"Morning joke","note":"every day at 07:00"}],"undo":14}}`

### POST /v1/creations/{key}/share

Offers it to the others who have the same product, when you allow sharing. Nothing about the person stays in it: they get a question that shows exactly what others will see, and it is shared after their yes: `POST /v1/questions/{id}`.

```js
await jarvis.share('app:emotions')
```

Gives `{"question":{"id":"0b7e…","text":"Shall I share \"Emotions\" with everybody who has a Jarvis?","about":"Send an email","with":{"to":"anna@example.com","subject":"Dinner on Friday"},"always":false,"status":"open","result":"","until":"2026-12-31T18:03:11.000Z"}}`

### DELETE /v1/creations/{key}/share

Takes it back from the others. Who has added it keeps their own copy.

```js
await jarvis.unshare('app:emotions')
```

### GET /v1/shared

What the others who have the same product share: the most used first. Empty while you don't allow sharing.

```js
await jarvis.shared()
```

Gives `{"sharing":true,"creations":[{"id":"77d0…","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel.","added":41}]}`

### POST /v1/shared/{id}/add

Adds one to theirs: a copy of their own.

```js
await jarvis.take(shared.id)
```

Gives `{"creation":{"key":"app:emotions","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel. Five rounds.","mine":true,"by_itself":false,"on":false,"shared":null}}`

## Games on a TV

### POST /v1/creations/{key}/begin

All who play are there: a game of several begins. For a button on the TV; a phone in the game has it too (`phone.begin()`). Without it, the game begins when nobody more can join, or after three minutes.

```js
await jarvis.begin('app:quiz')
```

### POST /v1/players

Somebody joins a game that is on a TV, with the code that stands there, and a name. Your server gives their phone this token: it is good for their seat in this one game, and for nothing else of your product. They need no account. In the server kits, `join` gives you the token itself. *Your server only.*

```js
await chrysty.join('KXWQT', 'Anna')
```

- `code` (text): The five letters on the TV: `play.code`.
- `name` (text): What they want to be called. Who comes second with the same name is "Anna 2".

Gives `{"token":"chrysty_gt_…","name":"Anna"}`

### POST /v1/player/answer

The button they pressed on their phone, or their own words. It counts once. *With the token of that phone.*

```js
await phone.answer('Jupiter')
```

- `words` (text): One of `play.options`, as it is written there; or their own words, when there are none.

### POST /v1/player/begin

"We are all here": the game begins. *With the token of that phone.*

```js
await phone.begin()
```

## Accounts and questions

### GET /v1/accounts

The accounts this person has connected: their mail, their calendar. `status` is "again" when they must sign in once more.

```js
await jarvis.accounts()
```

Gives `{"accounts":[{"id":"94ab…","app":"gmail","name":"Gmail (a•••@gmail.com)","status":"on"}]}`

### GET /v1/accounts/apps

Which apps can be connected, out of about a thousand.

```js
await jarvis.apps('mail')
```

- `words` (text, may be left out): What they look for: "mail".

Gives `{"apps":[{"app":"gmail","name":"Gmail","about":"Google's mail"}]}`

### POST /v1/accounts

Connects an account. Open `url` in the phone's own browser (never inside your app's window: Google refuses that). After the sign-in it goes to your `return_to`, with `?account=…&code=…` added: send both to `POST /v1/accounts/{id}`. Without `return_to`, the page shows the code, and they type it in your app.

```js
const { url } = await jarvis.signIn('gmail', 'jarvis://signed-in')
```

- `app` (text): Its name, or `app` from `GET /v1/accounts/apps`.
- `return_to` (text, may be left out): Where the browser goes afterwards: a link that opens your app ("jarvis://connected"), or a page of yours.

Gives `{"account":{"id":"94ab…","app":"gmail","name":"Gmail (a•••@gmail.com)","status":"waiting"},"url":"https://…"}`

### POST /v1/accounts/{id}

The last step: the code of the sign-in, from your app. It proves that the person who signed in is the one who holds the phone.

```js
await jarvis.signedIn(account, code)
```

- `code` (text): The six digits.

Gives `{"account":{"id":"94ab…","app":"gmail","name":"Gmail (a•••@gmail.com)","status":"on"}}`

### DELETE /v1/accounts/{id}

Disconnects an account, and deletes its sign-in.

```js
await jarvis.signOut(account.id)
```

### GET /v1/questions

What it wants to do and must not do alone: send a mail, delete something, open the door. Show `with`, so they see all that goes out.

```js
await jarvis.questions()
```

Gives `{"questions":[{"id":"0b7e…","text":"Shall I send \"Dinner on Friday\" to anna@example.com?","about":"Send an email","with":{"to":"anna@example.com","subject":"Dinner on Friday"},"always":true,"status":"open","result":"","until":"2026-12-31T18:03:11.000Z"}]}`

### POST /v1/questions/{id}

Their answer. After a yes, exactly what was shown is done, and `result` says how it went. "always" (only when `always` is true): from now on without asking.

```js
await jarvis.answer(question.id, 'yes')
```

- `answer` (text): "yes", "no" or "always"

Gives `{"question":{"id":"0b7e…","text":"Shall I send \"Dinner on Friday\" to anna@example.com?","about":"Send an email","with":{"to":"anna@example.com","subject":"Dinner on Friday"},"always":true,"status":"yes","result":"Done: Send an email.","until":"2026-12-31T18:03:11.000Z"}}`

### GET /v1/allowed

What it no longer asks for: its camera, after their first yes; something in an account, after "always".

```js
await jarvis.allowed()
```

Gives `{"allowed":[{"what":"camera","name":"Its camera"}]}`

### DELETE /v1/allowed/{what}

They take that yes back: it asks again the next time. Without its camera, it also stops what it noticed with it.

```js
await jarvis.askAgain('camera')
```

Gives `{"allowed":[]}`

## Settings

### GET /v1/memory

What it remembers about this person.

```js
await jarvis.memory()
```

Gives `{"memory":[{"topic":"daughter","fact":"Their daughter is called Mia."}]}`

### DELETE /v1/memory

Forgets everything about them.

```js
await jarvis.forget()
```

Gives `{"forgot":7}`

### DELETE /v1/memory/{topic}

Forgets one thing.

```js
await jarvis.forget('daughter')
```

Gives `{"forgot":1}`

### GET /v1/choices

Other voices, or other AI models and services for something it has. `sample`: hear the voice.

```js
await jarvis.choices('voice', 'warm')
```

- `what` (text): The `key` of a line of `has`: "voice", "ability:pictures".
- `words` (text, may be left out): Only those with these words.

Gives `{"title":"Voice","choices":[{"id":"Sulafat","name":"Warm","about":"friendly, close, higher","chosen":false,"sample":"https://intelligence.chrysty.dev/v1/voice?voice=Sulafat"}]}`

### POST /v1/choose

Takes one of them.

```js
await jarvis.choose('voice', 'Sulafat')
```

- `what` (text): "voice"
- `choice` (text): The `id` of the choice.

Gives `{"message":{"id":812,"from":"product","text":"","at":"2026-12-24T18:03:11.000Z","changed":[{"what":"Agent","value":"Morning joke","note":"every day at 07:00"}],"undo":14}}`

### GET /v1/voice

How a voice sounds: a short WAV.

```js
await jarvis.sample('Sulafat')
```

- `voice` (text): Its `id`.

Gives the sound itself: `audio/wav`.

### GET /v1/problems

The problems this person told you about, and your answers.

```js
await jarvis.problems()
```

Gives `{"problems":[{"id":"c3f9…","words":"It stops in the hall","device":"6f1c…","photo":null,"at":"2026-12-24T18:03:11.000Z","answer":"","closed":false}]}`

### POST /v1/problems

Something is wrong with their device: it comes to you with their words, a photo when they add one, and what the device reads at that moment.

```js
await jarvis.report('It stops in the hall', { photo })
```

- `words` (text): What is wrong.
- `photo` (text, may be left out): A JPEG or PNG, as base64 or as a data address.
- `device` (text, may be left out): Which of their devices.

Gives `{"problem":{"id":"c3f9…","words":"It stops in the hall","device":"6f1c…","photo":null,"at":"2026-12-24T18:03:11.000Z","answer":"","closed":false}}`

## Your server

### GET /v1/product

Your project: which version your users have, and how many of them there are. *Your server only.*

```js
await chrysty.product()
```

Gives `{"name":"Jarvis","version":14,"sent":12,"users":240,"devices":251,"online":180,"trying":3,"behind":237,"sharing":"no"}`

### GET /v1/users

Your users, the newest first: how many devices each one has, and what they cost this month. What they write, make and connect is theirs, and not here. *Your server only.*

```js
await chrysty.users()
```

Gives `{"users":[{"user":"u_123","since":"2026-12-01T09:12:00.000Z","seen_at":"2026-12-24T18:03:11.000Z","devices":1,"online":1,"usd_this_month":0.42,"newest":true}]}`

### DELETE /v1/users/{user}

Forgets a user entirely: what they made, wrote and connected. Their devices wait for a next owner. *Your server only.*

```js
await chrysty.forget('u_123')
```

### PUT /v1/users/{user}/consent

For a product that children use: this user, a grown-up, has agreed that it talks with their child. How you make sure of that is yours ([children](children.md)). Before it, nobody can talk with theirs. `false` takes it back, and a talk that is going on is over at once. *Your server only.*

```js
await chrysty.consent('u_123', true)
```

- `agrees` (yes/no): They agree, or no longer.

Gives `{"agreed":true}`

### DELETE /v1/users/{user}/tokens

Signs a user out everywhere: every token made before now opens nothing any more. *Your server only.*

```js
await chrysty.signOut('u_123')
```

### POST /v1/users/{user}/devices

Gives a user a device without its code: when your app met it another way (over Bluetooth), or you sold it with its owner known. `device` is its id, from `GET /v1/units`. *Your server only.*

```js
await chrysty.give('u_123', unit.device)
```

- `device` (text): Its id.
- `name` (text, may be left out): What they call it.

Gives `{"device":{"id":"6f1c…","name":"Kitchen","about":"a small home robot","online":true,"moving":false,"readings":{"battery":82}}}`

### GET /v1/units

Every device that was started with your device key: whose it is, and whether it is connected. *Your server only.*

```js
await chrysty.units()
```

Gives `{"units":[{"device":"6f1c…","about":"a small home robot","kit":"python/1.0.0","made_at":"2026-12-01T09:12:00.000Z","user":"u_123","name":"Kitchen","online":true,"seen_at":"2026-12-24T18:03:11.000Z"}]}`

### POST /v1/device-key

A new device key: the one that every device you sell starts with. The one before makes no new devices any more; those that were made stay. *Your server only.*

```js
await chrysty.deviceKey()
```

Gives `{"key":"QZTNG-AX32R-TZ8KM-4WPLE","line":"http://127.0.0.1:4748"}`

### POST /v1/release

Sends the project as it is now in the Studio to your users: to a few first, then to all, or back to the one before. What each user changed stays theirs. *Your server only.*

```js
await chrysty.release('few', { most: 5 })
```

- `to` (text): "few", "all" or "back"
- `users` (list, may be left out): With few: these ones.
- `most` (number, may be left out): With few: how many (3). Never everybody: at least one user keeps what they have.

Gives `{"version":14,"now":3,"users":240}`

### GET /v1/reviews

What users want to share, for you to look at first (sharing: "looked"). *Your server only.*

```js
await chrysty.reviews()
```

- `status` (text, may be left out): "waiting" (what you get without it), "open" or "refused"

Gives `{"creations":[{"id":"77d0…","kind":"app","name":"Emotions","about":"I make a face, and you tell me how I feel.","added":41,"status":"waiting","code":"// I make a face…"}]}`

### POST /v1/reviews/{id}

Opens it to everybody, or refuses it (also later). *Your server only.*

```js
await chrysty.review(shared.id, true)
```

- `allow` (yes/no): Yes: everybody who has one can add it.
- `why` (text, may be left out): For whoever made it.

### GET /v1/reports

The problems of all your users, the open ones first. `worry`: a child said that it may need help, and nobody in its home was told: your people read it, and decide who must know. *Your server only.*

```js
await chrysty.reports()
```

Gives `{"problems":[{"id":"c3f9…","words":"It stops in the hall","device":"6f1c…","photo":null,"at":"2026-12-24T18:03:11.000Z","answer":"","closed":false,"user":"u_123","about":{"connected":true,"kit":"python/1.0.0","readings":{"battery":12}}}]}`

### POST /v1/reports/{id}

Answers a problem, or closes it. They see your answer in your app. *Your server only.*

```js
await chrysty.reply(report.id, 'The next version drives better in halls.')
```

- `answer` (text, may be left out): For them.
- `closed` (yes/no, may be left out): It is solved.

### PUT /v1/webhook

Where we tell your server what happens: it has a question for somebody, a device was added, a problem came in. For a message on their phone, too. Each one is signed (standardwebhooks.com): keep `secret`, it is shown this once. *Your server only.*

```js
const secret = await chrysty.listen('https://jarvis.example/chrysty')
```

- `url` (text): https://…

Gives `{"url":"https://jarvis.example/chrysty","secret":"whsec_…"}`

### GET /v1/webhook

The address, and how the last calls went. *Your server only.*

```js
await chrysty.webhook()
```

Gives `{"url":"https://jarvis.example/chrysty","last":[{"type":"message","at":"2026-12-24T18:03:11.000Z","answer":"200"}]}`

### DELETE /v1/webhook

Tells your server nothing any more. *Your server only.*

```js
await chrysty.deaf()
```

## What happens, as it happens

```js
const deaf = jarvis.on('message', ({ message }) => show(message));
```

The kit keeps one WebSocket open, `/v1/live`, with the subprotocols `chrysty` and the token. It closes with 4401 when the token is over: open it again with a new one. Each line of it is one of these:

- `{"type": "message", "message": {…}}`: it wrote, or did something by itself: an agent, a rule. Also what they wrote on another phone.
- `{"type": "now", "device": "6f1c…", "online": true, "moving": false, "readings": {"battery": 82}}`: how a device is, whenever something about it is new, once a second at most.
- `{"type": "question", "question": {…}}`: something waits for a yes, or was answered.
- `{"type": "calls", "name": "Morning joke", "talk": "5a90…", "sound": "ws://…"}`: it wants to talk now. `jarvis.talk({ call })` answers. It calls only an app that has said `{"type": "calls", "on": true}` on this line (the kit does, once you listen for `calls`); else it writes what it wanted to say.
- `{"type": "play", "key": "app:emotions", "name": "Emotions", "what": "ask", "text": "How do I feel?", "options": ["happy", "sad"], "players": []}`: a game. It is whole each time, so draw what stands in it; a page that opens in the middle gets it at once. `what` says what is new: `on`, `say`, `ask`, `players` or `off`. `seconds`: how long there still is for an answer.
- `{"type": "account", "account": {…}}`, `{"type": "rule", "words": "…", "ok": true}`, `{"type": "learned", "facts": [{"topic": "…", "fact": "…"}], "forgot": []}`, `{"type": "problem", "id": "…"}`, `{"type": "working", "on": "app"}` (it writes a game; `agent`: it tries out an agent; `try`: it tries something), `{"type": "changed"}`: ask `/v1/me` again.

### Games on a TV

A page that shows games says `{"type": "screen", "on": true}` on this line (`jarvis.screen(…)` does it). From then on they open there, and `play` has more:

- `sound`: its voice, to play: an address of `audio/wav`, that comes while it is made. Empty: stop it, they have all answered.
- `code`: others can join now, with these five letters.
- `players`: `[{"name": "Anna", "points": 2, "here": true, "asked": true, "answered": true}]`. `asked`: the game waits for them; `answered`: they have; `here`: their phone is connected.

The phone of somebody who joined opens the same line with its own token. It hears only `play`, of its game, and nothing else. It is closed with 4404 when the game is over.

## What your server hears

For a message on their phone when your app is closed. Your address gets a POST for each: `{"type": "message", "timestamp": "2026-12-24T18:03:11.000Z", "data": {"user": "u_123", …}}`. Answer with 200 within a few seconds; without it, it comes again later.

```js
app.post('/chrysty', express.raw({ type: '*/*' }), (req, res) => {
  // It throws when this isn't from Chrysty.
  const { type, data } = chrysty.event(req.body, req.headers);
  if (type === 'message') push(data.user, data.text);
  res.sendStatus(200);
});
```

`message` · `question` (something waits for their yes) · `device.added` · `device.removed` · `account` (connected, or to be connected again) · `limit` (the most for a month is reached) · `problem` (they told you about one) · `worry` (a child said that it may need help: [children](children.md)) · `shared` (someone wants to share what they made).

One is about you, and has no `user`: `money`, `{"left_usd": 2, "rests": false}`. Your credit comes to its end; with `rests: true` your devices use no AI until you add some in the Studio.

It is signed as [Standard Webhooks](https://www.standardwebhooks.com) says, so any of its libraries can check it: `webhook-id`, `webhook-timestamp`, `webhook-signature`, with your secret `whsec_…`.

## The sound of a talk

In a browser, and in a web view, `jarvis.talk()` does all of this. In a phone app with its own microphone, open the address that `POST /v1/talk` gave, within 15 seconds:

- **You send** the microphone: 16-bit PCM, one channel, 16,000 a second, little-endian, in pieces of 20 to 100 ms. Its echo must be taken out: every phone can do that. To stop: `{"t": "bye"}`.
- **You get** its voice, in pieces: 8 bytes first, the number of the sentence and the samples a second (two little-endian 32-bit numbers), then 16-bit PCM. And in text: `{"t": "ready"}` · `{"t": "words", "id": 3, "text": "…"}` (what it says in sentence 3) · `{"t": "you", "text": "…"}` (what it heard) · `{"t": "end", "id": 3}` (that was all of 3) · `{"t": "hold"}` (they began to speak: wait) · `{"t": "on"}` (go on) · `{"t": "cut"}` (they mean it: throw away what is left) · `{"t": "over"}`.
- **While you play**, say how far they have heard it, from 0 to 1, a few times a second: `{"t": "at", "id": 3, "part": 0.4}`. So it knows what they didn't hear when they cut in.
