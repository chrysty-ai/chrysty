// A camera at the front door, on an ESP32-CAM.
//
//   "Is there a parcel at the door?"  ·  "What colour is the car outside?"
//
// It takes a photo only when an answer needs one, and only that photo leaves it.
//
// Board: AI Thinker ESP32-CAM (Tools, Board). Nothing to wire.
#include <WiFi.h>
#include <esp_camera.h>
#include <Chrysty.h>

chrysty::Product door("A camera above the front door");

void setup() {
  Serial.begin(115200);
  WiFi.begin("my wifi", "my password");

  camera_config_t camera = {};
  camera.pin_pwdn = 32, camera.pin_reset = -1, camera.pin_xclk = 0, camera.pin_sccb_sda = 26, camera.pin_sccb_scl = 27;
  camera.pin_d7 = 35, camera.pin_d6 = 34, camera.pin_d5 = 39, camera.pin_d4 = 36, camera.pin_d3 = 21, camera.pin_d2 = 19, camera.pin_d1 = 18, camera.pin_d0 = 5;
  camera.pin_vsync = 25, camera.pin_href = 23, camera.pin_pclk = 22;
  camera.xclk_freq_hz = 20000000, camera.pixel_format = PIXFORMAT_JPEG, camera.frame_size = FRAMESIZE_SVGA, camera.jpeg_quality = 12;
  camera.fb_count = 1, camera.fb_location = CAMERA_FB_IN_PSRAM, camera.grab_mode = CAMERA_GRAB_LATEST;
  if (esp_camera_init(&camera) != ESP_OK) Serial.println("no camera");

  door.sees([] {
    camera_fb_t* one = esp_camera_fb_get();
    if (one) esp_camera_fb_return(one), one = esp_camera_fb_get();  // the first one may be from before
    const std::string photo = one ? std::string((const char*)one->buf, one->len) : "";
    if (one) esp_camera_fb_return(one);
    return photo;
  });

  door.code("YOUR-CODE");
  door.start();
}

void loop() { delay(1000); }
