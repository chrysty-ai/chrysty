#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
struct {
  int begin(const char*, const char*) { return WL_CONNECTED; }
  int status() { return WL_CONNECTED; }
} WiFi;
