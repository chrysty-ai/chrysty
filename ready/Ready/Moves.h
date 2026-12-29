// What the board switches, dims, lights up and moves. Everything goes through `put` and `drive`, and each part remembers
// what it does: so "toggle" is off when it is on, and on again when it is off, as it was before; and "dim" is darker each
// time, and after the darkest as bright as it was.
#pragma once
#include <Arduino.h>

#include "Parts.h"

// How a motor turns: 0 is still, 100 full speed, and less than 0 the other way. Its driver takes two pins.
inline void turn(int one, int other, double speed) {
  const int much = constrain((int)(fabs(speed) * 2.55), 0, 255);
  analogWrite(one, speed > 0 ? much : 0);
  analogWrite(other, speed < 0 ? much : 0);
}
// Small lights in a row, each with a chip of its own (WS2812). `color`: 0xRRGGBB, the same for all of them. The longest strip
// that people choose has 300. Each light needs 96 bytes while it is told: on a board that is that full, the first ones shine.
// The chip has only four or eight channels for this, so each row gives its own back, and its wire stays low.
inline void shine(const Part* part, uint32_t color) {
  int lights = constrain((int)part->is("count", 1), 1, 300);
  rmt_data_t* bits = nullptr;
  while (!(bits = (rmt_data_t*)malloc(24 * lights * sizeof(rmt_data_t))) && lights > 1) lights /= 2;
  if (!bits) return;
  const uint32_t sent = (color & 0xff00) << 8 | (color & 0xff0000) >> 8 | (color & 0xff);  // they take green first
  for (int i = 0; i < 24 * lights; i++) {
    const bool one = sent >> (23 - i % 24) & 1;
    bits[i].level0 = 1, bits[i].duration0 = one ? 8 : 4, bits[i].level1 = 0, bits[i].duration1 = one ? 4 : 8;
  }
  const int pin = part->pins[0];
  if (rmtInit(pin, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000)) {
    rmtWrite(pin, bits, 24 * lights, 1000);
    rmtDeinit(pin);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }
  free(bits);
}
// The pulse that says an angle to a servo, in millionths of a second: what the libraries of Arduino and of Espressif's boards
// give for 0 and for 180 degrees. More than that pushes many small servos against their end.
inline double pulse_for(double degrees) { return 544 + constrain(degrees, 0, 180) * (2400 - 544) / 180; }
// Where it is still, or dark: 0, and 90 degrees for a servo that turns round and round.
inline double rest(const Part* part) { return part->is("still"); }
// `turns`: one of those two words says it, so what it was told before still counts.
inline void put(Part* part, double value, bool turns = false) {
  const int* pins = part->pins;
  const bool flip = part->is("flip") != 0;
  if (part->kind == "switch") digitalWrite(pins[0], (value != 0) != flip);
  else if (part->kind == "level") analogWrite(pins[0], constrain((int)((flip ? 100 - value : value) * 2.55), 0, 255));
  else if (part->kind == "servo") ledcWrite(pins[0], pulse_for(flip ? 180 - value : value) * 16384 / 20000);
  else if (part->kind == "motor") turn(pins[0], pins[1], flip ? -value : value);
  else if (part->kind == "lights") shine(part, (uint32_t)value);
  if (value != part->now) part->moved = max(1UL, millis());
  part->now = value;
  if (value != rest(part)) part->last = value;
  if (!turns && value != rest(part)) part->bright = value, part->darker = 0;
}
inline void drive(const Part* part, double left, double right) {
  const double way = part->is("flip") ? -1 : 1;
  turn(part->pins[0], part->pins[1], left * way);
  turn(part->pins[2], part->pins[3], right * way);
}
// "roam": it drives around by itself, and turns away from what its distance sensors see, in centimetres; NAN: nothing is seen
// there, or no sensor looks there. The same as in the simulator (cloud/brain/wires.ts).
struct Roaming {
  int turn = 0;     // 1 to the right, -1 to the left, 0 straight on
  double since = 0; // for so many seconds
  double back = 0;  // so many seconds more backward
  int last = -1;    // which way it turned before
  double least = 0.2;  // so long it turns at least
  double same = 0;     // for so many seconds it drives, and what it sees stays the same: it is caught on a carpet's edge
  double saw[3] = {0, 0, 0};
};
struct Wheels {
  double left, right;  // from -1 to 1
};
inline Wheels roams(Roaming& now, double front, double left, double right, bool sides, double passed) {
  const double ahead = front >= 0 ? front : 400, l = left >= 0 ? left : 400, r = right >= 0 ? right : 400;
  now.since += passed;
  if (now.back > 0) {
    now.back -= passed;
    if (now.back <= 0) now.since = 0;
    return {-0.5, -0.5};
  }
  if (now.turn) {
    // It goes on turning until there is room: longer than four seconds, and it is caught in a corner.
    if (ahead > 45 && l > 24 && r > 24 && now.since >= now.least) now.turn = 0, now.since = 0, now.least = 0.2, now.same = 0;
    else if (now.since > 4) now.back = 0.4, now.turn = -now.turn, now.since = 0;
    if (now.back > 0) return {-0.5, -0.5};
    if (now.turn) return {0.5 * now.turn, -0.5 * now.turn};
  }
  if (ahead < 30 || l < 20 || r < 20) {
    now.turn = now.last = sides && l != r ? (l < r ? 1 : -1) : -now.last;
    now.since = now.same = 0;
    return {0, 0};
  }
  // It drives, so what it sees has to change. A sensor trembles by some of what it says, the more the farther.
  const double sees[3] = {ahead, l, r};
  bool other = false;
  for (int i = 0; i < 3; i++) other = other || fabs(sees[i] - now.saw[i]) > 4 + 0.03 * sees[i];
  if (other) {
    for (int i = 0; i < 3; i++) now.saw[i] = sees[i];
    now.same = 0;
  } else if (front >= 0 && (now.same += passed) > 2.5) {
    now.turn = now.last = sides && fabs(l - r) > 10 ? (l < r ? 1 : -1) : -now.last;
    now.back = 0.8, now.least = 1, now.same = 0;
    return {-0.5, -0.5};
  }
  const double speed = ahead < 70 ? 0.5 : 0.7;
  const int lean = l < 24 && l <= r ? 1 : r < 24 ? -1 : 0;
  return {lean < 0 ? speed * 0.4 : speed, lean > 0 ? speed * 0.4 : speed};
}
// Its pins give from now on, and it is still, or dark. A servo stands where it stands until it is told more.
inline void ready_to_move(Part* part) {
  for (int i = 0; i < 4 && part->pins[i] >= 0; i++) pinMode(part->pins[i], OUTPUT);
  part->now = rest(part);
  if (part->kind == "servo") ledcAttach(part->pins[0], 50, 14);
  else if (part->kind != "wheels") put(part, 0);
}

// Somebody said stop, or the line is gone. An arm holds what it holds; what turns round and round stops.
inline void hold(Part* part) {
  if (part->kind == "wheels") drive(part, 0, 0);
  else if (part->kind != "servo" || part->has("still")) put(part, rest(part));
}

// Whether it goes on moving after it was told: a motor that turns, a pump that runs. An arm that stands where it was told
// doesn't; one that goes with a knob does, as long as it still gets somewhere.
inline bool goes_on(const Part* part) {
  if (part->what != "can" || part->is("stays") || part->kind == "wheels") return false;  // wheels move only inside their function
  return part->kind != "servo" || part->has("still") ? part->now != rest(part) : part->moved && millis() - part->moved < 2000;
}

// All the way on.
inline double full(const Part* part) { return part->kind == "lights" ? 0xffffff : part->kind == "servo" ? (part->has("still") ? 180 : 90) : 100; }
// "toggle": what it does next.
inline double over(const Part* part) { return part->now != rest(part) ? rest(part) : isnan(part->last) ? full(part) : part->last; }

// "dim": all of it, then half, a fifth, a twentieth, and all of it again. What is off goes on. The same as in the simulator
// (cloud/brain/wires.ts).
const int DARKER[] = {100, 50, 20, 5};
inline bool dims(const Part* part) { return part->kind == "lights" || part->kind == "level"; }
inline double dimmed(Part* part) {
  if (isnan(part->bright)) part->bright = full(part);
  part->darker = part->now == rest(part) ? 0 : (part->darker + 1) % 4;
  const int share = DARKER[part->darker];
  if (part->kind != "lights") return part->bright * share / 100;
  uint32_t color = 0;
  for (int at = 0; at < 24; at += 8) {
    const uint32_t one = (uint32_t)part->bright >> at & 0xff;
    color |= (one ? max((uint32_t)1, (one * share + 50) / 100) : 0) << at;
  }
  return color;
}

// What goes with a sensor, "the knob sets the colour": what it does at so many percent. A light goes from red by green to
// blue and violet; or, with glow=1, gets as bright. The same as in the simulator (cloud/brain/wires.ts).
inline double followed(Part* part, int percent) {
  if (part->kind == "servo") return round(percent * 1.8);
  if (part->kind != "lights") return percent;
  if (part->is("glow")) {
    if (isnan(part->bright)) part->bright = full(part);
    uint32_t color = 0;
    for (int at = 0; at < 24; at += 8) color |= ((((uint32_t)part->bright >> at & 0xff) * percent + 50) / 100) << at;
    return color;
  }
  const int turn = percent * 3, less = 255 * (60 - abs(turn % 120 - 60)) / 60;
  const int red = turn < 60 ? 255 : turn < 120 ? less : turn < 240 ? 0 : less;
  const int green = turn < 60 ? less : turn < 180 ? 255 : turn < 240 ? less : 0;
  const int blue = turn < 120 ? 0 : turn < 180 ? less : 255;
  return (uint32_t)red << 16 | (uint32_t)green << 8 | blue;
}
// The sensor says this now. As it is switched on nothing moves: it goes with what changes. A knob at rest trembles a little.
inline bool follow(Part* part, double value) {
  const double low = part->is("low"), high = part->is("high", 100);
  if (isnan(value) || low == high) return false;
  const int percent = lround(100 * constrain((value - low) / (high - low), 0.0, 1.0)), was = part->went;
  if (was < 0) part->went = percent;
  if (was < 0 || percent == was || (abs(percent - was) < 2 && percent != 0 && percent != 100)) return false;
  part->went = percent, part->ends = 0;
  put(part, followed(part, percent), part->is("glow") != 0);
  return true;
}

// A color as #rrggbb, or by its name: the same names as in the Playground (cloud/design/play.ts). -1: it is none.
struct Named {
  const char* name;
  uint32_t color;
};
const Named COLORS[] = {{"red", 0xff0000}, {"green", 0x00ff00}, {"blue", 0x0000ff}, {"white", 0xffffff}, {"yellow", 0xffd000}, {"orange", 0xff7000}, {"purple", 0x9000ff}, {"violet", 0x7000ff},
                        {"pink", 0xff50a0}, {"cyan", 0x00ffff}, {"turquoise", 0x20e0c0}, {"warm", 0xffa040}, {"black", 0x000000}, {"off", 0x000000}, {"on", 0xffffff}};
inline double color_of(String said) {
  said.trim();
  said.toLowerCase();
  for (const Named& one : COLORS)
    if (said == one.name) return one.color;
  String digits = said.startsWith("0x") ? said.substring(2) : said[0] == '#' ? said.substring(1) : said;
  if (said[0] == '#' && digits.length() == 3) digits = String(digits[0]) + digits[0] + digits[1] + digits[1] + digits[2] + digits[2];
  char* end = nullptr;
  const unsigned long color = strtoul(digits.c_str(), &end, 16);
  return digits.length() == 6 && !*end ? (double)color : -1;
}
