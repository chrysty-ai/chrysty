# Events

Some things your device says by itself: it is stuck, the milk is empty, somebody rang. Write `tells` for each, and send it when it happens.

```python
robot.tells("stuck", "It can't move any more")

def on_bump():  # your own code calls this
    robot.happened("stuck", where="hallway")
```

```ts
robot.tells('stuck', 'It can\'t move any more');

bumper.on('hit', () => robot.happened('stuck', { where: 'hallway' }));
```

```cpp
robot.tells("stuck", "It can't move any more");

bumper.onHit([&] { robot.happened("stuck", "{\"where\": \"hallway\"}"); });
```

```c
static void on_bump(Chrysty *robot) {  // your own code calls this
  chrysty_happened(robot, "stuck", "{\"where\": \"hallway\"}");
}

// In main():
chrysty_tells(robot, "stuck", "It can't move any more");
```

Somebody is talking with it? It says so in its own words, between two sentences: "Oh, I am stuck in the hallway. Can you
help me?"

## Once each time

Each `happened` is told, and starts what waits for it. A check that runs in a loop sends it only when the answer changes:

```python
was_stuck = False

def check():  # your own loop calls this
    global was_stuck
    stuck = wheels.blocked()
    if stuck and not was_stuck:
        robot.happened("stuck", where="hallway")
    was_stuck = stuck
```

```ts
let wasStuck = false;

function check() {  // your own loop calls this
  const stuck = wheels.blocked();
  if (stuck && !wasStuck) robot.happened('stuck', { where: 'hallway' });
  wasStuck = stuck;
}
```

```cpp
bool wasStuck = false;

auto check = [&] {  // your own loop calls this
  const bool stuck = wheels.blocked();
  if (stuck && !wasStuck) robot.happened("stuck", "{\"where\": \"hallway\"}");
  wasStuck = stuck;
};
```

```c
static void check(Chrysty *robot) {  // your own loop calls this
  static int was_stuck = 0;
  const int stuck = wheels_blocked();
  if (stuck && !was_stuck) {
    chrysty_happened(robot, "stuck", "{\"where\": \"hallway\"}");
  }
  was_stuck = stuck;
}
```

## What waits for it

What it tells can start other things, too. You write them to the Studio:

> When you are stuck, blink red.

> When somebody rings, ask who it is and write it to me.

The first one is a [rule](automations.md#rules), and works with the Wi-Fi off. The second one is an
[agent](automations.md#agents).

## `reads` or `tells`?

| It is | Use | Example |
| --- | --- | --- |
| A state: it has a value all the time | [`reads`](reads.md) | Battery, warmth, door open |
| A moment: it happens, and is over | `tells` | Stuck, somebody rang, the print is done |

While the connection is away, what happened is kept, and told when it is back.
