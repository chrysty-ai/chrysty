// The class of Arduino's core that a microphone and an amplifier are read and written with. Here: silence, at its pace.
#pragma once
#include "Arduino.h"
typedef enum { I2S_MODE_STD, I2S_MODE_TDM, I2S_MODE_PDM_TX, I2S_MODE_PDM_RX } i2s_mode_t;
typedef enum { I2S_DATA_BIT_WIDTH_16BIT = 16, I2S_DATA_BIT_WIDTH_32BIT = 32 } i2s_data_bit_width_t;
typedef enum { I2S_SLOT_MODE_MONO = 1, I2S_SLOT_MODE_STEREO = 2 } i2s_slot_mode_t;
typedef enum { I2S_ROLE_MASTER, I2S_ROLE_SLAVE } i2s_role_t;
enum { I2S_STD_SLOT_LEFT = 1, I2S_STD_SLOT_RIGHT = 2 };
class I2SClass {
 public:
  void setPins(int8_t, int8_t, int8_t, int8_t = -1, int8_t = -1) {}
  void setPinsPdmRx(int8_t, int8_t, int8_t = -1, int8_t = -1, int8_t = -1) {}
  bool begin(i2s_mode_t, uint32_t rate, i2s_data_bit_width_t bits, i2s_slot_mode_t, int8_t = -1, i2s_role_t = I2S_ROLE_MASTER) { return (bytes_ = rate * bits / 8) != 0; }
  size_t readBytes(char* to, size_t size) { std::memset(to, 0, size), rest(size); return size; }
  size_t write(const uint8_t*, size_t size) { rest(size); return size; }

 private:
  void rest(size_t size) const { if (bytes_) std::this_thread::sleep_for(std::chrono::microseconds(size * 1000000ull / bytes_)); }
  size_t bytes_ = 0;
};
