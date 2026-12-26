// A small robot on two wheels, on an ESP32.
//
//   "Go forward for two seconds."  ·  "Turn around."  ·  In the Studio: "When it bumps into something, back up a little."
//
// It stops when someone presses Stop, when a move is over, when it bumps into something, and two seconds after the
// connection is lost. Its own limits stay in charge: Chrysty is never the part that keeps it safe.
//
// Wiring: a TB6612FNG motor driver, left motor on GPIO 25, 26, 27, right motor on 32, 18, 19, a bumper switch on 33.
#include <WiFi.h>
#include <Chrysty.h>

const int LEFT[] = {25, 26, 27}, RIGHT[] = {32, 18, 19}, BUMPER = 33;
const float MS_PER_DEGREE = 5.5;  // how long a degree takes at half speed: measure yours

chrysty::Product robot("A small robot on two wheels");

void motor(const int* pins, int speed) {  // -100 to 100
  digitalWrite(pins[1], speed > 0);
  digitalWrite(pins[2], speed < 0);
  analogWrite(pins[0], constrain(abs(speed), 0, 100) * 255 / 100);
}
void drive(int left, int right) { motor(LEFT, left), motor(RIGHT, right); }

// Drives for so long, unless it must stop before.
void driveFor(chrysty::Call& call, int left, int right, uint32_t ms) {
  const uint32_t from = millis();
  bool bumped = false;
  drive(left, right);
  while (millis() - from < ms && !call.stopping() && !bumped) {
    delay(5);
    bumped = left + right > 0 && digitalRead(BUMPER) == LOW;  // going back, it may still touch
  }
  drive(0, 0);
  if (bumped) call.failed("it bumped into something");
}

void setup() {
  Serial.begin(115200);
  for (const int* pins : {LEFT, RIGHT}) for (int i = 0; i < 3; i++) pinMode(pins[i], OUTPUT);
  pinMode(BUMPER, INPUT_PULLUP);
  WiFi.begin("my wifi", "my password");

  robot.can("go", "Go forward, or back with a speed under 0. Speed: -100 to 100", {"speed:number", "seconds:number"}, [](chrysty::Call& call) {
    const int speed = call.number("speed");
    driveFor(call, speed, speed, constrain(call.number("seconds"), 0, 10) * 1000);
  });
  robot.can("turn", "Turn on the spot, to the right, or to the left with degrees under 0", {"degrees:number"}, [](chrysty::Call& call) {
    const int degrees = constrain(call.number("degrees"), -720, 720), speed = degrees > 0 ? 50 : -50;
    driveFor(call, speed, -speed, abs(degrees) * MS_PER_DEGREE);
  });
  robot.tells("bumped", "It bumped into something");
  robot.onStop([] { drive(0, 0); });

  robot.code("YOUR-CODE");
  robot.start();
}

void loop() {
  static bool before = false;
  const bool bumped = digitalRead(BUMPER) == LOW;
  if (bumped && !before) robot.happened("bumped");
  before = bumped;
  delay(20);
}
