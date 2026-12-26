# Troubleshooting

What you see, why, and what to do. Your program says in the terminal what is wrong, in a line that begins with `chrysty:`.

## It doesn't connect

| What you see | What to do |
| --- | --- |
| It asks for a code, and there is no keyboard | Give it once, from outside: `CHRYSTY_CODE=YOUR-CODE python robot.py` |
| "The code didn't work" | A code works once, for ten minutes. The Studio shows a new one |
| "The device key didn't work" | It was replaced. Make a new one under **API keys**. Devices that have started with the old one go on |
| "Trying again…" | It can't reach Chrysty: no internet, or a network that blocks WebSockets, as some offices do. It goes on trying |
| "This program is new here" | Its project was deleted in the Studio, or its key was ended. It connects anew |
| An `https` line needs OpenSSL (C and C++) | `sudo apt install openssl`, or `brew install openssl`. Windows needs nothing |
| `externally-managed-environment` (Raspberry Pi) | Python wants an environment: [the three lines](boards.md#a-raspberry-pi-or-a-jetson) |
| `No matching distribution found`, while pip installs it | This computer can't have [on-device detection](senses.md): a 32-bit system, a Mac with an Intel chip, or a Python that is very old or very new. All the rest works there: `pip install "chrysty>=1"` |

## It doesn't hear, or nobody hears it

| What you see | What to do |
| --- | --- |
| "Nobody can talk with it yet" | Its program has no microphone or no loudspeaker: write [`hears` and `speaks`](face.md) |
| "This computer has no program for it" | The line says what to install. [All of it](face.md#what-your-computer-needs) |
| "Its microphone gives no sound", or it takes the wrong one | Name the right one: `CHRYSTY_MICROPHONE="USB" python robot.py`. The same with `CHRYSTY_SPEAKER`. On Linux without on-device detection, by its number: `arecord -l` says card 1? Then `plughw:1` |
| It doesn't answer to its name | Press Enter in its terminal. It hears you now? Then give it a name with two or three syllables |
| It says something, then answers itself | It hears its own voice: take `interrupt` out of `hears` |
| Its voice breaks up, on a small chip | It has too little memory: take a board with PSRAM, and switch it on (Tools, PSRAM) |

## It answers, and does nothing

The model chose no function, because no sentence of yours says what the person said. Ask in the chat, "What can you do?",
and look at your [`can`](can.md#write-a-good-sentence):

- "Drive to a room: kitchen, living room or bedroom" works. "Set goal" doesn't.
- Two sentences that say nearly the same? Make one of them.
- *"Show me what happens when I say good night"* plays it step by step, and nothing real moves.

## It does the wrong thing

- **The wrong value.** Your code wants `hot_water`, and gets "hot water": [name the values](can.md#one-of-a-few-values).
- **It asks for a yes, and shouldn't.** It believes that this is risky. Say that it isn't: `risky=False`.
- **It does it without a yes, and should ask**: `risky=True`.
- **A rule never runs.** "Show me my rules" says what starts it. What needs a yes never runs by a rule.

## It stops

| When | Why, and what to do |
| --- | --- |
| In the middle of something long | Each function has 30 seconds. Give it more: [`limit`](can.md#what-takes-long) |
| When the Wi-Fi is weak | On purpose. What moves never goes on alone. A light or a song may: [`moves=False`](stop.md#what-may-go-on) |
| When you start it a second time | One program is one device. The newer one stays, the older one ends |

## Your app

| What you see | What to do |
| --- | --- |
| `bad_token` | It is over after an hour. The kit asks your server for a new one: is your `getToken` still answering? |
| `key_in_app` | Your secret key is in a page or an app. Take it out, delete it under **API keys**, and make a new one |
| `needs_yes` | Ask the person, then send it again with their yes |
| No sound on an iPhone | Call `talk()` from a click. A browser opens no microphone by itself |
| No event at your server | [Look at the last ones](webhooks.md#it-didnt-answer), under **Webhooks** |

[Every error](errors.md), with what it means.

## A small chip

- **Your browser doesn't list it.** Some cables only charge: take one that carries data. An older board needs the driver of
  its plug on your computer, CP210x or CH340. Only Chrome and Edge find boards, and only on a computer.
- **It is found, and doesn't answer.** Hold its button BOOT, press **Try again**, and let go once it is found. Is another
  program using it, like the Serial Monitor of Arduino? Close that first.
- **The lamp stays dark.** Say in the chat "Switch the lamp on": the answer says when a pin can't do that. Some pins belong to
  the chip itself.
- **It connects, and then restarts again and again.** Mostly too little memory: use a board with PSRAM for a camera, and
  keep big buffers out of your sketch.
- **It can't join the Wi-Fi.** Most of these chips speak 2.4 GHz only. A Wi-Fi that asks for a user name, as in some offices
  and schools, doesn't work.
- **It says that a certificate isn't trusted.** The network looks into `https` itself, as some schools and hotels do. Try
  another one, like your phone's.

## Nothing helps?

Write to [support@chrysty.dev](mailto:support@chrysty.dev), with the lines that begin with `chrysty:`. There is no key in
them.
