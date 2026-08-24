#include "OutputManager.h"

#include "DeviceConfig.h"

namespace zd {

void OutputManager::beginSafe() {
  rgbLedWrite(kDiagnosticRgbGpio, 0, 0, 0);
  Serial.println("[output] Safe diagnostic backend initialized; external GPIO untouched");
}

void OutputManager::applyAll(const DeviceState &state) {
  for (uint8_t index = 0; index < kOnOffCount; ++index) {
    applyOnOff(index, state.onOff[index]);
  }
  for (uint8_t index = 0; index < kDimmableCount; ++index) {
    applyDimmable(index, state.dimmableOn[index], state.dimmableLevel[index]);
  }
  applyRgb(state.rgbOn, state.rgbLevel, state.red, state.green, state.blue);
}

void OutputManager::applyOnOff(uint8_t index, bool on) {
  Serial.printf("[output] On/Off %u: %s\n", static_cast<unsigned>(index + 1),
                on ? "ON" : "OFF");
  rgbLedWrite(kDiagnosticRgbGpio, 0, on ? kDiagnosticBrightness : 0, 0);
}

void OutputManager::applyDimmable(uint8_t index, bool on, uint8_t level) {
  Serial.printf("[output] Dimmable %u: %s, level=%u\n",
                static_cast<unsigned>(index + 1), on ? "ON" : "OFF",
                static_cast<unsigned>(level));
  const uint8_t brightness = on ? scale(kDiagnosticBrightness, level) : 0;
  rgbLedWrite(kDiagnosticRgbGpio, brightness, brightness, brightness);
}

void OutputManager::applyRgb(bool on, uint8_t level, uint8_t red, uint8_t green,
                             uint8_t blue) {
  Serial.printf("[output] RGB: %s, level=%u, rgb=(%u,%u,%u)\n",
                on ? "ON" : "OFF", static_cast<unsigned>(level),
                static_cast<unsigned>(red), static_cast<unsigned>(green),
                static_cast<unsigned>(blue));
  if (!on) {
    rgbLedWrite(kDiagnosticRgbGpio, 0, 0, 0);
    return;
  }
  rgbLedWrite(kDiagnosticRgbGpio,
              scale(scale(red, level), kDiagnosticBrightness),
              scale(scale(green, level), kDiagnosticBrightness),
              scale(scale(blue, level), kDiagnosticBrightness));
}

void OutputManager::identify(ChannelType type, uint8_t index,
                             uint16_t remainingSeconds,
                             const DeviceState &state) {
  Serial.printf("[identify] type=%u index=%u remaining=%u\n",
                static_cast<unsigned>(type), static_cast<unsigned>(index),
                static_cast<unsigned>(remainingSeconds));
  if (remainingSeconds == 0) {
    restoreIndicator(type, index, state);
  } else {
    const uint8_t value = (remainingSeconds & 1U) ? kDiagnosticBrightness : 0;
    rgbLedWrite(kDiagnosticRgbGpio, value, value, value);
  }
}

uint8_t OutputManager::scale(uint8_t value, uint8_t level) {
  return static_cast<uint8_t>((static_cast<uint16_t>(value) * level) / 255U);
}

void OutputManager::restoreIndicator(ChannelType type, uint8_t index,
                                     const DeviceState &state) {
  switch (type) {
    case ChannelType::OnOff:
      applyOnOff(index, state.onOff[index]);
      break;
    case ChannelType::Dimmable:
      applyDimmable(index, state.dimmableOn[index], state.dimmableLevel[index]);
      break;
    case ChannelType::Rgb:
      applyRgb(state.rgbOn, state.rgbLevel, state.red, state.green, state.blue);
      break;
  }
}

}  // namespace zd
