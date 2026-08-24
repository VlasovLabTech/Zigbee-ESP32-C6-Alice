#pragma once

#include <Arduino.h>

#include "DeviceConfig.h"

namespace zd {

struct DeviceState {
  bool onOff[kOnOffCount] = {};
  bool dimmableOn[kDimmableCount] = {};
  uint8_t dimmableLevel[kDimmableCount] = {};
  bool rgbOn = false;
  uint8_t rgbLevel = 255;
  uint8_t red = 255;
  uint8_t green = 255;
  uint8_t blue = 255;

  DeviceState() {
    for (uint8_t &level : dimmableLevel) {
      level = 255;
    }
  }
};

}  // namespace zd
