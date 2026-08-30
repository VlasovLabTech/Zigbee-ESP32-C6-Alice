#pragma once

#include <Arduino.h>

#include "DeviceConfig.h"

namespace zd {

class StatusIndicator {
 public:
  void begin();
  void showStartupPattern();
  void service();

 private:
  static void heartbeatTask(void *context);
  void setLit(bool lit);
  bool initialized_ = false;
  bool lit_ = false;
  uint32_t nextHeartbeatAt_ = 0;
  uint32_t turnOffAt_ = 0;
};

}  // namespace zd
