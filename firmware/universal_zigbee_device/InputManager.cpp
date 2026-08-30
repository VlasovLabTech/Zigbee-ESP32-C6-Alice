#include "InputManager.h"

namespace zd {

void InputManager::begin() {
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
  const uint32_t now = millis();
  for (uint8_t index = 0; index < kLocalButtonCount; ++index) {
    pinMode(kLocalButtonGpios[index], INPUT_PULLUP);
    const bool pressed = digitalRead(kLocalButtonGpios[index]) == LOW;
    localButtons_[index].rawPressed = pressed;
    localButtons_[index].stablePressed = pressed;
    localButtons_[index].rawChangedAt = now;
    localButtons_[index].pressedAt = now;
  }

  pinMode(kServiceButtonGpio, INPUT_PULLUP);
  const bool servicePressed = digitalRead(kServiceButtonGpio) == LOW;
  serviceButton_.rawPressed = servicePressed;
  serviceButton_.stablePressed = servicePressed;
  serviceButton_.rawChangedAt = now;
  serviceButton_.pressedAt = now;
  Serial.printf("[input] Local keys=%u,%u,%u,%u,%u to GND; service=BOOT/GPIO%u hold %lu ms\n",
                kLocalButtonGpios[0], kLocalButtonGpios[1],
                kLocalButtonGpios[2], kLocalButtonGpios[3],
                kLocalButtonGpios[4], kServiceButtonGpio,
                static_cast<unsigned long>(kServiceHoldMs));
#else
  Serial.println("[input] Physical buttons disabled by diagnostic backend");
#endif
}

bool InputManager::poll(InputEvent &event) {
  event = {};
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
  const uint32_t now = millis();
  for (uint8_t index = 0; index < kLocalButtonCount; ++index) {
    bool pressed = false;
    bool released = false;
    updateDebounced(kLocalButtonGpios[index], localButtons_[index], now,
                    pressed, released);
    if (released) {
      event.type = InputEventType::LocalShortPress;
      event.channel = index + 1;
      return true;
    }
  }

  bool servicePressed = false;
  bool serviceReleased = false;
  updateDebounced(kServiceButtonGpio, serviceButton_, now, servicePressed,
                  serviceReleased);
  if (serviceReleased) {
    serviceButton_.longActionFired = false;
  }
  if (serviceButton_.stablePressed && !serviceButton_.longActionFired &&
      now - serviceButton_.pressedAt >= kServiceHoldMs) {
    serviceButton_.longActionFired = true;
    event.type = InputEventType::ZigbeeCommissioningReset;
    return true;
  }
#endif
  return false;
}

#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
bool InputManager::updateDebounced(uint8_t gpio, ButtonState &state,
                                   uint32_t now, bool &pressed,
                                   bool &released) {
  pressed = false;
  released = false;
  const bool rawPressed = digitalRead(gpio) == LOW;
  if (rawPressed != state.rawPressed) {
    state.rawPressed = rawPressed;
    state.rawChangedAt = now;
  }
  if (rawPressed == state.stablePressed ||
      now - state.rawChangedAt < kButtonDebounceMs) {
    return false;
  }

  state.stablePressed = rawPressed;
  if (rawPressed) {
    state.pressedAt = now;
    pressed = true;
  } else {
    released = true;
  }
  return true;
}
#endif

}  // namespace zd
