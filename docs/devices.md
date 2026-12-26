# Ship devices

The devices that you sell all carry the same key. Each one connects by itself and shows a short code, and whoever adds that code in your app owns it.

## 1. Create a device key

In [the Studio](https://intelligence.chrysty.dev/studio), open **API keys**. Under **Device key** you create the one key
that goes into every device. A new one replaces it for new devices only: those that people have go on.

## 2. Put it in your program

**Python**

```python
@robot.on_unclaimed
def show(code):  # "QZTN-GAX3-2RTZ"; None once somebody has it
    screen.show(code or "")

robot.start(code="YOUR-DEVICE-KEY")
```

**TypeScript**

```ts
robot.onUnclaimed((code) => screen.show(code ?? '')); // null: somebody has it

await robot.start({ code: 'YOUR-DEVICE-KEY' });
```

**C++**

```cpp
robot.onUnclaimed([&](const std::string& code) {
  screen.show(code);  // "" once somebody has it
});

robot.code("YOUR-DEVICE-KEY");
robot.start();
```

**C**

```c
static void show(const char *code, void *data) {
  screen_show(code ? code : "");  // NULL once somebody has it
}

// In main():
chrysty_on_unclaimed(robot, show, NULL);
chrysty_code(robot, "YOUR-DEVICE-KEY", NULL);
chrysty_start(robot);
```

No screen? Let it say the code, draw it as a QR code, or print it on a label. The code can also come from outside of your
program: `CHRYSTY_CODE=… ./robot`.

## 3. Its owner adds it

They type the code in your app, or point their camera at it:

```js
await jarvis.add('QZTN-GAX3-2RTZ', 'Kitchen');
```

From now on it is theirs, with everything they made. A second device of the same person knows it all, too.

You know who bought which one? Then nobody needs a code. Your server gives it to them:

```js
const [first] = await chrysty.units();
await chrysty.give('u_123', first.device);
```

## Its reset button

Somebody sells it, or gives it away. After a reset it is nobody's, and nothing of them stays on it:

| Python | TypeScript | C++ | C |
| --- | --- | --- | --- |
| `robot.reset()` | `await robot.reset()` | `robot.reset()` | `chrysty_reset(robot)` |

They can do the same in your app: `jarvis.giveBack(device.id)`.

## Send a new version

You change your project in the Playground, and try it on your own device. The people who have one get the change when you
send it:

| In the chat you write | Your server says | Who has it then |
| --- | --- | --- |
| "Send this version to a few people" | `chrysty.release('few')` | A few of them |
| "Send it to everybody" | `chrysty.release('all')` | All of them |
| "They had better go back" | `chrysty.release('back')` | Nobody: they have the one before |

What somebody changed themselves stays theirs, like the name and the voice they chose.

## Limits for each user

Write "Never more than $2 a month for each person", or set it in the configuration. Somebody who reaches it hears it from
their device, and nobody else notices. Your server hears of it, too: [`limit`](events.md).
