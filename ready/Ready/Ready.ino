// The ready-made program: for a board with an ESP32 or an ESP32-S3, whose maker writes no code.
//
// The Playground puts it on the board through its USB cable, and gives it the Wi-Fi. What is wired to it is said in the
// chat: "the lamp is on pin 5". On a board of M5Stack it finds the screen, the microphone and the loudspeaker by itself.
//
// With code of your own you don't need it: the Code tab has a program for you, and ../../examples/arduino has more.
//
// Libraries: M5Unified, and the core of Espressif, 4.0 or later. How it is built: ../build.mjs.
#include <M5Unified.h>
#include <BLE.h>
#include <ESP_I2S.h>
#include <Preferences.h>
#include <WiFi.h>
#include <lgfx/v1/panel/Panel_GC9A01.hpp>
#include <lgfx/v1/panel/Panel_SSD1306.hpp>
#include <lgfx/v1/panel/Panel_ST7735.hpp>
#include <lgfx/v1/panel/Panel_ST7789.hpp>
#include <Chrysty.h>

#include <algorithm>
#include <atomic>
#include <mutex>
#include <vector>

const int BUTTON = 0;                      // BOOT, which every such board has: it begins a talk
const unsigned long HELD = 5000;           // held so long, it can be set up by Bluetooth again
const unsigned long OPEN = 5 * 60 * 1000;  // and for how long

struct Part;
chrysty::Product* device = nullptr;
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

// --- What is wired to it: one part a line, with a tab between its words ---
//
//   can     light   Turn the reading lamp on or off   switch    5                   flip=1
//   reads   water   Water left in the tank, in %      analog    34
//   tells   bell    Somebody rang the bell            button    4
//   sound                                             i2s       14,15,13,18,21,5
//   screen                                            gc9a01    12,11,10,9,8        turned=2

struct Part {
  String what, name, about, kind, more;
  int pins[8] = {-1, -1, -1, -1, -1, -1, -1, -1};
  bool was = false;
  unsigned long since = 0;
  // "seconds=2,to=90": one of them.
  double is(const char* of, double otherwise = 0) const {
    const int at = ("," + more).indexOf("," + String(of) + "=");
    return at < 0 ? otherwise : more.substring(at + strlen(of) + 1).toDouble();
  }
  bool has(const char* of) const { return ("," + more).indexOf("," + String(of) + "=") >= 0; }
};
std::vector<Part*> parts;  // they stay as long as the program: its functions keep them

String word(const String& line, int which) {
  int from = 0;
  while (which-- > 0) {
    from = line.indexOf('\t', from) + 1;
    if (!from) return "";
  }
  const int to = line.indexOf('\t', from);
  return line.substring(from, to < 0 ? line.length() : to);
}
void learn(const String& wires) {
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
Part* find(const char* what) {
  for (Part* part : parts)
    if (part->what == what) return part;
  return nullptr;
}
// Why it can't be on these pins, or "".
String trouble(const Part* part) {
  const bool gives = part->what == "can" || part->what == "screen";
  for (int i = 0; i < 8 && part->pins[i] >= 0; i++) {
    const int pin = part->pins[i];
#if CONFIG_IDF_TARGET_ESP32
    const bool own = (pin >= 6 && pin <= 11) || pin == 1 || pin == 3;  // its memory, and its cable
#else
    const bool own = (pin >= 26 && pin <= 32) || pin == 19 || pin == 20;
#endif
    if (own) return "the board needs pin " + String(pin) + " for itself. Take another one";
    if (!digitalPinIsValid(pin) || (gives && !digitalPinCanOutput(pin))) return "pin " + String(pin) + " of this board can't do that. Take another one";
  }
  const int channel = part->kind == "analog" ? digitalPinToAnalogChannel(part->pins[0]) : 0;
  if (channel < 0 || channel > 9) return "pin " + String(part->pins[0]) + " can't measure a voltage while the Wi-Fi is on. " + (CONFIG_IDF_TARGET[5] ? "Take one from 1 to 10" : "Take one from 32 to 39");
  return "";
}

// How a motor turns: 0 is still, 100 full speed, and less than 0 the other way. Its driver takes two pins.
void turn(int one, int other, double speed) {
  const int much = constrain((int)(fabs(speed) * 2.55), 0, 255);
  analogWrite(one, speed > 0 ? much : 0);
  analogWrite(other, speed < 0 ? much : 0);
}
// Small lights in a row, each with a chip of its own (WS2812). `color`: 0xRRGGBB.
void shine(const Part* part, uint32_t color) {
  std::vector<rmt_data_t> bits(24 * constrain((int)part->is("count", 1), 1, 150));
  const uint32_t sent = (color & 0xff00) << 8 | (color & 0xff0000) >> 8 | (color & 0xff);  // they take green first
  for (size_t i = 0; i < bits.size(); i++) {
    const bool one = sent >> (23 - i % 24) & 1;
    bits[i].level0 = 1, bits[i].duration0 = one ? 8 : 4, bits[i].level1 = 0, bits[i].duration1 = one ? 4 : 8;
  }
  if (rmtInit(part->pins[0], RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000)) rmtWrite(part->pins[0], bits.data(), bits.size(), 1000);
}
// Everything it moves goes through here. 0: it is still, or dark.
void put(const Part* part, double value) {
  const int* pins = part->pins;
  const bool flip = part->is("flip") != 0;
  if (part->kind == "switch") digitalWrite(pins[0], (value != 0) != flip);
  else if (part->kind == "level") analogWrite(pins[0], constrain((int)((flip ? 100 - value : value) * 2.55), 0, 255));
  else if (part->kind == "servo") ledcWrite(pins[0], (500 + constrain(flip ? 180 - value : value, 0, 180) * 2000 / 180) * 16384 / 20000);
  else if (part->kind == "motor") turn(pins[0], pins[1], flip ? -value : value);
  else if (part->kind == "lights") shine(part, (uint32_t)value);
}
void drive(const Part* part, double left, double right) {
  const double way = part->is("flip") ? -1 : 1;
  turn(part->pins[0], part->pins[1], left * way);
  turn(part->pins[2], part->pins[3], right * way);
}
// Waits so long; false when somebody said stop.
bool waits(chrysty::Call& call, double seconds) {
  for (const unsigned long from = millis(); millis() - from < seconds * 1000; delay(10))
    if (call.stopping()) return false;
  return true;
}

void add_can(Part* part, const char* name, const char* about) {
  const bool stays = part->is("stays") != 0;  // it may go on when the connection is lost: a lamp
  const double seconds = part->is("seconds");
  for (int i = 0; i < 4 && part->pins[i] >= 0; i++) pinMode(part->pins[i], OUTPUT);
  if (part->kind == "servo") ledcAttach(part->pins[0], 50, 14);
  else if (part->kind != "wheels") put(part, 0);
  auto more = [&](chrysty::Product::Can can) {
    can.moves(!stays || part->kind == "wheels").limit(constrain((int)seconds + 30, 90, 600));
    if (part->is("asks")) can.risky();
  };
  if (part->kind == "wheels") {
    more(device->can(name, about, {"way:forward|backward|left|right", "seconds:number?"}, [part](chrysty::Call& call) {
      const String way = call.text("way").c_str();
      const double speed = part->is("speed", 70);
      drive(part, way == "backward" || way == "left" ? -speed : speed, way == "backward" || way == "right" ? -speed : speed);
      waits(call, constrain(call.number("seconds", 1), 0.1, 60));
      drive(part, 0, 0);
    }));
  } else if (part->kind == "servo" && part->has("to")) {
    more(device->can(name, about, [part, seconds](chrysty::Call& call) {  // there, and back when it has a time
      put(part, part->is("to", 90));
      waits(call, seconds ? seconds : 0.5);
      if (seconds) put(part, part->is("from")), waits(call, 0.5);
    }));
  } else if (seconds) {
    more(device->can(name, about, [part, seconds](chrysty::Call& call) {  // on for so long: a pump, a bell
      put(part, part->kind == "lights" ? 0xffffff : 100);
      waits(call, seconds);
      put(part, 0);
    }));
  } else if (part->kind == "switch") {
    more(device->can(name, about, {"on:yes/no"}, [part](chrysty::Call& call) { put(part, call.yes("on")); }));
  } else if (part->kind == "lights") {
    more(device->can(name, about, {"color:text"}, [part](chrysty::Call& call) {
      const String color = call.text("color").c_str();
      char* end = nullptr;
      const unsigned long value = strtoul(color.c_str() + (color[0] == '#'), &end, 16);
      if (color.length() < 6 || *end) call.failed("the color is said as #rrggbb, like #ff8800");
      else put(part, value);
    }));
  } else {
    const char* arg = part->kind == "servo" ? "degrees" : part->kind == "motor" ? "speed" : "percent";
    more(device->can(name, about, {part->kind == "servo" ? "degrees:number" : part->kind == "motor" ? "speed:number" : "percent:number"},
                     [part, arg](chrysty::Call& call) { put(part, call.number(arg)); }));
  }
}
void add_reads(Part* part, const char* name, const char* about) {
  const int* pins = part->pins;
  const bool flip = part->is("flip") != 0;
  if (part->kind == "button") {
    pinMode(pins[0], flip ? INPUT_PULLDOWN : INPUT_PULLUP);
    device->reads(name, about, [pins, flip] { return digitalRead(pins[0]) == (flip ? HIGH : LOW); }, 0.2);
  } else if (part->kind == "analog") {
    device->reads(name, about, [pins, flip] {
      const long percent = constrain(lround(analogReadMilliVolts(pins[0]) / 33.0), 0L, 100L);
      return flip ? 100 - percent : percent;
    });
  } else if (part->kind == "distance") {
    pinMode(pins[0], OUTPUT), pinMode(pins[1], INPUT);
    device->reads(name, about, [pins]() -> double {  // in cm: how long its sound takes there and back
      digitalWrite(pins[0], HIGH);
      delayMicroseconds(10);
      digitalWrite(pins[0], LOW);
      const unsigned long took = pulseIn(pins[1], HIGH, 25000);
      return took ? (double)lround(took / 58.0) : NAN;
    }, 0.5);
  }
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
    if (part->what != "can" || part->is("stays") || trouble(part).length()) continue;
    if (part->kind == "wheels") drive(part, 0, 0);
    else if (part->kind != "servo") put(part, 0);
  }
}
// A button that tells something, at the moment it is pressed.
void look() {
  for (Part* part : parts) {
    if (part->what != "tells" || millis() - part->since < 50) continue;
    const bool now = digitalRead(part->pins[0]) == (part->is("flip") ? HIGH : LOW);
    if (now && !part->was) device->happened(part->name.c_str());
    if (now != part->was) part->was = now, part->since = millis();
  }
}

// --- Its voice ---

bool ready_made = false;  // a board of M5Stack: all its parts are known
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

// The most common small one isn't in M5GFX. After its reset it is nearly right by itself.
struct Panel_ILI9341 : public lgfx::Panel_LCD {
  Panel_ILI9341() { _cfg.memory_width = _cfg.panel_width = 240, _cfg.memory_height = _cfg.panel_height = 320; }

 protected:
  const uint8_t* getInitCommands(uint8_t listno) const override {
    static constexpr uint8_t list0[] = {CMD_SLPOUT, CMD_INIT_DELAY, 120, CMD_IDMOFF, 0, CMD_DISPON, CMD_INIT_DELAY, 100, 0xFF, 0xFF};
    return listno ? nullptr : list0;
  }
};

// One on wires. Its pins: SCK, MOSI, DC, CS, RST, light. Or, for a small one with two colors: SDA, SCL.
lgfx::LGFX_Device* wired(const Part* part) {
  static lgfx::LGFX_Device made;
  const int* pins = part->pins;
  const bool two = part->kind == "ssd1306" || part->kind == "sh1106";
  lgfx::Panel_Device* panel = nullptr;
  if (two) {
    static lgfx::Bus_I2C wires;
    auto to = wires.config();
    to.pin_sda = pins[0], to.pin_scl = pins[1], to.i2c_addr = part->is("address", 0x3C);
    wires.config(to);
    if (part->kind == "sh1106") panel = new lgfx::Panel_SH110x;
    else {
      auto* its = new lgfx::Panel_SSD1306;
      if (part->is("high") == 32) its->setComPins(0x02);
      panel = its;
    }
    panel->setBus(&wires);
  } else {
    static lgfx::Bus_SPI wires;
    auto to = wires.config();
    to.pin_sclk = pins[0], to.pin_mosi = pins[1], to.pin_dc = pins[2], to.freq_write = 40000000;
    wires.config(to);
    if (part->kind == "st7789") panel = new lgfx::Panel_ST7789;
    else if (part->kind == "st7735") panel = new lgfx::Panel_ST7735S;
    else if (part->kind == "ili9341") panel = new Panel_ILI9341;
    else panel = new lgfx::Panel_GC9A01;
    panel->setBus(&wires);
    if (pins[5] >= 0) pinMode(pins[5], OUTPUT), digitalWrite(pins[5], HIGH);
  }
  auto its = panel->config();
  if (!two) its.pin_cs = pins[3], its.pin_rst = pins[4], its.invert = part->is("invert", part->kind == "gc9a01" || part->kind == "st7789") != 0;
  its.panel_width = part->is("wide", its.panel_width), its.panel_height = part->is("high", part->kind == "st7789" ? 240 : its.panel_height);
  its.offset_x = part->is("x"), its.offset_y = part->is("y");
  panel->config(its);
  made.setPanel(panel);
  if (!made.init()) return nullptr;
  made.setRotation(part->is("turned", made.width() < made.height() ? 1 : 0));
  return &made;
}
void shows(const char* words) {
  if (!screen) return;
  screen->fillScreen(0);
  screen->setTextColor(0xffff);
  if (screen->width() < 200) screen->setFont(&fonts::Font2);
  else screen->setFont(&fonts::FreeSans12pt7b);
  screen->drawCenterString(words, screen->width() / 2, screen->height() / 2 - 12);
}
void draw(const uint16_t* dots, int y, int rows) { screen->pushImage(0, y, screen->width(), rows, dots); }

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
  tell("{\"is\":\"hello\",\"version\":\"" CHRYSTY_VERSION "\",\"chip\":" + quoted(ESP.getChipModel()) + ",\"known\":" + (ready_made ? "true" : "false") +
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
  chrysty_language(device->c(), "ready");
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
  if (!screen && its && !trouble(its).length()) screen = wired(its);
  if (!ready_made) pinMode(BUTTON, INPUT_PULLUP);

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
  else pressed = digitalRead(BUTTON) == LOW;
  if (pressed && !was_pressed) pressed_at = millis(), was_held = false;
  if (pressed && !was_held && !open_until && millis() - pressed_at > HELD) was_held = true, memory.putBool("open", true), again = true;
  if (!pressed && was_pressed && !was_held && device) device->talk();
  was_pressed = pressed;
  if (open_until && kept("wifi").length() && millis() > open_until) again = true;  // it can't any longer
  if (again) delay(300), ESP.restart();
  delay(10);
}
