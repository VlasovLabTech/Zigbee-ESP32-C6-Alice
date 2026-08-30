#pragma once

#include <Arduino.h>

#include "DeviceConfig.h"
#include "DeviceState.h"

namespace zd {

enum class ChannelType : uint8_t { Dimmable, Rgb };

class OutputManager {
 public:
  void beginSafe();
  void applyAll(const DeviceState &state);
  void applyDimmable(uint8_t index, bool on, uint8_t level);
  void applyRgb(bool on, uint8_t level, uint8_t red, uint8_t green, uint8_t blue);
  void applyStartupColorBands();
  void identify(ChannelType type, uint8_t index, uint16_t remainingSeconds,
                const DeviceState &state);

 private:
  static uint8_t scale(uint8_t value, uint8_t level);
  void restoreIndicator(ChannelType type, uint8_t index, const DeviceState &state);
#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
  void appendAddressableRgbPixel(size_t &symbol, uint8_t red, uint8_t green,
                                 uint8_t blue);
  bool transmitAddressableRgb(size_t symbolCount);
  bool writeAddressableRgb(uint8_t red, uint8_t green, uint8_t blue);
  bool initialized_ = false;
  bool rgbRmtReady_ = false;
#endif
};

}  // namespace zd
