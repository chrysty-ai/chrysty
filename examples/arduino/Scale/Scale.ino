// A kitchen scale, on an ESP32.
//
//   "How much flour is that?"  ·  "Tell me when I've added 250 grams."
//
// Wiring: a load cell on an HX711 board, DT on GPIO 16, SCK on GPIO 17.
#include <WiFi.h>
#include <Chrysty.h>

const int CELL = 16, CLOCK = 17;
const float PER_GRAM = 420;  // put something on it that you know the weight of, and correct this number

chrysty::Product scale("A kitchen scale");
volatile long nothing = 0;  // what it measures with nothing on it

long measured() {  // 24 bits, one after the other
  long value = 0;
  for (int wait = 0; digitalRead(CELL) == HIGH && wait < 200; wait++) delay(1);
  for (int i = 0; i < 25; i++) {
    digitalWrite(CLOCK, HIGH), delayMicroseconds(1);
    if (i < 24) value = value << 1 | digitalRead(CELL);
    digitalWrite(CLOCK, LOW), delayMicroseconds(1);
  }
  return value & 0x800000 ? value - 0x1000000 : value;
}

void setup() {
  Serial.begin(115200);
  pinMode(CELL, INPUT);
  pinMode(CLOCK, OUTPUT);
  WiFi.begin("my wifi", "my password");
  nothing = measured();

  scale.reads("weight", "What is on it, in grams", [] { return (long)((measured() - nothing) / PER_GRAM); }, 0.5);
  scale.can("zero", "Start again from 0, with the bowl that is on it", [] { nothing = measured(); }).moves(false).risky(false);

  scale.code("YOUR-CODE");
  scale.start();
}

void loop() { delay(1000); }
