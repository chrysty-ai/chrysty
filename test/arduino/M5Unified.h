// What the example "Face" uses of M5Unified. Its microphone is silent, at its pace, and its screen says how big the mouth is.
#pragma once
#include "Arduino.h"
struct M5Pretend {
  struct {
    bool begin() { return runs = true; }
    void end() { runs = false, waiting = 0; }
    bool isRunning() const { return runs; }
    size_t isRecording() {
      if (waiting) std::this_thread::sleep_for(std::chrono::milliseconds(20)), waiting--;
      return waiting;
    }
    bool record(int16_t* sound, size_t count, uint32_t, bool = false) { std::memset(sound, 0, count * 2), waiting++; return runs; }
    bool runs = false;
    size_t waiting = 0;
  } Mic;
  struct {
    bool begin() { return runs = true; }
    void end() { runs = false; }
    bool isRunning() const { return runs; }
    void setVolume(uint8_t) {}
    bool playRaw(const int16_t*, size_t, uint32_t = 44100, bool = false, uint32_t = 1, int = -1, bool = false) { return runs; }
    bool runs = false;
  } Speaker;
  struct {
    int32_t width() const { return 320; }
    int32_t height() const { return 240; }
    void setSwapBytes(bool swap) { swaps = swap; }
    void pushImage(int32_t x, int32_t y, int32_t w, int32_t h, const uint16_t* dots) {
      if (!swaps || x || w != 320 || y < 0 || y + h > 240) std::printf("a wrong picture\n");
      else std::memcpy(shown + y * 320, dots, w * h * sizeof *dots);
      int size = 0;  // the dots of its lower part that are no background
      for (int i = 320 * 140; i < 320 * 240; i++) size += shown[i] != shown[0];
      if (size != mouth) std::printf("its mouth: %d\n", mouth = size), std::fflush(stdout);
    }
    bool swaps = false;
    int mouth = -1;
    uint16_t shown[320 * 240] = {};
  } Display;
  struct {
    struct Detail { bool wasPressed() const { return false; } };
    Detail getDetail(size_t = 0) const { return Detail(); }
  } Touch;
  void begin() {}
  void update() {}
} M5;
