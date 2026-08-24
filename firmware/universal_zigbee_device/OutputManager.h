#pragma once

#include <Arduino.h>

#include "DeviceState.h"

namespace zd {

enum class ChannelType : uint8_t { OnOff, Dimmable, Rgb };

class OutputManager {
 public:
  void beginSafe();
  void applyAll(const DeviceState &state);
  void applyOnOff(uint8_t index, bool on);
  void applyDimmable(uint8_t index, bool on, uint8_t level);
  void applyRgb(bool on, uint8_t level, uint8_t red, uint8_t green, uint8_t blue);
  void identify(ChannelType type, uint8_t index, uint16_t remainingSeconds,
                const DeviceState &state);

 private:
  static uint8_t scale(uint8_t value, uint8_t level);
  void restoreIndicator(ChannelType type, uint8_t index, const DeviceState &state);
};

}  // namespace zd
