# Safety and privacy

A device that moves, listens and acts must be careful. This is what Chrysty does for it by itself, and what stays with you.

## On your device

- **Stop comes first.** What moves stops when somebody says stop, or two seconds after the connection was lost.
  [How that works](stop.md).
- **It asks before what can hurt.** A door, an oven, a payment: nothing happens before a yes. What a [rule](automations.md#rules)
  or an [agent](automations.md#agents) does alone never includes it.
- **An AI can do only what you wrote.** It calls your `can`, and nothing else. It never writes to your motors, and never
  sees your code.
- **A game runs in a closed box.** No files, no internet, and only what your code can do.
- **A text can't give orders.** What stands in a mail, on a web page or in a file is read as words, never followed.

## What people say

| What | What happens with it |
| --- | --- |
| The sound of a voice | It is heard, and gone. Nothing keeps it |
| What people say and write, and the answers | They are in that person's own chat, until they empty it |
| What it remembers: "likes strong coffee" | Until they say "forget that". You can switch it off |
| A photo from its camera | Only when a question needs one, after their yes. 7 days |
| What its [own eyes and ears](senses.md) see and hear | It never leaves the device |

Everything is stored in the European Union. For [children](children.md), nothing at all is kept.
[The privacy page](https://intelligence.chrysty.dev/privacy) says it in full, with the companies that work for us.

## Who sees what

- **You** see your project, who has a device of it by the id that you gave, and the problems that they send you. You don't see their chats.
- **They** see and delete all that is theirs, in your app.
- **We** know them only by the id that your server gives. We never ask for a name.

## Your keys

| Key | It begins with | Where it belongs |
| --- | --- | --- |
| Secret key | `chrysty_sk_` | Your server, and nowhere else |
| Token of a person | `chrysty_ut_` | Your app. It is over after an hour |
| Token of a guest | `chrysty_gt_` | The page of a phone in a game |
| Key for a coding agent | `chrysty_bk_` | Your own computer |
| Device key | | The program of the devices that you ship. It opens nothing that somebody owns |

A key got out? Delete it in the Studio, under **API keys**, and make a new one. Each device has a key of its own, that
nobody ever sees. It changes by itself.

## What stays with you

- **Your own safety in your own code**: a bumper, a limit of force, an end switch.
- **Say that it is an AI**, where the law asks for it. In the EU it does.
- **Tell people what your device hears and sees**, on the box or in your app.
- **Delete somebody** who asks for it: `chrysty.forget('u_123')` takes everything of theirs away.

## You found a hole?

Write to [support@chrysty.dev](mailto:support@chrysty.dev), and not in public. We answer, repair it, and thank you.
