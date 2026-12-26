# Functions

Write `can` for each thing that people may ask your device to do. When somebody asks for it, in any words and any language, your function runs.

## The first one

It has a sentence, and a function of yours:

```python
@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)  # your own code
```

```ts
robot.can('drive', 'Drive to a room: kitchen, living room or bedroom',
  { room: 'text' }, async ({ room }) => {
    await wheels.goTo(room); // your own code
  });
```

```cpp
robot.can("drive", "Drive to a room: kitchen, living room or bedroom", {"room"},
          [&](chrysty::Call& call) {
  wheels.goTo(call.text("room"));  // your own code
});
```

```c
static void drive(ChrystyCall *call, void *data) {
  wheels_go_to(chrysty_text(call, "room"));  // your own code
}

// In main():
chrysty_can(robot, "drive", "Drive to a room: kitchen, living room or bedroom",
            "room", drive, NULL);
```

> Come and help me cook.

The AI reads your sentence, sees that a kitchen is one of the rooms, and calls `drive("kitchen")`.

## Write a good sentence

The sentence is all that the AI knows. Say it as you would to a new colleague:

| Instead of | Write | Because |
| --- | --- | --- |
| "Set goal" | "Drive to a room: kitchen, living room or bedroom" | It names what people say, and the values |
| "Motor left, speed" | "Go forward a little" | A wish, not a motor |
| "Function 3" | "Make a coffee: espresso or latte, small or large" | A person would ask for a coffee |

Five to fifteen are enough for most devices.

## Numbers, and what may be left out

```python
@robot.can("Set your light: how bright, from 0 to 100", moves=False)
def light(brightness: int, colour: str = "white"):
    lamp.set(brightness, colour)
```

```ts
robot.can('light', 'Set your light: how bright, from 0 to 100',
  { brightness: 'number', colour: 'text?' },
  ({ brightness, colour = 'white' }) => lamp.set(brightness, colour),
  { moves: false });
```

```cpp
robot.can("light", "Set your light: how bright, from 0 to 100",
          {"brightness:number", "colour:text?"}, [&](chrysty::Call& call) {
  std::string colour = call.given("colour") ? call.text("colour") : "white";
  lamp.set(call.number("brightness"), colour);
}).moves(false);
```

```c
static void light(ChrystyCall *call, void *data) {
  lamp_set(chrysty_number(call, "brightness", 0),
           chrysty_given(call, "colour") ? chrysty_text(call, "colour") : "white");
}

// In main():
chrysty_can(robot, "light", "Set your light: how bright, from 0 to 100",
            "brightness:number, colour:text?", light, NULL);
chrysty_moves(robot, "light", 0);
```

> A bit darker, and red.

The kinds are text, number and yes/no. What isn't said may be left out when it has a default, or a `?`.

`moves` is no here, because a light may stay on when the connection is lost. [More about that](stop.md).

## One of a few values

Your code knows only `espresso`, `latte` and `hot_water`? Name them, and it never gets another one:

```python
from typing import Literal

@robot.can("Make a drink")
def make(drink: Literal["espresso", "latte", "hot_water"]):
    machine.brew(drink)
```

```ts
robot.can('make', 'Make a drink',
  { drink: ['espresso', 'latte', 'hot_water'] },
  ({ drink }) => machine.brew(drink));
```

```cpp
robot.can("make", "Make a drink", {"drink:espresso|latte|hot_water"},
          [&](chrysty::Call& call) {
  machine.brew(call.text("drink"));
});
```

```c
static void make(ChrystyCall *call, void *data) {
  machine_brew(chrysty_text(call, "drink"));
}

// In main():
chrysty_can(robot, "make", "Make a drink", "drink:espresso|latte|hot_water",
            make, NULL);
```

> Hot water, please.

Your function gets `hot_water`, as you wrote it. Somebody asks for a tea? Then it says what it can make.

## What it says back

What your function gives back is told to the person. When it can't be done, say why in plain words:

```python
@robot.can("Bring the drink to the table")
def bring():
    if tray.is_empty():
        raise RuntimeError("the tray is empty")
    tray.bring()
    return "it is on the table"
```

```ts
robot.can('bring', 'Bring the drink to the table', async () => {
  if (tray.isEmpty()) throw new Error('the tray is empty');
  await tray.bring();
  return 'it is on the table';
});
```

```cpp
robot.can("bring", "Bring the drink to the table", [&](chrysty::Call& call) {
  if (tray.isEmpty()) return call.failed("the tray is empty");
  tray.bring();
  call.answer("it is on the table");
});
```

```c
static void bring(ChrystyCall *call, void *data) {
  if (tray_is_empty()) {
    chrysty_failed(call, "the tray is empty");
    return;
  }
  tray_bring();
  chrysty_answer(call, "it is on the table");
}

// In main():
chrysty_can(robot, "bring", "Bring the drink to the table", NULL, bring, NULL);
```

It says so in its own voice, and in the language of the person: "Le plateau est vide. Je le remplis ?"

## Show a picture, play a sound

It can make pictures, films and music? Each one is a file with an address. Write one of these three functions, and every
new one goes to your own screen or loudspeaker by itself:

| Function | It gets |
| --- | --- |
| `show(picture)` | Each picture that it makes |
| `play_video(video)` | Each film |
| `play(sound)` | Each piece of music |

```python
@robot.can("Show a picture on your screen", moves=False)
def show(picture: str):
    screen.show(picture)  # its address: https://…
```

```ts
robot.can('show', 'Show a picture on your screen', { picture: 'text' },
  ({ picture }) => screen.show(picture), // its address: https://…
  { moves: false });
```

```cpp
robot.can("show", "Show a picture on your screen", {"picture:text"},
          [&](chrysty::Call& call) {
  screen.show(call.text("picture"));  // its address: https://…
}).moves(false);
```

```c
static void show(ChrystyCall *call, void *data) {
  screen_show(chrysty_text(call, "picture"));  // its address: https://…
}

// In main():
chrysty_can(robot, "show", "Show a picture on your screen", "picture:text",
            show, NULL);
chrysty_moves(robot, "show", 0);
```

Your device has no screen? Leave it out: people see the picture in [your app](app.md).

## What asks first

A door, an oven, a payment: say that it is risky. Then nothing happens before a yes:

```python
@robot.can("Open the front door", risky=True, moves=False)
def open_door():
    lock.open()
```

```ts
robot.can('open_door', 'Open the front door', () => lock.open(),
  { risky: true, moves: false });
```

```cpp
robot.can("open_door", "Open the front door", [&] { lock.open(); })
    .risky()
    .moves(false);
```

```c
static void open_door(ChrystyCall *call, void *data) { lock_open(); }

// In main():
chrysty_can(robot, "open_door", "Open the front door", NULL, open_door, NULL);
chrysty_risky(robot, "open_door", 1);
chrysty_moves(robot, "open_door", 0);
```

> Let him in.

"Shall I open the front door?" It waits for the yes. You say nothing about risk? Then the AI reads your sentence, and
decides: what can hurt, break, cost money or never be undone is asked first.

## What takes long

Each function has 30 seconds, then it is stopped. Give a long one more, up to 600: `limit=600` in Python,
`{ limit: 600 }` in TypeScript, `.limit(600)` in C++, `chrysty_limit(robot, "clean", 600)` in C. Such a function
[looks at Stop](stop.md#a-function-that-works-for-a-while) while it works.

Longer still, like a print or a washing programme: start it, come back at once, and let a [`reads`](reads.md) say how far
it is.

> [!NOTE]
> What it can do runs one after the other, on a thread of its own. Your own loop goes on beside it. A serial port or a
> camera that both use needs a lock.

## Next steps

- [Sensors](reads.md "gauge"): "How much battery is left?"
- [Stop and safety](stop.md "octagon-x"): What must stop, and what may go on.
