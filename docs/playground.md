# Playground

Write what you want, in any language. The project changes, the device beside the chat does it, and the code follows.

![The Playground: on the left the chat, on the right a robot in a simulated home, and below it the functions that it called.](images/playground.webp)

| Part | What it is for |
| --- | --- |
| **Chat** | Write what you want. It says what changed, which model it took, and what that costs |
| **Configuration** | The same project as fields: instructions, voice, models, skills, automations, limits |
| **Preview** | The device in its [environment](environments.md), or your own one once it is connected, and each function that it calls |
| **Code** | The program for your own device, with everything that you built, in five languages. Or what to tell [your coding agent](coding-agents.md) |

Press **Talk** to speak with it. Write to it in the chat to change it, or to try something: "Go to the kitchen."

A new project begins with the three models that hear, think and speak, each with its price: click on one to [choose
another](models.md). After each change it tells you what to say to try it: *Say: "Draw a cat on the moon."*

## Name, voice and instructions

| You write | What happens |
| --- | --- |
| "Call it Nora, with a calm voice" | A name, and a voice that fits |
| "It is a Spanish teacher for children of eight" | It teaches: short exercises, kind corrections |
| "It speaks only French" | French, whatever language people speak to it |

## Skills

It talks, it uses [its functions](can.md), and it finds things on the web. For the rest, say it:

| You write | What happens |
| --- | --- |
| "It draws what I describe" | A model for pictures joins, with its price for each picture |
| "Answer questions from this manual: https://…" | It reads the manual, and answers from it |
| "Write my shopping list as a PDF" | It makes files: PDF, Word, Excel, dates for a calendar |
| "Read me my mails in the morning" | You sign in to your mail once, on its own page |
| "What does it do now, and what does that cost?" | The whole list |

What sends, deletes or pays asks first.

> [!NOTE]
> "Take a picture" opens its **camera**: a real photo, and no model makes anything. "Make a picture of a fox" uses the
> **model** that you chose. Under each picture stands which of the two it is.

## Functions and sensors

In the simulator you can give the device more than it has: "It has an arm. Add a function that picks something up." The
new function stands in the code, and you write what your arm does. Once your own device is connected, its program says
what it can do.

Say what is inside, too: "It has an ESP32." **Connect a device** begins with the cable then. And once it is connected:
"The lamp is on pin 5." [More about boards](boards.md#a-small-chip).

## What it does by itself

"Under 18 degrees, heat to 20." "Every Friday at 5, suggest three dinners." "Make a quiz about space, for four players."
[Rules, agents and games](automations.md) come from a sentence, too.

## Memory

| You write | What happens |
| --- | --- |
| "What do you know about me?" | It says it, and you can delete it |
| "Forget what I said about my knee" | Gone |
| "Remember nothing" | It forgets each talk when it ends |

## Limits

| You write | What happens |
| --- | --- |
| "Never more than $2 a month for each person" | It stops at two dollars, and says so |
| "No videos" | It says no to films |
| "It is for children from 5" | [Everything a device for children needs](children.md) |

## Try it, and take it back

- *"Show me what happens when I say good night."* It plays it, step by step. On a real device nothing moves then.
- *"Good night."* On your own connected device this really happens: you said it.
- *"Undo that."* It is as it was before. Under the version, at the top, are all the earlier ones.

> [!TIP]
> Do you work in Claude Code, Codex or Cursor? [Connect it](coding-agents.md), and write the same sentences there.
