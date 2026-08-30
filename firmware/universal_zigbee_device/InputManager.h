#pragma once

#include <Arduino.h>

#include "DeviceConfig.h"

namespace zd {

enum class InputEventType : uint8_t {
  None,
  LocalShortPress,
  ZigbeeCommissioningResetArmed,
  ZigbeeCommissioningReset,
};

struct InputEvent {
  InputEventType type = InputEventType::None;
  uint8_t channel = 0;
};

class InputManager {
 public:
  void begin();
  bool poll(InputEvent &event);

 private:
#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
  struct ButtonState {
    bool rawPressed = false;
    bool stablePressed = false;
    bool longActionFired = false;
    uint32_t rawChangedAt = 0;
    uint32_t pressedAt = 0;
  };

  static bool updateDebounced(uint8_t gpio, ButtonState &state, uint32_t now,
                              bool &pressed, bool &released);
  ButtonState localButtons_[kLocalButtonCount] = {};
  ButtonState serviceButton_ = {};
#endif
};

}  // namespace zd
