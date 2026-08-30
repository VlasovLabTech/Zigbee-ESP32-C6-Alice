#include "OutputManager.h"

#include "DeviceConfig.h"

#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
#include <esp32-hal-rmt.h>
#endif

namespace zd {

#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
namespace {

constexpr size_t kSymbolsPerRgbPixel = 24;
rmt_data_t rgbStripData[kAddressableRgbLedCount * kSymbolsPerRgbPixel];

}  // namespace
#endif

void OutputManager::beginSafe() {
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_DIAGNOSTIC
  rgbLedWrite(kDiagnosticRgbGpio, 0, 0, 0);
  Serial.println("[output] Safe diagnostic backend initialized; external GPIO untouched");
#else
  if (!initialized_) {
    if (!ledcSetClockSource(LEDC_USE_PLL_DIV_CLK)) {
      Serial.println("[output] ERROR: LEDC 80 MHz PLL clock selection failed");
    }
    for (const uint8_t gpio : kDimmableOutputGpios) {
      pinMode(gpio, OUTPUT);
      digitalWrite(gpio, LOW);
      if (!ledcAttach(gpio, kPwmFrequencyHz, kPwmResolutionBits)) {
        Serial.printf("[output] ERROR: LEDC attach failed on GPIO%u\n", gpio);
      }
    }
    pinMode(kAddressableRgbGpio, OUTPUT);
    digitalWrite(kAddressableRgbGpio, LOW);
    rgbRmtReady_ = rmtInit(kAddressableRgbGpio, RMT_TX_MODE,
                           RMT_MEM_NUM_BLOCKS_1, 10000000);
    if (rgbRmtReady_) {
      rmtSetEOT(kAddressableRgbGpio, LOW);
    } else {
      Serial.printf("[output] ERROR: RMT attach failed on GPIO%u\n",
                    kAddressableRgbGpio);
    }
    initialized_ = true;
  }

  for (const uint8_t gpio : kDimmableOutputGpios) {
    ledcWrite(gpio, 0);
  }
  writeAddressableRgb(0, 0, 0);
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
  constexpr char kBackendName[] = "nanoESP32-C6";
#else
  constexpr char kBackendName[] = "compact PCB";
#endif
  Serial.printf(
      "[output] %s backend: PWM=%u,%u RGB=%u order=%s LEDs=%u\n",
      kBackendName, kDimmableOutputGpios[0], kDimmableOutputGpios[1],
      kAddressableRgbGpio, kAddressableRgbColorOrder,
      static_cast<unsigned>(kAddressableRgbLedCount));
#endif
}

void OutputManager::applyAll(const DeviceState &state) {
  for (uint8_t index = 0; index < kDimmableCount; ++index) {
    applyDimmable(index, state.dimmableOn[index], state.dimmableLevel[index]);
  }
  applyRgb(state.rgbOn, state.rgbLevel, state.red, state.green, state.blue);
}

void OutputManager::applyDimmable(uint8_t index, bool on, uint8_t level) {
  Serial.printf("[output] Dimmable %u: %s, level=%u\n",
                static_cast<unsigned>(index + 1), on ? "ON" : "OFF",
                static_cast<unsigned>(level));
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_DIAGNOSTIC
  const uint8_t brightness = on ? scale(kDiagnosticBrightness, level) : 0;
  rgbLedWrite(kDiagnosticRgbGpio, brightness, brightness, brightness);
#else
  if (index < kDimmableCount) {
    const uint32_t duty = on
                              ? (static_cast<uint32_t>(level) * kPwmMaxDuty) /
                                    255U
                              : 0;
    if (!ledcWrite(kDimmableOutputGpios[index], duty)) {
      Serial.printf("[output] ERROR: LEDC write failed on GPIO%u\n",
                    kDimmableOutputGpios[index]);
    }
  }
#endif
}

void OutputManager::applyRgb(bool on, uint8_t level, uint8_t red, uint8_t green,
                             uint8_t blue) {
  Serial.printf("[output] RGB: %s, level=%u, rgb=(%u,%u,%u)\n",
                on ? "ON" : "OFF", static_cast<unsigned>(level),
                static_cast<unsigned>(red), static_cast<unsigned>(green),
                static_cast<unsigned>(blue));
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_DIAGNOSTIC
  if (!on) {
    rgbLedWrite(kDiagnosticRgbGpio, 0, 0, 0);
    return;
  }
  rgbLedWrite(kDiagnosticRgbGpio,
              scale(scale(red, level), kDiagnosticBrightness),
              scale(scale(green, level), kDiagnosticBrightness),
              scale(scale(blue, level), kDiagnosticBrightness));
#else
  writeAddressableRgb(on ? scale(red, level) : 0,
                      on ? scale(green, level) : 0,
                      on ? scale(blue, level) : 0);
#endif
}

void OutputManager::applyStartupColorBands() {
#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
  if (!rgbRmtReady_) {
    return;
  }

  size_t symbol = 0;
  for (uint16_t pixel = 0; pixel < kAddressableRgbLedCount; ++pixel) {
    uint8_t red = 0;
    uint8_t green = 0;
    uint8_t blue = 0;
    if (pixel < kDebugColorBandLedCount) {
      red = 255;
    } else if (pixel < kDebugColorBandLedCount * 2) {
      blue = 255;
    } else if (pixel < kDebugColorBandLedCount * 3) {
      green = 255;
    } else {
      red = 180;
      blue = 255;
    }
    appendAddressableRgbPixel(symbol, scale(red, kDebugColorBandLevel),
                              scale(green, kDebugColorBandLevel),
                              scale(blue, kDebugColorBandLevel));
  }
  transmitAddressableRgb(symbol);
  const uint16_t redCount =
      kAddressableRgbLedCount < kDebugColorBandLedCount
          ? kAddressableRgbLedCount
          : kDebugColorBandLedCount;
  const uint16_t pixelsAfterRed =
      kAddressableRgbLedCount > kDebugColorBandLedCount
          ? kAddressableRgbLedCount - kDebugColorBandLedCount
          : 0;
  const uint16_t blueCount = pixelsAfterRed < kDebugColorBandLedCount
                                 ? pixelsAfterRed
                                 : kDebugColorBandLedCount;
  const uint16_t pixelsAfterBlue =
      kAddressableRgbLedCount > kDebugColorBandLedCount * 2
          ? kAddressableRgbLedCount - kDebugColorBandLedCount * 2
          : 0;
  const uint16_t greenCount = pixelsAfterBlue < kDebugColorBandLedCount
                                  ? pixelsAfterBlue
                                  : kDebugColorBandLedCount;
  const uint16_t purpleCount =
      kAddressableRgbLedCount > kDebugColorBandLedCount * 3
          ? kAddressableRgbLedCount - kDebugColorBandLedCount * 3
          : 0;
  Serial.printf(
      "[debug] Startup strip test: %u red, %u blue, %u green, %u purple; "
      "order=%s level=%u; saved state unchanged\n",
      static_cast<unsigned>(redCount), static_cast<unsigned>(blueCount),
      static_cast<unsigned>(greenCount), static_cast<unsigned>(purpleCount),
      kAddressableRgbColorOrder,
      static_cast<unsigned>(kDebugColorBandLevel));
#endif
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
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_DIAGNOSTIC
    const uint8_t value = (remainingSeconds & 1U) ? kDiagnosticBrightness : 0;
    rgbLedWrite(kDiagnosticRgbGpio, value, value, value);
#else
    const bool visible = (remainingSeconds & 1U) != 0;
    switch (type) {
      case ChannelType::Dimmable:
        applyDimmable(index, visible, 255);
        break;
      case ChannelType::Rgb:
        applyRgb(visible, 255, 255, 255, 255);
        break;
    }
#endif
  }
}

uint8_t OutputManager::scale(uint8_t value, uint8_t level) {
  return static_cast<uint8_t>((static_cast<uint16_t>(value) * level) / 255U);
}

void OutputManager::restoreIndicator(ChannelType type, uint8_t index,
                                     const DeviceState &state) {
  switch (type) {
    case ChannelType::Dimmable:
      applyDimmable(index, state.dimmableOn[index], state.dimmableLevel[index]);
      break;
    case ChannelType::Rgb:
      applyRgb(state.rgbOn, state.rgbLevel, state.red, state.green, state.blue);
      break;
  }
}

#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
void OutputManager::appendAddressableRgbPixel(size_t &symbol, uint8_t red,
                                              uint8_t green, uint8_t blue) {
#if ZD_ADDRESSABLE_RGB_COLOR_ORDER == ZD_ADDRESSABLE_COLOR_ORDER_RGB
  const uint8_t wireComponents[3] = {red, green, blue};
#else
  const uint8_t wireComponents[3] = {green, red, blue};
#endif
  for (const uint8_t component : wireComponents) {
    for (uint8_t bit = 0; bit < 8; ++bit) {
      const bool one = (component & (1U << (7U - bit))) != 0;
      rgbStripData[symbol].level0 = 1;
      rgbStripData[symbol].duration0 = one ? 8 : 4;
      rgbStripData[symbol].level1 = 0;
      rgbStripData[symbol].duration1 = one ? 4 : 8;
      ++symbol;
    }
  }
}

bool OutputManager::transmitAddressableRgb(size_t symbolCount) {
  const bool written = rmtWrite(kAddressableRgbGpio, rgbStripData, symbolCount,
                                RMT_WAIT_FOR_EVER);
  delayMicroseconds(80);
  if (!written) {
    Serial.printf("[output] ERROR: RMT write failed on GPIO%u\n",
                  kAddressableRgbGpio);
  }
  return written;
}

bool OutputManager::writeAddressableRgb(uint8_t red, uint8_t green,
                                        uint8_t blue) {
  if (!rgbRmtReady_) {
    return false;
  }

  size_t symbol = 0;
  for (uint16_t pixel = 0; pixel < kAddressableRgbLedCount; ++pixel) {
    appendAddressableRgbPixel(symbol, red, green, blue);
  }
  return transmitAddressableRgb(symbol);
}
#endif

}  // namespace zd
