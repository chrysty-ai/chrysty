// A plant that asks for water, on an ESP32.
//
//   "How is the basil?"  ·  In the Studio: "Water it for five seconds when the soil is under 30 %."
//
// A rule like that one goes on without the internet too. The pump never runs more than a minute an hour, whoever asks:
// a limit of your own, in your own code.
//
// Wiring: a soil sensor on GPIO 34, a small pump through a MOSFET on GPIO 26, with its own 5 V.
#include <WiFi.h>
#include <Chrysty.h>

const int SOIL = 34, PUMP = 26;
const int DRY_MV = 2600, WET_MV = 1100;  // the sensor in the air, and in a glass of water: measure yours

chrysty::Product plant("The basil on the kitchen window, with a pump to water it");

void setup() {
  Serial.begin(115200);
  pinMode(PUMP, OUTPUT);
  WiFi.begin("my wifi", "my password");

  plant.reads("soil", "How wet its soil is, in %", [] {
    const int wet = (DRY_MV - (int)analogReadMilliVolts(SOIL)) * 100 / (DRY_MV - WET_MV);
    return constrain(wet, 0, 100);
  }, 10);
  plant.can("water", "Water it, for 1 to 20 seconds", {"seconds:number"}, [](chrysty::Call& call) {
    static uint32_t hour = 0, used = 0;
    if (millis() - hour > 3600000) hour = millis(), used = 0;
    const uint32_t ms = constrain(call.number("seconds"), 1, 20) * 1000, from = millis();
    if (used + ms > 60000) return call.failed("it has had its water for this hour");
    digitalWrite(PUMP, HIGH);
    while (millis() - from < ms && !call.stopping()) delay(20);
    digitalWrite(PUMP, LOW);
    used += millis() - from;
  }).moves(false);  // it ends by itself, so it may go on when the connection is lost
  plant.onStop([] { digitalWrite(PUMP, LOW); });

  plant.code("YOUR-CODE");
  plant.start();
}

void loop() { delay(1000); }
