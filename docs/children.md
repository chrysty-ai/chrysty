# Products for children

A toy, a reading friend, a lamp that tells stories. You write one sentence to the Studio, "It is for children from 5", and all of this holds for everybody who has one.

| | What happens then |
| --- | --- |
| **Which AIs answer** | Only at companies whose terms allow a product for children, and that keep nothing of what they get |
| **What a child says** | It is answered, and gone. No sound and no words are kept |
| **What a child can do** | Talk, play the games that are there, and stop. It can't set anything up, buy, or say yes |
| **How it talks** | In words for that age. It says that it is an AI when they ask, and has no secret from the parents |
| **"Somebody hurts me"** | Your people hear of it at once. Nobody at home is told: it could be them |
| **With no internet** | It doesn't talk, also not with `offline=True`. What it notices and its rules go on |

Everything else is for the grown-up, in writing, in your app: "Every evening at 8, a story about dinosaurs". Films and
music aren't possible yet: no AI that makes them may be used with children and keeps nothing.

## 1. A grown-up says yes first

Until then, nobody can talk with it: a talk is refused with `consent`. Ask them in your app, make sure that it is a
grown-up, and say it from your server:

**Node.js**

```js
await chrysty.consent('u_123', true); // false takes it back
```

**Python**

```python
chrysty.consent("u_123", True)  # False takes it back
```

How sure you must be is written in the law where you sell. In the USA, for a child under 13, the FTC lists the ways that
count. In the EU the age is between 13 and 16, by country.

## 2. A token for the child

Your app is for the grown-up. When the child holds the phone or the tablet, that page gets a token of its own:

**Node.js**

```js
app.get('/play-token', yourOwnSignIn, async (req, res) => {
  res.send(await chrysty.token(req.user.id, { child: true }));
});
```

**Python**

```python
@app.get("/play-token")
def play_token():
    return chrysty.token(current_user.id, child=True)
```

It talks, plays and stops, and no more. All the rest answers `grown_up`.

## 3. Somebody of yours reads the worries

A child tells its bear that somebody hurts it. The bear stays calm, says that it was good to tell, and that a grown-up
they trust must know. Your server hears it at once, and it stands first in your **Logs**, under Reports:

**Node.js**

```js
app.post('/chrysty', express.raw({ type: '*/*' }), (req, res) => {
  const { type, data } = chrysty.event(req.body, req.headers);
  if (type === 'worry') wake(yourPeople, data.user, data.words);
  res.sendStatus(200);
});
```

**Python**

```python
@app.post("/chrysty")
def chrysty_event():
    event = chrysty.event(request.data, request.headers)
    if event["type"] == "worry":
        wake(your_people, event["data"]["user"], event["data"]["words"])
    return ""
```

[Webhooks](webhooks.md) has the rest: how it finds your server, and how to try it on your computer.

> [!WARNING]
> Decide before you sell who reads this, day and night, and whom they call. Never let your server tell the person of that
> account by itself. It is an AI that listens: it can be wrong, and it can miss one.

## 4. What stays yours

Chrysty does its part, and doesn't make you ready to sell by itself. Before the first child:

- **Say it in plain words**, on the box and on your site: it is an AI, who made it, what happens with what a child says,
  and how a parent can delete everything (`chrysty.forget('u_123')`).
- **USA**: [COPPA](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions), under 13.
  A child's voice is personal information.
- **EU**: the yes of the parents ([GDPR, article 8](https://gdpr-info.eu/art-8-gdpr/)), and people must know that they
  talk with an AI ([AI Act, article 50](https://artificialintelligenceact.eu/article/50/)). For toys, the
  [toy safety regulation](https://single-market-economy.ec.europa.eu/sectors/toys/toy-safety_en).
- **The AI companies** ask you for the same:
  [Anthropic](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors),
  [OpenAI](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance),
  [Inworld](https://inworld.ai/aup/), [Amazon](https://aws.amazon.com/service-terms/),
  [Microsoft](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct),
  [Groq](https://console.groq.com/docs/legal/services-agreement). We read them on 24 December 2026.
- **A lawyer** looks at it once, where you sell. This page isn't one.

## Never

- Never `consent(…, true)` without a grown-up who said it.
- Never the usual token on the screen of a child.
- Never "it is safe for children" because of this page. It is careful, and an AI still makes mistakes.
