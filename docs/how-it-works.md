# How it works

You build one project. The chat changes it, the code has it, and your device runs it.

![Your device, with your code and the kit in it, has one line to Chrysty. Chrysty has your project: its voice, its models, its agents and apps, its memory. You change it in the Playground, and the people who have your device use it in your own app.](images/how-it-works.svg)

## Chat, code and device

You write to the chat: "It can make pictures, and it shows them." This is what happens then:

| Where | What changes |
| --- | --- |
| **Chat** | It takes a model for pictures, and says which one and what a picture costs |
| **Configuration** | The skill **Pictures** stands there, with its model. You can choose another |
| **Preview** | Say "Draw a fox". The simulated device shows a fox |
| **Code** | The program names the new skill, and has a new function: `show(picture)` |
| **Your device** | It has the skill at once. Its screen is yours: your `show` puts the picture there |

So a change in the chat is a change of the project, and every device of the project gets it by itself. You upload
something only when your device must do something new with its own body, like `show`.

## What is in your program, and what comes with the project

| In your program | With the project |
| --- | --- |
| Its [functions](can.md): `drive`, `open_door`, `show` | Its name, its voice, its instructions |
| Its [microphone, its loudspeaker and its face](face.md) | The [models](models.md) that hear, think, speak, draw |
| Its [sensors](reads.md), its [camera](sees.md), its [events](tells.md) | Its [rules, agents and games](automations.md) |
| What [stops](stop.md) it | What it remembers, and its limits |

A model never sees your code. It sees only the sentences of your functions and sensors, so write them with care.

## When somebody speaks

1. Somebody says "Nora", and then "Come and help me cook". The microphone of your device sends the second one.
2. One model hears it, and another one thinks. It reads your sentences, and chooses `drive(room="kitchen")`.
3. Your own function runs, on your device.
4. Meanwhile it answers through its loudspeaker, in the voice that you chose: "On my way. What are we making?"

It has no microphone? Then people talk with it in [your app](app.md), and the rest is the same.

## What runs where

| On your device | At Chrysty |
| --- | --- |
| Your code, as it always was | Hearing, thinking and speaking |
| [Stop](stop.md) | [Agents](automations.md#agents), games, and the files they make |
| [Rules](automations.md#rules) | What it remembers of somebody, and their accounts |
| [On-device detection](senses.md) | The Studio, and the endpoints for [your app](app.md) |

**The Wi-Fi is off?** Your code, its rules, Stop, and what it detects go on. What moves stops first, and waits for the
connection. A device with a computer in it can also [go on talking](senses.md#with-no-internet).

## Words

| Word | What it is |
| --- | --- |
| **Project** | What you build. In your code it is a `Product` |
| **Device** | One robot or machine that runs a project: yours on the table, or one that somebody bought |
| **User** | Somebody who has a device. We know only the id that you give us |
| **Studio** | The website where your projects are: Playground, devices, logs, usage, keys |
| **Kit** | The few files of ours in your program. Open source |
| **Skill** | What a model or a service adds: pictures, films, files, the weather |
| **Automation** | What it does by itself: a rule, an agent, a game |

## Each change is a version

Your own device has each change at once. Devices that people bought get a new version when you send it: to a few first,
then to all, or [back to the one before](devices.md#send-a-new-version).
