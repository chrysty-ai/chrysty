#include <Chrysty.h>
#include <cstdio>

int main() {
  chrysty::Product robot("A home robot with wheels");
  robot.hears();   // with its microphone
  robot.speaks();  // with its loudspeaker

  robot.can("drive", "Drive to a room: kitchen, living room or bedroom", {"room"}, [](chrysty::Call& call) {
    std::printf("Driving to the %s\n", call.text("room").c_str());  // your own code here
  });

  robot.reads("battery", "Battery left, in %", [] { return 82; });  // your own code here

  robot.start();
}
