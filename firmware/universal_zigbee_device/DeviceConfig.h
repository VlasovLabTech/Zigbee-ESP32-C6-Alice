#pragma once

#include <Arduino.h>

#define ZD_PROFILE_2_ONOFF_1_DIMMABLE_1_RGB 1
#define ZD_PROFILE_5_ONOFF_4_DIMMABLE_1_RGB 2

#define ZD_OUTPUT_BACKEND_DIAGNOSTIC 1

#define ZD_RESTORE_LAST 1
#define ZD_FORCE_OFF 2

#include "UserConfig.h"

#if ZD_PROFILE != ZD_PROFILE_2_ONOFF_1_DIMMABLE_1_RGB && \
    ZD_PROFILE != ZD_PROFILE_5_ONOFF_4_DIMMABLE_1_RGB
#error "Unsupported ZD_PROFILE"
#endif

#if ZD_OUTPUT_BACKEND != ZD_OUTPUT_BACKEND_DIAGNOSTIC
#error "Only the safe diagnostic output backend is implemented"
#endif

#if ZD_RESTORE_LIGHTS != ZD_RESTORE_LAST && ZD_RESTORE_LIGHTS != ZD_FORCE_OFF
#error "Unsupported ZD_RESTORE_LIGHTS policy"
#endif

namespace zd {

constexpr char kManufacturer[] = "VlasovLabTech";
constexpr char kFirmwareVersion[] = "0.1.0-beta.2";

#if ZD_PROFILE == ZD_PROFILE_2_ONOFF_1_DIMMABLE_1_RGB
constexpr char kProfileName[] = "2 On/Off + 1 Dimmable + 1 RGB";
constexpr char kModel[] = "ZD-C6-2O1D1RGB-v1";
constexpr uint8_t kOnOffCount = 2;
constexpr uint8_t kDimmableCount = 1;
constexpr uint8_t kOnOffEndpointFirst = 1;
constexpr uint8_t kDimmableEndpointFirst = 3;
constexpr uint8_t kRgbEndpoint = 4;
constexpr uint32_t kConfigFingerprint = 0x02010101UL;
#else
constexpr char kProfileName[] = "5 On/Off + 4 Dimmable + 1 RGB";
constexpr char kModel[] = "ZD-C6-5O4D1RGB-v1";
constexpr uint8_t kOnOffCount = 5;
constexpr uint8_t kDimmableCount = 4;
constexpr uint8_t kOnOffEndpointFirst = 1;
constexpr uint8_t kDimmableEndpointFirst = 6;
constexpr uint8_t kRgbEndpoint = 10;
constexpr uint32_t kConfigFingerprint = 0x05040101UL;
#endif

constexpr uint8_t kRgbCount = 1;
constexpr uint8_t kChannelCount = kOnOffCount + kDimmableCount + kRgbCount;
constexpr uint8_t kLastEndpoint = kRgbEndpoint;

constexpr uint8_t kDiagnosticRgbGpio = 8;
constexpr uint8_t kDiagnosticBrightness = 32;
constexpr size_t kSerialRxBufferSize = 1024;
constexpr size_t kSerialCommandMaxLength = 120;

constexpr uint32_t kOnOffSaveDelayMs = 500;
constexpr uint32_t kLevelSaveDelayMs = 2500;
constexpr uint32_t kSaveHardDeadlineMs = 30000;
constexpr uint32_t kSaveRetryDelayMs = 5000;

static_assert(kOnOffEndpointFirst >= 1, "Application endpoint 0 is reserved");
static_assert(kRgbEndpoint <= 240, "Application endpoint must be 1..240");
static_assert(kChannelCount <= 16, "Snapshot state mask supports up to 16 channels");

}  // namespace zd
