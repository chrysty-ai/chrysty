# Sensors

Write `reads` for each thing that people may want to know: the battery, the warmth of the room, whether the door is open. It answers with it, and rules can wait for it.

## A number

```python
@robot.reads("Battery left, in %")
def battery():
    return power.level()  # your own code
```

```ts
robot.reads('battery', 'Battery left, in %', () => power.level());
```

```cpp
robot.reads("battery", "Battery left, in %", [&] { return power.level(); });
```

```c
static double battery(void *data) { return power_level(); }

// In main():
chrysty_reads(robot, "battery", "Battery left, in %", battery, NULL);
```

> Do you need to charge?

"I have 82 % left, so I am fine until tonight."

Write the unit in the sentence: "in %", "in °C", "in grams".

## A text, or yes and no

```python
@robot.reads("Is the front door open?")
def door_open():
    return door.is_open()  # True or False

@robot.reads("What you are doing now")
def doing():
    return planner.task()  # "cleaning the kitchen"
```

```ts
robot.reads('door_open', 'Is the front door open?', () => door.isOpen());
robot.reads('doing', 'What you are doing now', () => planner.task());
```

```cpp
robot.reads("door_open", "Is the front door open?", [&] { return door.isOpen(); });
robot.reads("doing", "What you are doing now", [&] { return planner.task(); });
```

```c
static int door_open(void *data) { return door_is_open(); }
static const char *doing(void *data) { return planner_task(); }

// In main():
chrysty_reads_yes_no(robot, "door_open", "Is the front door open?",
                     door_open, NULL);
chrysty_reads_text(robot, "doing", "What you are doing now", doing, NULL);
```

## Rules use it

Everything it reads can start something by itself. Nobody writes that in the code. You write it to the Studio, and so can
whoever has your device:

> Under 20 % battery, drive to the kitchen.

That is a [rule](automations.md#rules). It stays on your device, and works with the Wi-Fi off.

## A new value right now

Your function is asked every two seconds, and only what changed is sent. Your code knows of a change first? Tell it:

**While it runs**

```python
robot.now("battery", 81)
```

**While it runs**

```ts
robot.now('battery', 81);
```

**While it runs**

```cpp
robot.now("battery", 81);
```

**While it runs**

```c
chrysty_now(robot, "battery", 81);
```

## Good to know

- **Nothing to say yet?** Give `None` in Python, `null` in TypeScript, `NAN` in C and C++.
- **Another pace**: `every=0.5` in Python, `{ every: 0.5 }` in TypeScript, a last `0.5` in C++, `chrysty_every(robot,
  "battery", 0.5)` in C.
- **The body of a person** (a pulse, a weight): `health=True` in Python, `{ health: true }` in TypeScript. It is
  remembered only after its owner said yes.
