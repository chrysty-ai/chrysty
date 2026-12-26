// A desk companion that people talk with, on a plain ESP32: a microphone, a loudspeaker and a button.
//
//   Press the button, and say:   "What's the weather tomorrow?"   ·   "Tell me a joke."
//   Press it while it speaks:    it stops, and listens to you.
//   Press it while it listens:   the talk is over.
//
// Wiring: an INMP441 microphone with SCK on GPIO 14, WS on 15, SD on 13 and L/R to ground; a MAX98357 amplifier with BCLK
// on GPIO 18, LRC on 21 and DIN on 5. Its button is BOOT, which is on the board.
//
// An ESP32-S3 with PSRAM has the most room for a talk (Tools, PSRAM). Another microphone, or a board with its own? Only
// listen() and play() change: the example "Face" does it for an M5Stack.
#include <WiFi.h>
#include <ESP_I2S.h>
#include <Chrysty.h>

const int BUTTON = 0;  // BOOT. On a C3 or a C6 it is 9

chrysty::Product companion("A desk companion that people talk with");
I2SClass microphone, loudspeaker;

// 16,000 samples a second, of 16 bits. This microphone gives 32: the upper ones are its sound.
size_t listen(int16_t* sound, size_t count) {
  int32_t wide[80];
  const size_t got = microphone.readBytes((char*)wide, (count < 80 ? count : 80) * 4) / 4;
  for (size_t i = 0; i < got; i++) sound[i] = constrain(wide[i] >> 14, -32768, 32767);
  return got;
}
void play(const int16_t* sound, size_t count) {
  static int16_t both[640];  // left and right: an amplifier plays the two
  for (size_t i = 0; i < count; i++) both[2 * i] = both[2 * i + 1] = sound[i];
  loudspeaker.write((const uint8_t*)both, count * 4);
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON, INPUT_PULLUP);
  microphone.setPins(14, 15, -1, 13);
  microphone.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT);
  loudspeaker.setPins(18, 21, 5);
  loudspeaker.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
  WiFi.begin("my wifi", "my password");

  companion.hears(listen);
  companion.speaks(play);

  companion.code("YOUR-CODE");
  companion.start();
}

void loop() {
  static bool before = false;
  const bool pressed = digitalRead(BUTTON) == LOW;
  if (pressed && !before) companion.talk();
  before = pressed;
  delay(20);
}
