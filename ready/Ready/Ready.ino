// The ready-made program: for a board with an ESP32 or an ESP32-S3, whose maker writes no code.
//
// The Playground puts it on the board through its USB cable, and gives it the Wi-Fi. What is wired to it is said in the
// chat: "the lamp is on pin 5". On a board of M5Stack it finds the screen, the microphone and the loudspeaker by itself.
//
// With code of your own you don't need it: the Code tab has a program for you, and ../../examples/arduino has more.
//
// Libraries: those in ../libraries.txt, and the core of Espressif, 4.0 or later. How it is built: ../build.mjs.
#include <M5Unified.h>
#include <BLE.h>
#include <ESP_I2S.h>
#include <Preferences.h>
#include <WiFi.h>
#include <Chrysty.h>

#include <algorithm>
#include <atomic>
#include <functional>
#include <mutex>
#include <vector>

#include "Parts.h"   // what is wired to it, and how it is read
#include "Moves.h"   // what it switches, lights up and moves
#include "Screen.h"  // the screen on wires

// What this program knows grows with time, and the version of the kit says nothing about it. One more here, and the page
// offers the new program to every board that has an older one (READY in cloud/brain/wires.ts).
#define KNOWS "2"

const int BUTTON = 0;                      // BOOT, which every such board has: it begins a talk
const unsigned long HELD = 5000;           // held so long, it can be set up by Bluetooth again
const unsigned long OPEN = 5 * 60 * 1000;  // and for how long

chrysty::Product* device = nullptr;
bool ready_made = false;  // a board of M5Stack: all its parts are known
bool has_button = true;   // no part hangs on the pin of its button: a lamp there that is off would look like a held button
Preferences memory;  // what it was told: it is there again after a power cut

String kept(const char* name) {
  std::vector<char> words(memory.getBytesLength(name) + 1, 0);
  if (words.size() > 1) memory.getBytes(name, words.data(), words.size() - 1);
  return String(words.data());
}
// Its memory wears out: the same is never written twice.
void keep(const char* name, const String& words) {
  if (kept(name) == words) return;
  if (words.length()) memory.putBytes(name, words.c_str(), words.length());
  else memory.remove(name);
}

std::mutex shining;  // a light is switched on by its function, and off by the loop
std::mutex asking;   // a sensor is asked for the line, and for what goes with it
// Waits so long; false when somebody said stop.
bool waits(chrysty::Call& call, double seconds) {
  for (const unsigned long from = millis(); millis() - from < seconds * 1000; delay(10))
    if (call.stopping()) return false;
  return true;
}

// A rule may say a word in the place of a value. "toggle": "the button switches the lamp on, and off again". "dim": "each
// press makes it darker". True: it was one of them.
bool in_turn(Part* part, chrysty::Call& call, const char* arg) {
  const String said = call.text(arg);
  if (said == "toggle") put(part, over(part), true);
  else if (said == "dim" && dims(part)) put(part, dimmed(part), true);
  else return false;
  return true;
}

// What it is told each time, by `value`; and for how long, when somebody says so: then it is as it was before. What moves
// waits here for its end, and Stop ends it; a light goes on by itself.
void told(Part* part, chrysty::Call& call, const char* arg, std::function<double()> value) {
  const double seconds = constrain(call.number("seconds", 0), 0, 1000000);
  const bool stays = part->is("stays") != 0;
  double before;
  {
    std::lock_guard<std::mutex> one(shining);
    before = part->ends ? part->before : part->now;
    if (!in_turn(part, call, arg)) {
      const double now = value();
      if (isnan(now)) return;
      put(part, now);
    }
    part->ends = 0;
    if (seconds > 0 && stays) part->before = before, part->ends = max(1UL, millis() + (unsigned long)(seconds * 1000));
  }
  if (seconds > 0 && !stays && waits(call, min(seconds, 560.0))) put(part, before, true);
}
// It drives around by itself until its time is over, or somebody says stop. Its eyes are asked one after the other: each waits
// for its own echo.
void roam(Part* part, chrysty::Call& call, double seconds) {
  Part* eyes[3] = {};
  for (Part* one : parts)
    if (one->what == "reads" && one->number && one->is("side") >= 1 && one->is("side") <= 3) eyes[(int)one->is("side") - 1] = one;
  if (!eyes[0]) {
    call.failed("it has no distance sensor that looks to the front");
    return;
  }
  Roaming state;
  const double fast = part->is("speed", 70) / 0.7;
  const unsigned long from = millis();
  for (unsigned long last = from; millis() - from < seconds * 1000 && !call.stopping();) {
    double far[3] = {NAN, NAN, NAN};
    for (int i = 0; i < 3; i++) {
      if (!eyes[i]) continue;
      std::lock_guard<std::mutex> one(asking);
      far[i] = eyes[i]->number();
    }
    const unsigned long now = millis();
    const Wheels wheels = roams(state, far[0], far[1], far[2], eyes[1] && eyes[2], (now - last) / 1000.0);
    last = now;
    if (call.stopping()) break;
    drive(part, wheels.left * fast, wheels.right * fast);
    delay(20);
  }
  drive(part, 0, 0);
}
void add_can(Part* part, const char* name, const char* about) {
  const bool stays = part->is("stays") != 0;  // it may go on when the connection is lost: a lamp
  const double seconds = part->is("seconds");
  ready_to_move(part);
  auto more = [&](chrysty::Product::Can can) {
    can.moves(!stays || part->kind == "wheels").limit(part->kind == "wheels" ? 600 : seconds ? constrain((int)seconds + 30, 90, 600) : 600);
    if (part->is("asks")) can.risky();
  };
  if (part->kind == "wheels") {
    more(device->can(name, about, {"way:forward|backward|left|right|roam", "seconds:number?"}, [part](chrysty::Call& call) {
      const String way = call.text("way").c_str();
      if (way == "roam") return roam(part, call, constrain(call.number("seconds", 570), 0.1, 570));
      const double speed = part->is("speed", 70);
      drive(part, way == "backward" || way == "left" ? -speed : speed, way == "backward" || way == "right" ? -speed : speed);
      waits(call, constrain(call.number("seconds", 1), 0.1, 60));
      drive(part, 0, 0);
    }));
  } else if (part->kind == "servo" && part->has("to")) {
    more(device->can(name, about, [part, seconds](chrysty::Call& call) {  // there, and back when it has a time
      put(part, part->is("to", 90));
      waits(call, seconds ? seconds : 0.5);
      if (seconds) put(part, part->is("from", rest(part))), waits(call, 0.5);
    }));
  } else if (seconds && stays) {
    // It goes off by itself, and meanwhile the device does other things. Called again, its time begins anew.
    more(device->can(name, about, [part, seconds](chrysty::Call&) {
      std::lock_guard<std::mutex> one(shining);
      put(part, full(part));
      part->before = rest(part);
      part->ends = max(1UL, millis() + (unsigned long)(seconds * 1000));
    }));
  } else if (seconds) {
    more(device->can(name, about, [part, seconds](chrysty::Call& call) {  // what moves, for so long: a pump, a wheel that gives out food
      put(part, full(part));
      waits(call, seconds);
      put(part, rest(part));
    }));
  } else if (part->kind == "switch") {
    more(device->can(name, about, {"on:yes/no", "seconds:number?"}, [part](chrysty::Call& call) { told(part, call, "on", [&] { return (double)call.yes("on"); }); }));
  } else if (part->kind == "lights") {
    more(device->can(name, about, {"color:text", "seconds:number?"}, [part](chrysty::Call& call) {
      told(part, call, "color", [&] {
        const double color = color_of(call.text("color").c_str());
        if (color < 0) call.failed("the color is said as #rrggbb, like #ff8800");
        return color < 0 ? NAN : color;
      });
    }));
  } else {
    const char* arg = part->kind == "servo" ? "degrees" : part->kind == "motor" ? "speed" : "percent";
    more(device->can(name, about, {part->kind == "servo" ? "degrees:number" : part->kind == "motor" ? "speed:number" : "percent:number", "seconds:number?"},
                     [part, arg](chrysty::Call& call) { told(part, call, arg, [&] { return call.number(arg); }); }));
  }
}
void add_reads(Part* part, const char* name, const char* about) {
  const Reading its = reading_of(part, ready_made ? 1 : 2);  // M5's own parts have the second port
  if (its.yes) device->reads(name, about, its.yes, its.every);
  part->number = its.number, part->every = its.every;
  if (its.number) device->reads(name, about, [its, part] {
    std::lock_guard<std::mutex> one(asking);
    const double now = its.number();
    if (its.sensor && its.sensor->why.length() && !its.sensor->told) its.sensor->told = true, chrysty_say(device->c(), ("reads \"" + part->name + "\": " + its.sensor->why).c_str());
    return now;
  }, its.every);
}
void add(Part* part) {
  const char *name = part->name.c_str(), *about = part->about.c_str();
  const std::string why = trouble(part).c_str();
  if (why.length()) Serial.printf("chrysty: %s: %s\n", part->name.length() ? name : part->what.c_str(), why.c_str());
  // What can't be says why: where it is tried, and where it is read.
  if (part->what == "can") why.length() ? (void)device->can(name, about, [why](chrysty::Call& call) { call.failed(why); }) : add_can(part, name, about);
  else if (part->what == "reads") why.length() ? (void)device->reads(name, about, [why] { return why; }, 60) : add_reads(part, name, about);
  else if (part->what == "tells") {
    if (!why.length()) pinMode(part->pins[0], part->is("flip") ? INPUT_PULLDOWN : INPUT_PULLUP);
    device->tells(name, about);
  }
}
// What moves is still again: somebody said stop, or the line is gone.
void still() {
  for (Part* part : parts) {
    if (part->what == "can" && !part->is("stays") && !trouble(part).length()) hold(part), part->went = -1;
  }
}
// "The knob turns the arm": a knob is looked at twenty times a second, the weather now and then. What moves does it only
// while the line is there, where Stop works.
void go_with(Part* part) {
  if (!part->is("stays") && !device->connected()) {
    part->went = -1;
    return;
  }
  Part* by = nullptr;
  int left = part->is("follows");
  for (Part* one : parts)
    if (one->what == "reads" && !left--) by = one;
  if (!by || !by->number || millis() - part->looked < (on_volts(by->kind) ? 50 : by->every * 1000)) return;
  part->looked = millis();
  double now;
  {
    std::lock_guard<std::mutex> one(asking);
    now = by->number();
  }
  std::lock_guard<std::mutex> one(shining);
  follow(part, now);
}
// A button that tells something, at the moment it is pressed; and a light whose time is over.
void look() {
  // What goes on moving after its function is over is stopped as well when the line goes quiet: so the device has to know it.
  static bool moving = false;
  bool now_moving = false;
  for (Part* part : parts) now_moving |= goes_on(part);
  if (now_moving != moving) device->moving(moving = now_moving);
  for (Part* part : parts) {
    if (part->ends) {
      std::lock_guard<std::mutex> one(shining);
      if (part->ends && (long)(millis() - part->ends) >= 0) part->ends = 0, put(part, part->before, true);
    }
    if (part->what == "can" && part->has("follows")) go_with(part);
    if (part->what != "tells" || millis() - part->since < 50) continue;
    const bool now = digitalRead(part->pins[0]) == (part->is("flip") ? HIGH : LOW);
    if (now && !part->was) device->happened(part->name.c_str());
    if (now != part->was) part->was = now, part->since = millis();
  }
}

// --- Its voice ---

I2SClass microphone, loudspeaker;

// On such a board one port serves both: the one that isn't used is switched off.
size_t listen_there(int16_t* sound, size_t count) {
  static int16_t heard[2][320];
  static int next = 0;
  for (int i = M5.Mic.isRunning() ? 1 : 0; i < 2; i++) {  // one piece is always asked for ahead: nothing is lost
    if (!M5.Mic.isRunning()) M5.Speaker.end(), M5.Mic.begin();
    if (!M5.Mic.record(heard[next], count, 16000)) return 0;
    next = !next;
  }
  while (M5.Mic.isRecording() > 1) delay(1);
  memcpy(sound, heard[next], count * 2);
  return count;
}
void play_there(const int16_t* sound, size_t count) {
  static int16_t said[4][320];  // it plays from here, after this has come back
  static int next = 0;
  if (!M5.Speaker.isRunning()) M5.Mic.end(), M5.Speaker.begin();
  memcpy(said[next], sound, count * 2);
  M5.Speaker.playRaw(said[next], count, 16000, false, 1, 0);
  next = (next + 1) % 4;
}
// On wires: a microphone like the INMP441, and an amplifier like the MAX98357.
size_t listen_here(int16_t* sound, size_t count) {
  int32_t wide[80];
  const size_t got = microphone.readBytes((char*)wide, (count < 80 ? count : 80) * 4) / 4;
  for (size_t i = 0; i < got; i++) sound[i] = constrain(wide[i] >> 14, -32768, 32767);
  return got;
}
void play_here(const int16_t* sound, size_t count) {
  static int16_t both[640];
  for (size_t i = 0; i < count; i++) both[2 * i] = both[2 * i + 1] = sound[i];
  loudspeaker.write((const uint8_t*)both, count * 4);
}
bool talks() { return ready_made ? M5.Mic.isEnabled() && M5.Speaker.isEnabled() : find("sound") != nullptr; }
void voice() {
  if (!talks()) return;
  if (ready_made) {
    M5.Speaker.setVolume(160);
    device->hears(listen_there);
    device->speaks(play_there);
    return;
  }
  const int* pins = find("sound")->pins;
  microphone.setPins(pins[0], pins[1], -1, pins[2]);
  loudspeaker.setPins(pins[3], pins[4], pins[5]);
  if (!microphone.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT)) return;
  if (!loudspeaker.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO)) return;
  device->hears(listen_here);
  device->speaks(play_here);
}

// --- Its screen ---

lgfx::LGFX_Device* screen = nullptr;

bool shares = false;  // it hangs on two wires, where sensors may hang too
void shows(const char* words) {
  if (!screen) return;
  std::unique_lock<std::recursive_mutex> one(on_wires, std::defer_lock);
  if (shares) one.lock();
  screen->fillScreen(0);
  screen->setTextColor(0xffff);
  if (screen->width() < 200) screen->setFont(&fonts::Font2);
  else screen->setFont(&fonts::FreeSans12pt7b);
  screen->drawCenterString(words, screen->width() / 2, screen->height() / 2 - 12);
}
void draw(const uint16_t* dots, int y, int rows) {
  std::unique_lock<std::recursive_mutex> one(on_wires, std::defer_lock);
  if (shares) one.lock();
  put(screen, shares, dots, y, rows);
}

// --- The page that sets it up: a line each way, through its cable or by Bluetooth ---
//
//   chrysty hello                                       what it is, and how it is
//   chrysty networks                                    the Wi-Fi networks that it sees
//   chrysty join wifi=…&password=…&code=…&line=…        goes there, and keeps all of it. No Wi-Fi: the one it knows
//   chrysty forget                                      it is new again
//
// It answers with {"chrysty": {…}}, and says so again by itself when something changes.

struct Door {
  Stream* at;
  String line;
};
std::vector<Door> doors;
BLEStream bluetooth(1024);
unsigned long open_until = 0;  // for how long it can be set up by Bluetooth; 0: it can't

std::mutex talk;                   // `said` comes from the threads of the kit
String said;                       // the last thing the kit said about its connection
String state = "new";              // joining, joined, connected, failed
String why;                        // password, not_found, no_answer: when it failed
String joins, net, key;            // what it was given, until it is there; and the Wi-Fi of it
int tries = 0;
unsigned long joins_until = 0;
std::atomic<int> refused{0};
std::atomic<bool> again{false};    // it is to start again, with what it knows now

String quoted(const String& words) {
  String out = "\"";
  for (size_t i = 0; i < words.length(); i++) {
    if (words[i] == '"' || words[i] == '\\') out += '\\';
    out += (uint8_t)words[i] < 32 ? ' ' : words[i];
  }
  return out + "\"";
}
void tell(const String& what) {
  const String line = "{\"chrysty\":" + what + "}\n";
  for (Door& door : doors) door.at->write((const uint8_t*)line.c_str(), line.length());
}
void hello() {
  String last;
  {
    std::lock_guard<std::mutex> one(talk);
    last = said;
  }
  tell("{\"is\":\"hello\",\"version\":\"" CHRYSTY_VERSION "\",\"knows\":" KNOWS ",\"chip\":" + quoted(ESP.getChipModel()) + ",\"known\":" + (ready_made ? "true" : "false") +
       ",\"screen\":" + (screen ? "[" + String(screen->width()) + "," + String(screen->height()) + "]" : String("null")) + ",\"talks\":" + (talks() ? "true" : "false") +
       ",\"wifi\":" + quoted(kept("wifi")) + ",\"state\":" + quoted(state) + ",\"why\":" + quoted(why) + ",\"said\":" + quoted(last) +
       ",\"name\":" + quoted(device ? device->name().c_str() : "") + "}");
}
void networks() {
  if (WiFi.status() != WL_CONNECTED) WiFi.disconnect();
  const int count = WiFi.scanNetworks();
  std::vector<String> seen;
  String all;
  for (int i = 0; i < count && seen.size() < 20; i++) {  // the strongest comes first
    const String name = WiFi.SSID(i);
    if (name == "" || WiFi.encryptionType(i) == WIFI_AUTH_ENTERPRISE || std::find(seen.begin(), seen.end(), name) != seen.end()) continue;
    seen.push_back(name);
    all += String(all.length() ? "," : "") + "{\"name\":" + quoted(name) + ",\"strength\":" + String((long)WiFi.RSSI(i)) + ",\"open\":" + (WiFi.encryptionType(i) == WIFI_AUTH_OPEN ? "true}" : "false}");
  }
  WiFi.scanDelete();
  tell("{\"is\":\"networks\",\"networks\":[" + all + "]}");
}
// One value of "wifi=My%20home&password=…".
String value(const String& all, const char* name) {
  int at = ("&" + all).indexOf("&" + String(name) + "=");
  if (at < 0) return "";
  at += strlen(name) + 1;
  int end = all.indexOf('&', at);
  if (end < 0) end = all.length();
  String out;
  for (int i = at; i < end; i++) {
    if (all[i] == '%') out += (char)strtol(all.substring(i + 1, i + 3).c_str(), nullptr, 16), i += 2;
    else out += all[i];
  }
  return out;
}
void go() {
  refused = 0;
  WiFi.disconnect();
  WiFi.begin(net.c_str(), key.c_str());
}
void asked(const String& what) {
  if (what == "hello") hello();
  else if (what == "networks") networks();
  else if (what == "forget") {
    Preferences kit;  // its key, too: it is nobody's any more
    if (kit.begin("chrysty")) kit.clear(), kit.end();
    memory.clear();
    tell("{\"is\":\"forgotten\"}");
    again = true;
  } else if (what.startsWith("join ")) {
    joins = what.substring(5);
    net = value(joins, "wifi"), key = value(joins, "password");
    if (!net.length()) net = kept("wifi"), key = kept("password");
    state = "joining", why = "", tries = 0, joins_until = millis() + 30000;
    go();
    hello();
  }
}
void hear() {
  for (Door& door : doors) {
    while (door.at->available()) {
      const char c = door.at->read();
      if (c != '\n' && c != '\r') {
        if (door.line.length() < 12000) door.line += c;
        continue;
      }
      const String line = door.line;
      door.line = "";
      if (line.startsWith("chrysty ")) asked(line.substring(8));
    }
  }
}
// It was given a Wi-Fi: is it there? Then it keeps it, and starts again with all it was told.
void joined() {
  if (!joins.length()) return;
  if (WiFi.status() == WL_CONNECTED) {
    keep("wifi", net), keep("password", key);
    for (const char* one : {"code", "line", "about", "wires"}) keep(one, value(joins, one));
    joins = "", state = "joined";
    hello();
    again = true;
  } else if (refused && ++tries < 3) {  // the first no isn't always the last word
    delay(500);
    go();
  } else if (refused || millis() > joins_until) {
    joins = "", state = "failed", why = refused == 1 ? "password" : refused == 2 ? "not_found" : "no_answer";
    WiFi.disconnect();
    hello();
  }
}

// --- All of it together ---

void begin_device() {
  const String about = kept("about");
  device = new chrysty::Product(about.length() ? about.c_str() : "A device");
  chrysty_language(device->c(), "ready/" KNOWS);
  device->log([](const std::string& words) {
    Serial.printf("chrysty: %s\n", words.c_str());
    std::lock_guard<std::mutex> one(talk);
    said = words.c_str();
  });
  // Its maker said something else is wired to it: it begins again with that.
  chrysty_on_wires(device->c(), [](const char* wires, void*) {
    if (kept("wires") == wires) return;
    keep("wires", wires);
    again = true;
  }, nullptr);
  for (Part* part : parts) add(part);
  device->onStop(still);
  voice();
  if (screen) screen->setSwapBytes(true), device->face(screen->width(), screen->height(), draw);
  device->code(kept("code").c_str(), kept("line").c_str());
  device->start();
}

void setup() {
  Serial.setTxBufferSize(2048);
  Serial.setRxBufferSize(2048);
  Serial.begin(115200);
  doors.push_back({&Serial, ""});
#if ARDUINO_USB_CDC_ON_BOOT  // two plugs: the one of the chip itself, and one with a chip in between
  Serial.setTxTimeoutMs(50);
  Serial0.setRxBufferSize(2048);
  Serial0.begin(115200);
  doors.push_back({&Serial0, ""});
#endif
  memory.begin("ready");
  learn(kept("wires"));

  // A board of M5Stack is looked for once: that asks its pins, and on another board something may be wired there.
  const int board = memory.getInt("board", -1);
  if (board != 0) {
    auto config = M5.config();
    config.internal_imu = config.internal_rtc = false;
    M5.begin(config);
    ready_made = M5.getBoard() != m5::board_t::board_unknown;
    if (board < 0) memory.putInt("board", ready_made ? 1 : 0);
    if (ready_made && M5.Display.width() > 0) screen = &M5.Display;
  }
  const Part* its = find("screen");
  if (!screen && its && !trouble(its).length()) screen = wired(its), shares = on_two_wires(its);
  for (const Part* part : parts) has_button &= std::find(std::begin(part->pins), std::end(part->pins), BUTTON) == std::end(part->pins);
  if (!ready_made && has_button) pinMode(BUTTON, INPUT_PULLUP);

  WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t info) {
    const uint8_t reason = info.wifi_sta_disconnected.reason;
    if (reason == WIFI_REASON_NO_AP_FOUND) refused = 2;
    else if (reason == WIFI_REASON_AUTH_EXPIRE || reason == WIFI_REASON_AUTH_FAIL || reason == WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT || reason == WIFI_REASON_HANDSHAKE_TIMEOUT) refused = 1;
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.mode(WIFI_STA);
  // Its button was held: it can be set up by Bluetooth, for some minutes.
  const bool opens = memory.getBool("open", false);
  if (opens) memory.remove("open");
  const String wifi = kept("wifi");
  if (wifi.length() && !opens) {
    state = "joined";
    WiFi.begin(wifi.c_str(), kept("password").c_str());
    begin_device();
  } else {
    shows("Connect me in Chrysty");
    if (bluetooth.begin("Chrysty " + WiFi.macAddress().substring(12))) doors.push_back({&bluetooth, ""});
    open_until = millis() + OPEN;
  }
  hello();
}

void loop() {
  static bool was_there = false, was_pressed = false, was_held = false;
  static unsigned long pressed_at = 0;
  hear();
  joined();
  if (device) {
    const bool there = device->connected();
    if (there != was_there && !joins.length()) state = there ? "connected" : "joined", hello();
    was_there = there;
    look();
  }
  // Its button: a talk begins, or is over. Held: it can be set up again.
  bool pressed = false;
  if (ready_made) M5.update(), pressed = M5.BtnA.isPressed() || M5.Touch.getDetail().isPressed();
  else pressed = has_button && digitalRead(BUTTON) == LOW;
  if (pressed && !was_pressed) pressed_at = millis(), was_held = false;
  if (pressed && !was_held && !open_until && millis() - pressed_at > HELD) was_held = true, memory.putBool("open", true), again = true;
  if (!pressed && was_pressed && !was_held && device) device->talk();
  was_pressed = pressed;
  if (open_until && kept("wifi").length() && millis() > open_until) again = true;  // it can't any longer
  if (again) delay(300), ESP.restart();
  delay(10);
}
