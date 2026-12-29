# Automations

What your device does by itself: rules, agents and games. Each one comes from a sentence in the chat. You write them for every device of the project, and each user can write their own.

| You write | It becomes | It works |
| --- | --- | --- |
| "Under 18 degrees, heat to 20" | A **rule** | On the device, with no internet too |
| "Every morning at 7, read me the news" | An **agent** | At Chrysty, with any AI it needs |
| "Make a quiz about space, for four players" | A **game** | Out loud, on a phone or on a TV |
| "When someone claps, light up" | A **behaviour** | All the time, until you end it |

## Rules

A rule has two halves: what starts it, and what your code does then.

> Under 20 % battery, drive to the kitchen.

It uses only what you wrote in your code. Something it [reads](reads.md), [tells](tells.md) or
[notices](senses.md) starts it. Something it [can do](can.md) is what runs. So give a `reads` for each measure that a rule
could look at.

- What your code tells starts it each time: a lamp answers each press of its button. What it reads starts it again after
  five seconds at the earliest, because a value goes up and down around its limit.
- What asks for a yes never runs by a rule: nobody is there to say it.
- What moves waits for the connection. Without it, nobody could stop it.

## Agents

An agent does a job in several steps. It can look things up, use an account, write a file, use what your code can do, and
speak to somebody and wait for the answer.

| You write | When it works |
| --- | --- |
| "Every Friday at 5, suggest three dinners, and write the shopping list" | At a time |
| "Every 30 minutes, look through your camera: is the oven still on?" | Again and again |
| "Tell me when this console costs less than 400 euros" | It watches something in the world |
| "When somebody rings, ask who it is and write it to me" | When your device [tells](tells.md) it |

It speaks through your device. When nobody is there, it writes to the chat, and [your app](app.md) can show it.

## Games and behaviours

A game is a small program that an AI writes from your sentence. It plays with what your device has: its voice, its
moves, its lights, a screen.

> Make a game where you turn your light to a colour, and I name it.

- **It is tried first.** The game is played once by itself, before you get it. What doesn't work is repaired.
- **It runs in a closed box.** It can use what your code can do, and nothing else: no files, no internet, no camera
  without a yes.
- **For several people**: "a quiz for four" opens on [a TV](tv.md), and the phones are the buttons. Without a TV, it asks
  for their names out loud.
- **Stop ends it**, like all that moves.

A game costs a few cents once, when it is written. To play it again costs nothing, unless it asks an AI while you play.

## Try one before you keep it

You see how each agent and each game went before you get it: every step, and what it cost. "Make the questions harder"
changes it. "Undo that" takes it back.

A rule waits for something to happen. In the simulator, you say that it does: "Show me what happens when the battery is at
10." The battery falls, and it drives to the kitchen. **Show me** on its card does the same.

## For whom

- **You write it in the Playground**: every device of the project gets it, with [your next version](devices.md#send-a-new-version).
- **Somebody writes it in your app**: it is theirs alone, on all of their devices. You decide whether they may
  [share it](creations.md#let-people-share).
