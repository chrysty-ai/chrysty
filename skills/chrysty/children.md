# A product that children use

A toy, a reading friend, a lamp that tells stories. The builder writes one sentence to the chat of the Studio: **"It is
for children from 5."** (With the `chrysty` MCP: the tool `people`, `children: 5`. What may not be used with children, like
a voice or a model, changes to one that may: tell the builder what the answer names.) From then on, all of this holds for
everybody who has one, with nothing in your code:

| | |
| --- | --- |
| **Which AIs answer** | Only at companies whose terms allow a product for children, and that keep nothing of what they get. Google's Gemini isn't one of them: its terms say no under 18. To look something up, a web search gets the question alone, never who asks. |
| **What a child says** | It is answered, and gone: no sound and no words are kept, and nothing about the child is remembered. |
| **What a child can do** | Talk, play the games that are there, and stop. It can't set anything up, connect an account, buy, or say yes. |
| **How it talks** | In words for that age. It says that it is an AI when they ask, holds nobody back who wants to stop, and has no secret from the parents. |
| **"Somebody hurts me"** | Your people hear of it at once. Nobody at home is told: it could be them. |
| **With no internet** | It doesn't talk, also not with `offline=True`. What it notices and its rules go on. |

Everything else is for the **grown-up**, in writing, in your app: "Every evening at 8, a story about dinosaurs", "Make a
game about animals". It is made for that age, too. Films and music aren't possible yet: no AI that makes them may be used
with children and keeps nothing.

## 1. The grown-up says yes first

Until then, nobody can talk with theirs: a talk is refused with `consent`. Ask them in your app, make sure that it is a
grown-up, and say it from your server:

```js
// With false they take it back, and nobody can talk with it any more.
await chrysty.consent('u_123', true);
```

```python
chrysty.consent("u_123", True)
```

`(await jarvis.me()).product` tells your app where it stands: `{ children: 5, agreed: false }`. In another language:
`PUT /v1/users/{user}/consent` with `{"agrees": true}`.

How sure you must be is written in the law where you sell. In the USA, for a child under 13, the FTC lists the ways that
count. In the EU the age is between 13 and 16, by country.

## 2. Your app is for the grown-up

They set it up, see what was made, and answer what needs a yes. When the child holds the phone or the tablet, that page
gets a token of its own:

```js
app.get('/play-token', yourOwnSignIn, async (req, res) => {
  res.send(await chrysty.token(req.user.id, { child: true }));
});
```

It talks, plays and stops, and no more: all the rest answers `grown_up`. What the child writes there isn't kept either.

## 3. Somebody of yours reads the worries

A child tells its bear that somebody hurts it. The bear stays calm, says that it was good to tell, and that a grown-up
they trust must know. Your server hears it at once, and it stands first in the Logs of the Studio:

```js
// The body as it came, not parsed. The secret is in CHRYSTY_WEBHOOK_SECRET.
app.post('/chrysty', express.raw({ type: '*/*' }), (req, res) => {
  const { type, data } = chrysty.event(req.body, req.headers);
  // "A child says that an uncle hits it."
  if (type === 'worry') wake(yourPeople, data.user, data.words);
  res.sendStatus(200);
});
```

In Python: `event = chrysty.event(request.data, request.headers)`, then `event["type"]` and `event["data"]["words"]`. How
that address is given, and how you try the route: [your own app](app.md), "Messages when your app is closed".

Decide before you sell who reads this, day and night, and whom they call. It is an AI that listens: it can be wrong, and
it can miss one. Never let your server tell the person of that account by itself.

## 4. What stays yours

Chrysty does its part, and doesn't make you ready to sell by itself. Before the first child:

- **Say it in plain words**, on the box and on your site: it is an AI, who made it, what happens with what a child says,
  and how a parent can see and delete everything (`chrysty.forget('u_123')`).
- **USA**: [COPPA](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions), under 13.
  A child's voice is personal information.
- **EU**: the yes of the parents ([GDPR, article 8](https://gdpr-info.eu/art-8-gdpr/)), and people must know that they
  talk with an AI ([AI Act, article 50](https://artificialintelligenceact.eu/article/50/)). For toys, the
  [toy safety regulation](https://single-market-economy.ec.europa.eu/sectors/toys/toy-safety_en).
- **The AI companies** ask you for the same: content that is right for the age, the yes of the parents, and that people
  know it is an AI. Their own words: [Anthropic](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors),
  [OpenAI](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance),
  [Inworld](https://inworld.ai/aup/), [Amazon](https://aws.amazon.com/service-terms/),
  [Microsoft](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct),
  [Groq](https://console.groq.com/docs/legal/services-agreement). We read them on 24 December 2026.
- **A lawyer** looks at it once, where you sell. This page isn't one.

## Never

- Never `consent(…, true)` without a grown-up who said it.
- Never the usual token on the screen of a child.
- Never "it is safe for children" because of this page: it is careful, and an AI still makes mistakes.
