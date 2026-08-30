#include "StatusIndicator.h"

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

namespace zd {

namespace {

bool deadlineReached(uint32_t now, uint32_t deadline) {
  return static_cast<int32_t>(now - deadline) >= 0;
}

}  // namespace

void StatusIndicator::begin() {
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
  rgbLedWrite(kStatusLedGpio, 0, 0, 0);
  initialized_ = true;
  Serial.printf("[status-led] GPIO%u onboard WS2812; purple heartbeat enabled\n",
                kStatusLedGpio);
#elif ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_COMPACT_PCB
  pinMode(kStatusLedGpio, OUTPUT);
  digitalWrite(kStatusLedGpio, HIGH);
  initialized_ = true;
  Serial.printf("[status-led] GPIO%u active-low LED; heartbeat enabled\n",
                kStatusLedGpio);
#else
  Serial.println("[status-led] Disabled by diagnostic backend");
#endif
}

void StatusIndicator::showStartupPattern() {
  if (!initialized_) {
    return;
  }

  for (uint8_t blink = 0; blink < kStatusStartupBlinkCount; ++blink) {
    setLit(true);
    delay(kStatusStartupOnMs);
    setLit(false);
    delay(kStatusStartupOffMs);
  }
  nextHeartbeatAt_ = millis() + kStatusHeartbeatPeriodMs;
  Serial.printf("[status-led] Startup pattern complete: %u blinks; heartbeat=%lu ms\n",
                kStatusStartupBlinkCount,
                static_cast<unsigned long>(kStatusHeartbeatPeriodMs));
  if (xTaskCreate(heartbeatTask, "zd-status-led", 2048, this, 1, nullptr) !=
      pdPASS) {
    initialized_ = false;
    Serial.println("[status-led] ERROR: heartbeat task creation failed");
  } else {
    Serial.println("[status-led] Heartbeat task started independently of Zigbee");
  }
}

void StatusIndicator::service() {
  if (!initialized_) {
    return;
  }

  const uint32_t now = millis();
  if (lit_ && deadlineReached(now, turnOffAt_)) {
    setLit(false);
  }
  if (!lit_ && deadlineReached(now, nextHeartbeatAt_)) {
    setLit(true);
    turnOffAt_ = now + kStatusHeartbeatOnMs;
    nextHeartbeatAt_ = now + kStatusHeartbeatPeriodMs;
  }
}

void StatusIndicator::setLit(bool lit) {
  lit_ = lit;
#if ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_NANO_ESP32C6
  rgbLedWrite(kStatusLedGpio, lit ? kStatusPurpleRed : 0,
              lit ? kStatusPurpleGreen : 0,
              lit ? kStatusPurpleBlue : 0);
#elif ZD_OUTPUT_BACKEND == ZD_OUTPUT_BACKEND_COMPACT_PCB
  digitalWrite(kStatusLedGpio, lit ? LOW : HIGH);
#endif
}

void StatusIndicator::heartbeatTask(void *context) {
  auto *indicator = static_cast<StatusIndicator *>(context);
  while (true) {
    indicator->service();
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

}  // namespace zd
