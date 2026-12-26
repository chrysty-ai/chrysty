# Stop and safety

What moves stops when somebody says stop, or two seconds after the connection was lost. You write one function for it.

```python
@robot.on_stop
def halt():
    wheels.stop()  # your own code
```

```ts
robot.onStop(() => wheels.stop());
```

```cpp
robot.onStop([&] { wheels.stop(); });
```

```c
static void halt(const char *why, void *data) { wheels_stop(); }

// In main():
chrysty_on_stop(robot, halt, NULL);
```

It is called when:

- somebody says "stop", or presses Stop, in the Studio or in your app
- the connection is gone for two seconds while something moves
- a function takes longer than [its time](can.md#what-takes-long)

> [!WARNING]
> Chrysty comes on top of your own safety, and never takes its place. A bumper, an end switch or a limit of force stays in
> your own code, where it works without us.

## What may go on

A light, a song or a lock needs no stop when the Wi-Fi is gone. Say so with `moves`:

| Python | TypeScript | C++ | C |
| --- | --- | --- | --- |
| `moves=False` | `{ moves: false }` | `.moves(false)` | `chrysty_moves(robot, "light", 0)` |

You don't say it? Then it counts as something that moves, and is stopped. That is the careful side.

## A function that works for a while

A function with a loop looks whether it must end:

```python
@robot.can("Clean a room: kitchen or bedroom", limit=600)
def clean(room):
    for spot in path(room):
        if robot.stopping.is_set():  # somebody said stop
            return
        brush.go(spot)
```

```ts
robot.can('clean', 'Clean a room: kitchen or bedroom',
  { room: 'text' }, async ({ room }, { stopping }) => {
    for (const spot of path(room)) {
      if (stopping.aborted) return; // somebody said stop
      await brush.go(spot);
    }
  }, { limit: 600 });
```

```cpp
robot.can("clean", "Clean a room: kitchen or bedroom", {"room"},
          [&](chrysty::Call& call) {
  for (const auto& spot : path(call.text("room"))) {
    if (call.stopping()) return;  // somebody said stop
    brush.go(spot);
  }
}).limit(600);
```

```c
static void clean(ChrystyCall *call, void *data) {
  // It ends when somebody says stop.
  while (!chrysty_stopping(call) && brush_next(chrysty_text(call, "room"))) {}
}

// In main():
chrysty_can(robot, "clean", "Clean a room: kitchen or bedroom",
            "room", clean, NULL);
chrysty_limit(robot, "clean", 600);
```

Does your function call several of your own, one after the other? Then it looks between them, too. The stop ended the
first, and the next one would begin.

## It moves by itself

A patrol, or the way back to its charger: your own code does that, and nobody asked for it. Say when it begins and when it
ends. In between, a lost connection stops it too:

**While it runs**

```python
robot.moving(True)
robot.moving(False)
```

**While it runs**

```ts
robot.moving(true);
robot.moving(false);
```

**While it runs**

```cpp
robot.moving(true);
robot.moving(false);
```

**While it runs**

```c
chrysty_moving(robot, 1);
chrysty_moving(robot, 0);
```

## Your own checks

What people ask for runs beside your own loop. So look at each check again:

- **A check in your loop** ("closer than 20 cm: brake") is undone a moment later by a drive that goes on beside it. Let
  the drive look, too.
- **A loop that starts again** by itself after Stop, like a patrol: people expect that it stays still. Let it wait for
  the next wish.

## What asks first

What can hurt, break, cost money or open something is asked first, out loud. A [rule](automations.md#rules) never does it:
nobody is there to say yes. [How you say it](can.md#what-asks-first).
