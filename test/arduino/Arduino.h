// What the sketches use of a chip, for this computer: so that they are checked, and run, with no board. The names and what
// they take are those of Arduino's core for the ESP32; what they do here is nothing.
#pragma once
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>

#define HIGH 1
#define LOW 0
#define INPUT 1
#define OUTPUT 3
#define INPUT_PULLUP 5
#define constrain(value, low, high) ((value) < (low) ? (low) : ((value) > (high) ? (high) : (value)))
using std::max;
using std::min;
typedef uint8_t byte;
// The names a plain ESP32 has for its pins: a sketch that gives one of them again doesn't compile there, nor here.
static const uint8_t TX = 1, RX = 3, SDA = 21, SCL = 22, SS = 5, MOSI = 23, MISO = 19, SCK = 18, A0 = 36, A3 = 39, A4 = 32, A5 = 33, DAC1 = 25, DAC2 = 26;

// Not a std::string: a sketch that mixes the two is found here, as it is there.
class String {
 public:
  String(const char* words = "") : words_(words ? words : "") {}
  explicit String(int number) : words_(std::to_string(number)) {}
  explicit String(double number, unsigned int digits = 2) {
    char out[40];
    std::snprintf(out, sizeof out, "%.*f", static_cast<int>(digits), number);
    words_ = out;
  }
  const char* c_str() const { return words_.c_str(); }
  unsigned int length() const { return static_cast<unsigned int>(words_.size()); }
  long toInt() const { return std::atol(words_.c_str()); }
  bool operator==(const char* other) const { return words_ == other; }
  bool operator==(const String& other) const { return words_ == other.words_; }
  bool operator!=(const char* other) const { return words_ != other; }
  friend String operator+(const String& one, const String& other) { return String((one.words_ + other.words_).c_str()); }

 private:
  std::string words_;
};

struct {
  void begin(unsigned long) {}
  void println(const char* words = "") { std::printf("%s\n", words); }
  void println(const String& words) { println(words.c_str()); }
  size_t printf(const char* format, ...) {
    va_list given;
    va_start(given, format);
    const int length = std::vprintf(format, given);
    va_end(given);
    std::fflush(stdout);
    return static_cast<size_t>(length);
  }
} Serial;

inline uint32_t millis() { return static_cast<uint32_t>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); }
inline void delay(uint32_t ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
inline long map(long value, long low, long high, long to_low, long to_high) { return (value - low) * (to_high - to_low) / (high - low) + to_low; }
// Nothing is wired: a pin with a pull-up (a button that nobody presses) reads HIGH, any other one LOW.
inline bool& pulled_up(uint8_t pin) {
  static bool pins[256];
  return pins[pin];
}
inline void pinMode(uint8_t pin, uint8_t mode) { pulled_up(pin) = mode == INPUT_PULLUP; }
inline void digitalWrite(uint8_t, uint8_t) {}
inline int digitalRead(uint8_t pin) { return pulled_up(pin) ? HIGH : LOW; }
inline uint16_t analogRead(uint8_t) { return 2000; }
inline uint32_t analogReadMilliVolts(uint8_t) { return 1600; }
inline float temperatureRead() { return 41.5f; }
inline void analogWrite(uint8_t, int) {}
inline uint32_t touchRead(uint8_t) { return 60; }
inline bool ledcAttach(uint8_t, uint32_t, uint8_t) { return true; }
inline bool ledcWrite(uint8_t, uint32_t) { return true; }
inline void shiftOut(uint8_t, uint8_t, uint8_t, uint8_t) {}
inline void delayMicroseconds(uint32_t) {}
inline void noInterrupts() {}
inline void interrupts() {}
