// The first thing to try on an ESP32, with nothing to wire: its own small light, and its own button (BOOT).
//
//   "Turn the light on."  ·  "Blink three times."  ·  "How warm is the chip?"
//   In the Studio: "When someone presses the button, blink twice."
#include <WiFi.h>
#include <Chrysty.h>

const int LIGHT = 2, BUTTON = 0;  // as on most boards

chrysty::Product lamp("A small lamp with a button");

void setup() {
  Serial.begin(115200);
  pinMode(LIGHT, OUTPUT);
  pinMode(BUTTON, INPUT_PULLUP);
  WiFi.begin("my wifi", "my password");

  lamp.can("light", "Turn its light on or off", {"on:yes/no"}, [](chrysty::Call& call) {
    digitalWrite(LIGHT, call.yes("on"));
  }).moves(false);

  lamp.can("blink", "Blink its light, 1 to 10 times", {"times:number"}, [](chrysty::Call& call) {
    for (int i = 0; i < constrain(call.number("times"), 1, 10) && !call.stopping(); i++) {
      digitalWrite(LIGHT, HIGH), delay(250);
      digitalWrite(LIGHT, LOW), delay(250);
    }
  }).moves(false);

  lamp.reads("warmth", "How warm the chip is, in °C", [] { return temperatureRead(); });
  lamp.tells("pressed", "Someone pressed its button");

  lamp.code("YOUR-CODE");  // from the Studio: Connect a device
  lamp.start();
}

void loop() {
  static bool before = false;
  const bool pressed = digitalRead(BUTTON) == LOW;
  if (pressed && !before) lamp.happened("pressed");
  before = pressed;
  delay(20);
}
