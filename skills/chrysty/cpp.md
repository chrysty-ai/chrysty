# Chrysty in C++

C++11 or newer, on Linux, Mac and Windows. Two files go into the project, and nothing is installed:

```bash
curl -O https://intelligence.chrysty.dev/kit/Chrysty.h
curl -O https://intelligence.chrysty.dev/kit/chrysty.c
```

```cpp
#include <Chrysty.h>

#include <stdexcept>

int main() {
  // What it is, in a sentence.
  chrysty::Product robot("A home robot with wheels and a camera");

  robot.can("drive", "Drive to a room: kitchen, living room or bedroom", {"room"},
            [&](chrysty::Call& call) {
    wheels.goTo(call.text("room"));  // your own code
    return "arrived";
  });

  robot.can("open_door", "Open the front door", [&] {
    if (!lock.open()) throw std::runtime_error("the lock is stuck");
  }).risky().moves(false);

  robot.can("clean", "Clean a room: kitchen or bedroom", {"room"},
            [&](chrysty::Call& call) {
    for (const auto& spot : path(call.text("room"))) {
      if (call.stopping()) return;  // someone pressed Stop
      brush.go(spot);
    }
  }).limit(600);

  // A number, true or false, or a text.
  robot.reads("battery", "Battery left, in %", [&] { return power.level(); });

  // One photo: the bytes of a JPEG, a PNG or a WebP.
  robot.sees([&] { return camera.jpeg(); });

  // People talk with it where it stands: the microphone and the loudspeaker of its computer.
  robot.hears();
  robot.speaks();

  robot.onStop([&] { wheels.stop(); });

  robot.tells("stuck", "It can't move any more");
  // When stuck: robot.happened("stuck", "{\"where\": \"hallway\"}");

  robot.start();  // stays connected until Ctrl+C
}
```

Build it, with the two files beside `main.cpp`:

```bash
# Linux, Mac
cc -c chrysty.c -o chrysty.o
c++ -std=c++11 -I. main.cpp chrysty.o -pthread -ldl -o robot
# Windows (MinGW)
gcc -c chrysty.c -o chrysty.o
g++ -std=c++11 -I. main.cpp chrysty.o -lws2_32 -o robot
```

With CMake, copy the whole folder: `add_subdirectory(chrysty)`, then `target_link_libraries(robot PRIVATE chrysty)`.

- **What it needs**, by name, each with its kind when it matters: `{"room:text", "speed:number?", "slowly:yes/no?"}` (a
  `?` when it can be left out; `"room"` alone is of any kind). In the function: `call.text("room")`
  (a `std::string`), `call.number("speed", 0.5)`, `call.yes("slowly")`, `call.given("speed")`.
- **One of a few values**: `{"drink:espresso|latte|hot_water"}`. "Hot water" reaches your function as `hot_water`, and
  nothing else ever does. `"size:small|big?"` can be left out.
- **News**: `robot.happened("stuck")`. A second text is more about it, as JSON.
- **`.moves(false)`**: for what may go on when the connection is lost: a light, a song, a lock.
- **Its photo**: in a `std::vector` or a `std::string`, 512 KB at most; 1,024 pixels wide is plenty. With OpenCV:
  `std::vector<uchar> jpeg; cv::imencode(".jpg", frame, jpeg); return jpeg;`
- **A loop of your own**: `robot.startInBackground()` comes back at once, and `robot.close()` ends it.
  ROS 2, for example: `robot.startInBackground()`, then `rclcpp::spin(node)`.
- **A new value right now**: `robot.now("battery", 81)`.
- **It moves by itself** (a patrol): `robot.moving()`, then `robot.moving(false)`. In between, a lost connection calls
  `onStop`. Someone who says stop always does.
- **One that people buy** shows a code to its owner: [your own app](app.md).
- **Two products in one program**: `robot.program("arm")` before `start()`.

## Its microphone, its loudspeaker, its face

`robot.hears()`, `robot.speaks()` and `robot.sees()` with nothing in the brackets take the ones of its computer, with a
program that is there: `arecord` and `aplay` on Linux (`sudo apt install alsa-utils`), SoX on a Mac (`brew install sox`) or on
Windows; a photo with `rpicam-jpeg` or `ffmpeg`. `CHRYSTY_MICROPHONE`, `CHRYSTY_SPEAKER` and `CHRYSTY_CAMERA` name another
one. For any other hardware, give each a function of yours:

```cpp
// 16 bits, 16,000 a second, one channel.
robot.hears([&](int16_t* sound, size_t count) {
  return microphone.read(sound, count);  // how many it gave
});
robot.speaks([&](const int16_t* sound, size_t count) {
  loudspeaker.write(sound, count);
});
robot.face([&](std::string does, std::string feels) {
  screen.show(does + ", " + feels);  // "speaking, happy"
});
button.onPress([&] { robot.talk(); });  // or a wake word that it has already
```

- **`talk()`** is one button for all: it begins a talk. While it speaks, it stops and listens. While it listens, it is over.
  In a terminal, Enter does it.
- **Its face on a screen** is designed in the Studio, and the kit draws it: it blinks, and moves its mouth with its voice.
  `robot.face(240, 240, draw)`, with the size of its screen. `draw(const uint16_t* dots, int y, int rows)` puts so many rows
  there, from row `y`, each as wide as the screen, 16 bits a dot (RGB565). It gets only those that changed.
- **Lights, or a face of theirs**: one function with two parameters, as here.
  `does` is `idle`, `listening`, `thinking` or `speaking`. `feels` is `neutral`, `happy`, `laughing`, `loving`, `sad`,
  `angry`, `surprised`, `confused`, `sleepy` or `winking`.
- **`robot.hears(listen, true)`**: for a microphone that takes its own voice out of what it hears. People can speak over it.
