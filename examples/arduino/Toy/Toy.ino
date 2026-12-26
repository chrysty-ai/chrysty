// A soft toy rabbit on an ESP32: a nose that lights up, ears that wiggle, and it feels a hug.
//
//   In the Studio's chat:   "Call it Luna. It speaks with children from 5, and teaches them a little Spanish."
//                           "When someone hugs it, its nose goes red for a moment."
//   Then, to Luna:          "Wiggle your ears!"
//
// Wiring: an RGB light on GPIO 25, 26 and 27, a servo for the ears on GPIO 13, a bare wire under its fur on GPIO 4.
#include <WiFi.h>
#include <Chrysty.h>

const int RED = 25, GREEN = 26, BLUE = 27, EARS = 13, BELLY = 4, BUTTON = 0;

chrysty::Product toy("A soft toy rabbit with a nose that lights up");

void nose(int red, int green, int blue) {
  analogWrite(RED, red);
  analogWrite(GREEN, green);
  analogWrite(BLUE, blue);
}
void ears(int degrees) { ledcWrite(EARS, map(degrees, 0, 180, 410, 2048)); }  // 0.5 to 2.5 ms, 50 times a second

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON, INPUT_PULLUP);
  ledcAttach(EARS, 50, 14);
  WiFi.begin("my wifi", "my password");

  toy.can("nose", "Light its nose in a colour, or turn it off", {"colour:red|green|blue|yellow|off"}, [](chrysty::Call& call) {
    const String colour = call.text("colour");
    nose(colour == "red" || colour == "yellow" ? 255 : 0, colour == "green" || colour == "yellow" ? 255 : 0, colour == "blue" ? 255 : 0);
  }).moves(false);
  toy.can("wiggle", "Wiggle its ears", [](chrysty::Call& call) {
    for (int i = 0; i < 6 && !call.stopping(); i++) {
      ears(i % 2 ? 60 : 120);
      delay(250);
    }
    ears(90);
  });
  toy.tells("hugged", "Someone hugs it");
  toy.onStop([] { ears(90); });

  // For the ones people buy: your device key, the same in each of them. Each one then has a code of its own, for its label.
  toy.code("YOUR-CODE");
  toy.onUnclaimed([](const std::string& code) { if (!code.empty()) Serial.printf("For its label: %s\n", code.c_str()); });
  toy.start();
}

void loop() {
  static bool hugged = false;
  static uint32_t held = millis();
  const bool touched = touchRead(BELLY) < 30;
  if (touched && !hugged) toy.happened("hugged");
  hugged = touched;
  // Its button, held for 5 seconds: it is nobody's any more, and waits for the next child.
  if (digitalRead(BUTTON) == HIGH) held = millis();
  else if (millis() - held > 5000) toy.reset(), held = millis();
  delay(50);
}
