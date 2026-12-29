// What is wired to the board: one part a line, with a tab between its words. Its Studio sends the lines (wiresOf in
// cloud/brain/wires.ts), and they stay in its memory.
//
//   can     light   Turn the reading lamp on or off   switch    5                   flip=1
//   can     arm     Turn the arm, 0 to 180 degrees    servo     6                   follows=0,low=0,high=100
//   reads   water   Water left in the tank, in %      analog    34
//   reads   damp    Humidity of the air, in %         bme280    8,9                 address=119,which=1
//   reads   weight  What lies on the scale, in g      hx711     4,5                 by=1.04167
//   tells   bell    Somebody rang the bell            button    4
//   sound                                             i2s       14,15,13,18,21,5
//   screen                                            gc9a01    12,11,10,9,8        turned=2
#pragma once
#include <Arduino.h>

#include <functional>
#include <vector>

#include "Senses.h"

struct Part {
  String what, name, about, kind, more;
  int pins[8] = {-1, -1, -1, -1, -1, -1, -1, -1};
  bool was = false;
  unsigned long since = 0;
  unsigned long ends = 0;  // what goes on for a time, a light for one minute: when that is over
  double before = 0;       // and how it was before
  double now = 0, last = NAN;  // what it does, and what it did when it was on the last time (Moves.h)
  double bright = NAN;         // "dim": what it had before it was made darker, and how many steps ago
  int darker = 0;
  int went = -1;               // what follows a sensor: so many percent on its way (-1: it hasn't looked yet), and when it looked
  unsigned long looked = 0;
  unsigned long moved = 0;     // when it was told something else the last time (0: never)
  std::function<double()> number;  // of a sensor: what it says now
  double every = 2;
  // "seconds=2,to=90": one of them.
  double is(const char* of, double otherwise = 0) const {
    const int at = ("," + more).indexOf("," + String(of) + "=");
    return at < 0 ? otherwise : more.substring(at + strlen(of) + 1).toDouble();
  }
  bool has(const char* of) const { return ("," + more).indexOf("," + String(of) + "=") >= 0; }
};
inline std::vector<Part*> parts;  // they stay as long as the program: its functions keep them

inline String word(const String& line, int which) {
  int from = 0;
  while (which-- > 0) {
    from = line.indexOf('\t', from) + 1;
    if (!from) return "";
  }
  const int to = line.indexOf('\t', from);
  return line.substring(from, to < 0 ? line.length() : to);
}
inline void learn(const String& wires) {
  for (int from = 0, to; from < (int)wires.length(); from = to + 1) {
    if ((to = wires.indexOf('\n', from)) < 0) to = wires.length();
    const String line = wires.substring(from, to);
    Part* part = new Part;
    part->what = word(line, 0), part->name = word(line, 1), part->about = word(line, 2), part->kind = word(line, 3), part->more = word(line, 5);
    const String pins = word(line, 4) + ",";
    for (int i = 0, at = 0, end; i < 8 && (end = pins.indexOf(',', at)) >= 0; i++, at = end + 1)
      if (end > at) part->pins[i] = pins.substring(at, end).toInt();
    parts.push_back(part);
  }
}
inline Part* find(const char* what) {
  for (Part* part : parts)
    if (part->what == what) return part;
  return nullptr;
}
// Why it can't be on these pins, or "".
inline String trouble(const Part* part) {
  const bool gives = part->what == "can" || part->what == "screen";
  // Of a sensor, the pins that ask it: only some listen alone.
  const bool asks = part->what == "reads" && part->kind != "button" && !on_volts(part->kind);
  const int hears = part->kind == "distance" ? 1 : part->kind == "hx711" ? 0 : -1;
  for (int i = 0; i < 8 && part->pins[i] >= 0; i++) {
    const int pin = part->pins[i];
#if CONFIG_IDF_TARGET_ESP32
    const bool own = (pin >= 6 && pin <= 11) || pin == 1 || pin == 3;  // its memory, and its cable
#else
    const bool own = (pin >= 26 && pin <= 32) || pin == 19 || pin == 20;
#endif
    if (own) return "the board needs pin " + String(pin) + " for itself. Take another one";
    if (!digitalPinIsValid(pin) || ((gives || (asks && i != hears)) && !digitalPinCanOutput(pin))) return "pin " + String(pin) + " of this board can't do that. Take another one";
  }
  const int channel = part->what == "reads" && on_volts(part->kind) ? digitalPinToAnalogChannel(part->pins[0]) : 0;
  if (channel < 0 || channel > 9) return "pin " + String(part->pins[0]) + " can't measure a voltage while the Wi-Fi is on. " + (CONFIG_IDF_TARGET[5] ? "Take one from 1 to 10" : "Take one from 32 to 39");
  return "";
}

// How it is read, and how often: a number, or yes and no. Neither: the program doesn't know such a part. `ports`: how many
// pairs of wires the board has for parts with a language of their own.
struct Reading {
  std::function<double()> number;
  std::function<bool()> yes;
  double every = 2;
  Sensor* sensor = nullptr;
};
inline Reading reading_of(const Part* part, int ports = 2) {
  Reading its;
  const int* pins = part->pins;
  const bool flip = part->is("flip") != 0;
  if (part->kind == "button") {
    pinMode(pins[0], flip ? INPUT_PULLDOWN : INPUT_PULLUP);
    its.yes = [pins, flip] { return digitalRead(pins[0]) == (flip ? HIGH : LOW); }, its.every = 0.2;
  } else if (part->kind == "distance") {
    pinMode(pins[0], OUTPUT), pinMode(pins[1], INPUT);
    its.every = 0.5;
    its.number = [pins]() -> double {  // in cm: how long its sound takes there and back
      digitalWrite(pins[0], HIGH);
      delayMicroseconds(10);
      digitalWrite(pins[0], LOW);
      const unsigned long took = pulseIn(pins[1], HIGH, 25000);
      return took ? (double)lround(took / 58.0) : NAN;
    };
  } else if (on_volts(part->kind)) {
    const double from = part->is("from"), to = part->is("to", 100);
    its.number = [part, flip, from, to] { return pin_says(part->kind, part->pins[0], from, to, flip); };
  } else if ((its.sensor = sensor_on(part->kind, pins, part->is("address"), part->is("to"), ports))) {
    Sensor* sensor = its.sensor;
    const int which = part->is("which");
    its.number = [sensor, which] { return sensor->says(which); };
    // What changes under a hand is looked at more often than the weather.
    for (const char* quick : {"mpu6050", "lis3dh", "adxl345", "as5600", "vl53l0x", "vl53l1x", "vl53l4cd", "vl6180x", "mpr121"})
      if (part->kind == quick) its.every = 0.5;
  }
  // "The scale says 480, but 500 grams lie on it": what was found out with the real one counts from then on. A share stays
  // between 0 and `most`, and an angle begins anew after a whole turn.
  if (its.number && (part->has("by") || part->has("plus"))) {
    const double by = part->is("by", 1), plus = part->is("plus"), most = part->is("most"), steps = part->kind == "ina219" ? 1000 : 10;
    const bool turns = part->kind == "as5600";
    its.number = [says = its.number, by, plus, most, steps, turns] {
      double is = says() * by + plus;  // nothing stays nothing: NAN
      if (most > 0) is = constrain(is, 0.0, most);
      if (turns) is = fmod(fmod(is, 360) + 360, 360);
      return round(is * steps) / steps;
    };
  }
  return its;
}
