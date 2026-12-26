# Chrysty in a sketch: a small chip

For the ESP32 chips (ESP32, S2, S3, C3, C6…), with Arduino or PlatformIO. The words are the ones of [C++](cpp.md), and
its page says more about each. A text (`call.text("way")`) is a `String` here. Another board (an Uno, a Pico, an STM32):
it is plugged into a computer, and [a small Python program](python.md) there speaks for it ("A board").

**Does it need a sketch at all?** On an ESP32 or an ESP32-S3 the Studio puts a ready-made program, through its USB cable:
"Connect a device". It plays a lamp, a strip of lights, a servo, a motor, two wheels, a button, a voltage, a distance sensor, a
small screen with the face, and a microphone with an amplifier. What is on which pin is said once, in the chat or with the
tool `device`: "The lamp is on pin 5". Write a sketch for the rest: a camera, a sensor on I2C, another chip, timing of their
own.

```cpp
#include <WiFi.h>
#include <Chrysty.h>

// Outside of setup(): it lives as long as the lamp.
chrysty::Product lamp("A bedside lamp with a clock");

void setup() {
  Serial.begin(115200);
  WiFi.begin("my wifi", "my password");  // your own way to get online stays as it is

  lamp.can("light", "Set its light, from 0 (off) to 255", {"level:number"},
           [](chrysty::Call& call) {
    analogWrite(LIGHT, call.number("level"));  // your own code
  }).moves(false);

  lamp.can("open", "Open or close its shade", {"way:open|closed"},
           [](chrysty::Call& call) {
    shade.turn(call.text("way"));
    while (shade.turning() && !call.stopping()) delay(5);  // someone pressed Stop
    if (shade.stuck()) call.failed("the shade is stuck");
  });

  lamp.reads("warmth", "Warmth of the room, in °C", [] { return sensor.celsius(); });
  lamp.tells("fell", "It fell over");  // where it feels it: lamp.happened("fell")
  lamp.onStop([] { shade.stop(); });

  lamp.code("YOUR-CODE");  // from the Studio: Connect a device
  lamp.start();  // the last line. It comes back at once
}

void loop() {}  // yours, as it was
```

**A pump, a motor, a heater**: the limits are in your function, and it says no in plain words.

```cpp
  pot.can("water", "Water the plant", {"how_much:a little|normal"},
          [](chrysty::Call& call) {
    static unsigned long last = 0;
    if (soilPercent() > 40) return call.failed("the soil is wet enough");
    if (last && millis() - last < 30UL * 60 * 1000) return call.failed("the soil must soak first");
    const unsigned long ms = call.text("how_much") == "normal" ? 3000 : 1000;
    const unsigned long from = millis();
    digitalWrite(PUMP, HIGH);
    while (millis() - from < ms && !call.stopping()) delay(10);
    digitalWrite(PUMP, LOW);
    last = millis();
  }).risky(false);  // no question first: it can't do harm
  pot.onStop([] { digitalWrite(PUMP, LOW); });
```

| You write | Without it |
| --- | --- |
| `.risky()`, `.risky(false)` | Chrysty reads the sentence and decides. Until then it asks first |
| `.moves(false)` | It moves: when the connection is lost, it is stopped |
| `.limit(120)` | It is stopped after 30 seconds |

- **Its code** is in the sketch, because a chip has no keyboard. One from the Studio works once, within ten minutes:
  then the chip has a key of its own, kept in its own memory, also when a new sketch is put on it. Another code in the
  sketch connects it anew.
- **Its functions** run one after the other, on a thread of their own, beside `loop()`: `delay()` is fine in them, and
  a lock is needed around what they share with `loop()` (a bus, a display). Their stack has 10 KB: big tables are
  global, not local.
- **When it doesn't work**: `call.failed("the shade is stuck")`. There are no exceptions on a chip.
- **What it prints** goes to the Serial Monitor: `chrysty: connected as Luna`.
- **Its limits**: a chip has little memory. About 100 KB stay with Chrysty while it is connected with https.
- **A camera** (ESP32-CAM): `door.sees([] { … })` returns the JPEG in a `std::string`. The board needs its PSRAM.
- **For the ones people buy**: `lamp.code("…")` with the device key, the same in each of them. `onUnclaimed` gets the
  code of each one, for its label or its screen, and `reset()` gives it back to nobody: `Toy.ino` has both.

## Its microphone, its loudspeaker, its face

People talk with the chip itself, with no phone. It has no microphone of its own, so the lines take functions, here
`listen`, `play` and `draw`:

```cpp
void setup() {
  // …
  nora.hears(listen);
  nora.speaks(play);
  nora.face(240, 240, draw);  // when it has a screen: how many dots

  nora.code("YOUR-CODE");
  nora.start();
}

void loop() {
  if (pressed(BUTTON)) nora.talk();  // begins a talk; stops it while it speaks; ends it while it listens
}
```

| | |
| --- | --- |
| `size_t listen(int16_t* sound, size_t count)` | Puts `count` samples there, at most 320, and says how many. It waits for them |
| `void play(const int16_t* sound, size_t count)` | Plays them, and comes back when the next ones can come |
| `void draw(const uint16_t* dots, int y, int rows)` | Puts so many rows on its screen, from row `y`, each as wide as the screen. They are the face that is designed in the Studio: the kit draws it, and it blinks and moves its mouth by itself |
| `void face(const String& does, const String& feels)` | In its place, with `nora.face(face)`: lights, or a face of theirs. `does`: `idle`, `listening`, `thinking`, `speaking`. `feels`: `neutral`, `happy`, `laughing`, `loving`, `sad`, `angry`, `surprised`, `confused`, `sleepy`, `winking` |

- **The sound**: 16 bits, 16,000 samples a second, one channel, both ways.
- **Which parts**: read the page of their board first, and take its own library (M5Unified, the board's `BSP`…): it knows
  the pins. Loose parts on wires, a microphone like the INMP441 and an amplifier like the MAX98357: `Talk.ino` has the two
  functions, with `ESP_I2S.h`. Ask the builder how they are wired; never invent a pin.
- **Its screen**: its own library draws the rows, 16 bits a dot. TFT_eSPI, LovyanGFX and M5GFX: `setSwapBytes(true)` once, in
  `setup()`, then `screen.pushImage(0, y, 240, rows, dots)`. One of Adafruit: `screen.drawRGBBitmap(0, y, (uint16_t*)dots,
  240, rows)`. One with two colors: a dot is on when `(dot >> 5 & 63) > 31`. Nothing else draws on it at the same time:
  `draw` runs on a thread of the kit.
- **One port for both**, as on many small boards: the kit never calls `listen` and `play` at the same moment. Each may switch
  the other one off, as in `Face.ino`.
- **It doesn't listen while it speaks**, or it would hear itself. A board that takes its own voice out:
  `nora.hears(listen, true)`, and people can speak over it.
- **`talk()`** goes into `loop()`, or a thread of yours, never into an interrupt. A wake word that the board has already may
  call it too.
- **Its memory**: a talk needs a second https connection. A board with PSRAM has room for it, and most boards with a screen
  and a microphone have PSRAM: switch it on (Tools, PSRAM). `face`, `listen` and `play` run on threads of the kit, with 6 KB
  of stack: big tables are global.

## Upload it

The program gets on the chip by its USB cable. The builder does it in the Arduino app: they open the sketch, choose their
board and its port, and press Upload. It says "Connecting…" and nothing comes? They hold the button BOOT until it goes on.

You do it when they ask you to, with `arduino-cli`. It starts at once: first ask whether anything that moves is free to.

```bash
# Once, for boards with an ESP32
ESP32=https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core update-index --additional-urls $ESP32
arduino-cli core install esp32:esp32 --additional-urls $ESP32
# Each time
arduino-cli board list                                   # its port
arduino-cli compile -b esp32:esp32:esp32 -u -p <port> <folder of the sketch>
```

`esp32:esp32:esp32s3` for an S3; `arduino-cli board listall esp32` has every other name. The name of their Wi-Fi and its
password go into the sketch: let the builder write them there, and never ask for the password in a chat. Most of these chips
only use Wi-Fi with 2.4 GHz.

## Sketches to start from

In `examples/arduino`: `Lamp` (nothing to wire), `Toy`, `Robot` (two wheels), `Plant` (asks for water), `Scale`, `Camera` (at
the door), `Talk` (a microphone, a loudspeaker and a button), `Face` (an M5Stack Core2 or CoreS3 with a face on its screen).

An ESP32 has names for its pins already: `SDA`, `SCL`, `SS`, `MOSI`, `MISO`, `SCK`, `TX`, `RX`, `A0`. Name yours otherwise
(`MIC_SCK`), or it doesn't compile.
