// The screen that is wired to the board: one with colors on SPI, or a small one with two colors on two wires.
#pragma once
#include <M5GFX.h>
#include <lgfx/v1/panel/Panel_GC9A01.hpp>
#include <lgfx/v1/panel/Panel_SSD1306.hpp>
#include <lgfx/v1/panel/Panel_ST7735.hpp>
#include <lgfx/v1/panel/Panel_ST7789.hpp>

#include "Parts.h"

// Whether it hangs on two wires: whoever draws there, or measures there, waits for the other.
inline bool on_two_wires(const Part* part) { return part && (part->kind == "ssd1306" || part->kind == "sh1106"); }

// Rows of a picture, as they go onto it. One on two wires has only two colors: left alone, it makes a pattern of dots out of
// all the others, and on so few that looks like dirt. So what differs from the background, which begins each row, has the
// one color, and the rest the other.
inline void put(lgfx::LGFX_Device* screen, bool two, const uint16_t* dots, int y, int rows) {
  const int wide = screen->width();
  if (!two) return screen->pushImage(0, y, wide, rows, dots);
  const auto light = [](uint16_t dot) { return (dot >> 11) + (dot >> 5 & 63) + (dot & 31); };  // 0 to 125
  static uint16_t row[160];
  screen->startWrite();
  for (int i = 0; i < rows; i++, dots += wide) {
    const int back = light(dots[0]);
    for (int x = 0; x < wide && x < 160; x++) row[x] = (abs(light(dots[x]) - back) > 32) == (back < 63) ? 0xFFFF : 0;
    screen->pushImage(0, y + i, wide, 1, row);
  }
  screen->endWrite();
}

// The most common small one isn't in M5GFX. After its reset it is nearly right by itself: only its rows run the wrong way,
// and that would mirror it. Then it counts its turns like the others here, from the picture that stands on its head.
struct Panel_ILI9341 : public lgfx::Panel_LCD {
  Panel_ILI9341() { _cfg.memory_width = _cfg.panel_width = 240, _cfg.memory_height = _cfg.panel_height = 320; }

 protected:
  const uint8_t* getInitCommands(uint8_t listno) const override {
    static constexpr uint8_t list0[] = {CMD_SLPOUT, CMD_INIT_DELAY, 120, 0xB6, 2, 0x0A, 0xC2, CMD_IDMOFF, 0, CMD_DISPON, CMD_INIT_DELAY, 100, 0xFF, 0xFF};
    return listno ? nullptr : list0;
  }
};

// One on wires. Its pins: SCK, MOSI, DC, CS, RST, light. Or, for a small one with two colors: SDA, SCL.
inline lgfx::LGFX_Device* wired(const Part* part) {
  static lgfx::LGFX_Device made;
  const int* pins = part->pins;
  const bool two = part->kind == "ssd1306" || part->kind == "sh1106";
  lgfx::Panel_Device* panel = nullptr;
  if (two) {
    // Sensors with a language of their own may hang on the same two wires: then it uses the port that is open for them.
    for (const Part* one : parts)
      if (one->what == "reads" && one->kind != "button" && one->kind != "distance" && !on_volts(one->kind)) {
        port(pins[0], pins[1]);
        break;
      }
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
  // The memory of an SH1106 is wider than its glass, which begins at the third column.
  its.offset_x = part->is("x", part->kind == "sh1106" ? 2 : 0), its.offset_y = part->is("y");
  // How much of its memory an ST7735 uses is decided by how it is wired inside: a square glass has a square one.
  if (part->kind == "st7735") its.memory_width = its.offset_x ? 132 : 128, its.memory_height = its.panel_height == 128 ? 132 : its.offset_y ? 162 : 160;
  panel->config(its);
  made.setPanel(panel);
  if (!made.init()) return nullptr;
  // A small one on two wires stands upright with 2; one with colors that stands is laid, so that a face has room on it.
  made.setRotation(part->is("turned", two ? 2 : made.width() < made.height() ? 1 : 0));
  return &made;
}
