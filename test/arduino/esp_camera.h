#pragma once
#include "Arduino.h"
typedef int esp_err_t;
#define ESP_OK 0
typedef enum { PIXFORMAT_JPEG = 4 } pixformat_t;
typedef enum { FRAMESIZE_VGA = 10, FRAMESIZE_SVGA = 11, FRAMESIZE_XGA = 12 } framesize_t;
typedef enum { CAMERA_GRAB_WHEN_EMPTY, CAMERA_GRAB_LATEST } camera_grab_mode_t;
typedef enum { CAMERA_FB_IN_PSRAM, CAMERA_FB_IN_DRAM } camera_fb_location_t;
typedef struct {
  int pin_pwdn, pin_reset, pin_xclk, pin_sccb_sda, pin_sccb_scl, pin_d7, pin_d6, pin_d5, pin_d4, pin_d3, pin_d2, pin_d1, pin_d0, pin_vsync, pin_href, pin_pclk;
  int xclk_freq_hz;
  pixformat_t pixel_format;
  framesize_t frame_size;
  int jpeg_quality;
  size_t fb_count;
  camera_fb_location_t fb_location;
  camera_grab_mode_t grab_mode;
} camera_config_t;
typedef struct {
  uint8_t* buf;
  size_t len;
} camera_fb_t;
inline esp_err_t esp_camera_init(const camera_config_t*) { return ESP_OK; }
inline camera_fb_t* esp_camera_fb_get() {
  static uint8_t photo[] = {0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
  static camera_fb_t one = {photo, sizeof photo};
  return &one;
}
inline void esp_camera_fb_return(camera_fb_t*) {}
