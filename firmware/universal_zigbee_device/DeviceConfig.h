#pragma once

#include <Arduino.h>

#define ZD_OUTPUT_BACKEND_DIAGNOSTIC 1
#define ZD_OUTPUT_BACKEND_NANO_ESP32C6 2
#define ZD_OUTPUT_BACKEND_COMPACT_PCB 3

#define ZD_ADDRESSABLE_COLOR_ORDER_RGB 1
#define ZD_ADDRESSABLE_COLOR_ORDER_GRB 2

#define ZD_RESTORE_LAST 1
#define ZD_FORCE_OFF 2

#include "UserConfig.h"

#if ZD_OUTPUT_BACKEND != ZD_OUTPUT_BACKEND_DIAGNOSTIC && \
    ZD_OUTPUT_BACKEND != ZD_OUTPUT_BACKEND_NANO_ESP32C6 && \
    ZD_OUTPUT_BACKEND != ZD_OUTPUT_BACKEND_COMPACT_PCB
#error "Unsupported ZD_OUTPUT_BACKEND"
#endif

#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6 || \
    ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_COMPACT_PCB
#define ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO 1
#else
#define ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO 0
#endif

#if ZD_RESTORE_LIGHTS != ZD_RESTORE_LAST && ZD_RESTORE_LIGHTS != ZD_FORCE_OFF
#error "Unsupported ZD_RESTORE_LIGHTS policy"
#endif

#if ZD_ADDRESSABLE_RGB_COLOR_ORDER != ZD_ADDRESSABLE_COLOR_ORDER_RGB && \
    ZD_ADDRESSABLE_RGB_COLOR_ORDER != ZD_ADDRESSABLE_COLOR_ORDER_GRB
#error "Unsupported ZD_ADDRESSABLE_RGB_COLOR_ORDER"
#endif

namespace zd {

constexpr char kManufacturer[] = "VlasovLabTech";
constexpr char kFirmwareVersion[] = "0.1.0-beta.5-dev";
constexpr char kProfileName[] = "2 Dimmable + 1 Addressable RGB";
constexpr char kModel[] = "ZD-C6-2D1ARGB-v2";

constexpr uint8_t kDimmableCount = 2;
constexpr uint8_t kRgbCount = 1;
constexpr uint8_t kDimmableEndpointFirst = 1;
constexpr uint8_t kRgbEndpoint = 3;
constexpr uint8_t kChannelCount = kDimmableCount + kRgbCount;
constexpr uint8_t kFirstEndpoint = kDimmableEndpointFirst;
constexpr uint8_t kLastEndpoint = kRgbEndpoint;
constexpr uint8_t kLocalButtonCount = kChannelCount;
constexpr uint8_t kServiceButtonCount = 1;
constexpr uint32_t kConfigFingerprint = 0x02010301UL;

constexpr uint8_t kDiagnosticRgbGpio = 8;
constexpr uint8_t kDiagnosticBrightness = 32;
constexpr uint8_t kStatusStartupBlinkCount = 3;
constexpr uint32_t kStatusStartupOnMs = 150;
constexpr uint32_t kStatusStartupOffMs = 150;
constexpr uint32_t kStatusHeartbeatPeriodMs = 5000;
constexpr uint32_t kStatusHeartbeatOnMs = 100;

#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO
// This application pin map is identical on nanoESP32-C6 and the compact PCB.
// Only the GPIO8 status LED implementation differs between the two boards.
constexpr uint8_t kDimmableOutputGpios[kDimmableCount] = {20, 21};
constexpr uint8_t kAddressableRgbGpio = 22;
constexpr uint8_t kLocalButtonGpios[kLocalButtonCount] = {0, 1, 2};
constexpr uint8_t kServiceButtonGpio = 9;
constexpr uint8_t kStatusLedGpio = 8;
constexpr uint32_t kPwmFrequencyHz = 25000;
constexpr uint8_t kPwmResolutionBits = 11;
constexpr uint16_t kPwmMaxDuty = (1U << kPwmResolutionBits) - 1U;
constexpr uint16_t kAddressableRgbLedCount = ZD_ADDRESSABLE_RGB_LED_COUNT;
constexpr char kAddressableRgbColorOrder[] =
#if ZD_ADDRESSABLE_RGB_COLOR_ORDER == ZD_ADDRESSABLE_COLOR_ORDER_RGB
    "RGB";
#else
    "GRB";
#endif
constexpr uint32_t kButtonDebounceMs = 30;
constexpr uint32_t kServiceHoldMs = 5000;
constexpr uint16_t kDebugColorBandLedCount = 20;
constexpr uint8_t kDebugColorBandLevel = 64;
constexpr uint16_t kColorTemperatureMinMireds = 153;  // Approximately 6500 K.
constexpr uint16_t kColorTemperatureMaxMireds = 500;  // 2000 K.

constexpr uint8_t kStatusPurpleRed = 32;
constexpr uint8_t kStatusPurpleGreen = 0;
constexpr uint8_t kStatusPurpleBlue = 48;
static_assert(kAddressableRgbLedCount >= 1 && kAddressableRgbLedCount <= 300,
              "ZD_ADDRESSABLE_RGB_LED_COUNT must be 1..300");
#if ZD_DEBUG_STARTUP_COLOR_BANDS != 0 && ZD_DEBUG_STARTUP_COLOR_BANDS != 1
#error "ZD_DEBUG_STARTUP_COLOR_BANDS must be 0 or 1"
#endif
#endif

constexpr size_t kSerialRxBufferSize = 1024;
constexpr size_t kSerialCommandMaxLength = 120;

constexpr uint32_t kLevelSaveDelayMs = 2500;
constexpr uint32_t kSaveHardDeadlineMs = 30000;
constexpr uint32_t kSaveRetryDelayMs = 5000;

static_assert(kFirstEndpoint >= 1, "Application endpoint 0 is reserved");
static_assert(kRgbEndpoint <= 240, "Application endpoint must be 1..240");
static_assert(kChannelCount == 3, "Compact profile must expose exactly 3 channels");

}  // namespace zd
