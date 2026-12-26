// A small robot with a face on its screen: an M5Stack Core2 or CoreS3. It has a microphone, a loudspeaker and a touch
// screen on board, so there is nothing to wire. You design its face in the Playground, and its screen shows it at once.
//
//   Touch its screen, and say:   "Tell me a joke."   it laughs
//                                "I lost my cat."    it looks sad
//
// Library: M5Unified (Tools, Manage Libraries).
#include <WiFi.h>
#include <M5Unified.h>
#include <Chrysty.h>

chrysty::Product robot("A small robot with a face on its screen");

// This board has one port for its microphone and its loudspeaker: the one that isn't used is switched off.
size_t listen(int16_t* sound, size_t count) {
  static int16_t kept[2][320];
  static int next = 0;
  // One piece is always asked for ahead, so that nothing is lost between two.
  for (int i = M5.Mic.isRunning() ? 1 : 0; i < 2; i++) {
    if (!M5.Mic.isRunning()) M5.Speaker.end(), M5.Mic.begin();
    if (!M5.Mic.record(kept[next], count, 16000)) return 0;
    next = !next;
  }
  while (M5.Mic.isRecording() > 1) delay(1);
  memcpy(sound, kept[next], count * 2);
  return count;
}
void play(const int16_t* sound, size_t count) {
  static int16_t kept[4][320];  // it plays from here, after play() has come back
  static int next = 0;
  if (!M5.Speaker.isRunning()) M5.Mic.end(), M5.Speaker.begin();
  memcpy(kept[next], sound, count * 2);
  M5.Speaker.playRaw(kept[next], count, 16000, false, 1, 0);
  next = (next + 1) % 4;
}

// Its face: the rows that changed. It blinks, and moves its mouth with its voice.
void draw(const uint16_t* dots, int y, int rows) {
  M5.Display.pushImage(0, y, M5.Display.width(), rows, dots);
}

void setup() {
  M5.begin();
  M5.Display.setSwapBytes(true);
  M5.Speaker.setVolume(160);
  WiFi.begin("my wifi", "my password");

  robot.hears(listen);
  robot.speaks(play);
  robot.face(M5.Display.width(), M5.Display.height(), draw);

  robot.code("YOUR-CODE");
  robot.start();
}

void loop() {
  M5.update();
  if (M5.Touch.getDetail().wasPressed()) robot.talk();
  delay(20);
}
