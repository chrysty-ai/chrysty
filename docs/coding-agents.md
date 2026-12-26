# Coding agents

Claude Code, Codex or Cursor reads our guide, adds the kit to your code, and tries it. It builds your project with you, and it can never move a device.

## 1. Give it the Chrysty tools

In the Playground, open **Code**, then **Coding agent**, and press **Create key**. You get this, with your key in it:

**Claude Code**

```bash
claude mcp add --transport http --scope user chrysty https://intelligence.chrysty.dev/mcp --header "Authorization: Bearer chrysty_bk_…"
```

**Codex**

```toml
# In ~/.codex/config.toml
[mcp_servers.chrysty]
url = "https://intelligence.chrysty.dev/mcp"
http_headers = { Authorization = "Bearer chrysty_bk_…" }
```

**Cursor**

```json
{
  "mcpServers": {
    "chrysty": {
      "url": "https://intelligence.chrysty.dev/mcp",
      "headers": { "Authorization": "Bearer chrysty_bk_…" }
    }
  }
}
```

For Cursor it goes into `~/.cursor/mcp.json`. It then works in every folder. The key is shown once, and a new one ends the
old one.

## 2. Ask it

Start your agent in the folder of your device's code, and say:

> Connect my device to Chrysty. The project is "Home robot".

It then does what a careful colleague would do:

1. It reads your code: where it starts, what it can do, what it measures, what stops it.
2. It reads your project: the program from the **Code** tab, with everything that you built in the chat.
3. It installs the kit, and writes `can`, `reads` and `on_stop` around the functions that you already have. For its
   microphone, its loudspeaker, its camera and its screen it writes [one line each](face.md).
4. It starts your program. If that would make the device move, it leaves the first start to you.
5. It plays what a person would say, "Go to the kitchen", and looks whether the right function is chosen. Nothing real
   moves.
6. It tells you what your device can do now, and a first thing to say to it.

## What else to ask it

It can do all that you can write in the Playground, and it writes code, too:

| You say | It does |
| --- | --- |
| "Make a new project: a coffee machine that makes espresso and latte" | It is in your Studio, drawn, and you talk to it in the simulator |
| "Call it Nora, and let it speak French" | The same as when you write it in the Playground |
| "The lamp is on pin 5" | On an ESP32 with [the ready-made program](boards.md#a-small-chip): nothing to write, nothing to upload |
| "Give it a cat's face, with yellow eyes" | It [designs the face](face.md), and the screen of your device shows it |
| "It has a camera now: `camera.capture()`" | One line more, and it answers "What is wrong with this plant?" |
| "My board is a UNIHIKER K10" | It reads the page of that board, and writes the functions for its microphone, its loudspeaker and its screen |
| "What happens when somebody says good night?" | It plays it, and shows you each step |
| "Write the app for the people who buy it" | A server and a page with [the kit for apps](app.md), in your style |
| "Make a quiz about space" | A game, in about a minute |

## Without the tools

An agent that can read a web page can do the coding part, too:

```text Prompt
Add Chrysty to this project, so that people can talk to my device and it acts.
Read https://intelligence.chrysty.dev/docs/guide/SKILL.md first, then the page of my language that it names.
Call the functions I already have, and leave my safety checks as they are.
Then tell me what my device can do now, and a first thing to say to it.
```

## Our docs, for a model

| What | Where |
| --- | --- |
| The guide for coding agents | [/docs/guide/SKILL.md](https://intelligence.chrysty.dev/docs/guide/SKILL.md) |
| A list of every page | [/llms.txt](https://intelligence.chrysty.dev/llms.txt) |
| Any page as Markdown | Add `.md` to its address, or press **Copy page** |

## What it never does

- **It never moves your device.** It has no way to: it can only play what would happen.
- **It never puts a key in your project.** The key of your device stays in your own folder, `~/.chrysty`.
- **It never invents.** What your device can't do is left out, and it tells you so.
