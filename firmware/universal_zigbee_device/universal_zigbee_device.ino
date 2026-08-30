#include <Arduino.h>
#include <atomic>
#include <cstdlib>
#include <cstring>
#include <strings.h>

#ifndef ZIGBEE_MODE_ED
#error "Build with Zigbee ED (end device) mode"
#endif

#include <Zigbee.h>
#include <esp_system.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>

#include "DeviceConfig.h"
#include "DeviceState.h"
#include "InputManager.h"
#include "OutputManager.h"
#include "StateStore.h"
#include "StatusIndicator.h"

namespace {

enum class CommandType : uint8_t {
  Dimmable,
  Rgb,
  IdentifyDimmable,
  IdentifyRgb,
};

struct DeviceCommand {
  CommandType type;
  uint8_t index;
  bool state;
  uint8_t level;
  uint8_t red;
  uint8_t green;
  uint8_t blue;
  uint16_t identifySeconds;
};

constexpr UBaseType_t kCommandQueueDepth = 32;

QueueHandle_t commandQueue = nullptr;
std::atomic<uint32_t> droppedCommandCount{0};
uint32_t recoveredDroppedCommandCount = 0;
uint32_t queueRecoveryCount = 0;
zd::DeviceState deviceState;
zd::StateStore stateStore;
zd::InputManager inputManager;
zd::OutputManager outputManager;
zd::StatusIndicator statusIndicator;
String serialCommand;
bool serialLineOverflow = false;
uint32_t rejectedSerialCommandCount = 0;
bool lastConnected = false;
bool saveRequested = false;
bool statusRequested = false;
bool rebootRequested = false;

ZigbeeDimmableLight dimmableLights[zd::kDimmableCount] = {
    ZigbeeDimmableLight(zd::kDimmableEndpointFirst),
    ZigbeeDimmableLight(zd::kDimmableEndpointFirst + 1)};
ZigbeeColorDimmableLight rgbLight(zd::kRgbEndpoint);

void enqueue(const DeviceCommand &command) {
  if (commandQueue == nullptr || xQueueSend(commandQueue, &command, 0) != pdTRUE) {
    droppedCommandCount.fetch_add(1, std::memory_order_relaxed);
  }
}

void enqueueDimmable(uint8_t index, bool state, uint8_t level) {
  enqueue({CommandType::Dimmable, index, state, level, 0, 0, 0, 0});
}

void enqueueRgb(bool state, uint8_t red, uint8_t green, uint8_t blue,
                uint8_t level) {
  enqueue({CommandType::Rgb, 0, state, level, red, green, blue, 0});
}

void enqueueIdentify(CommandType type, uint8_t index, uint16_t seconds) {
  enqueue({type, index, false, 0, 0, 0, 0, seconds});
}

void dimmable0(bool state, uint8_t level) { enqueueDimmable(0, state, level); }
void dimmable1(bool state, uint8_t level) { enqueueDimmable(1, state, level); }

void rgbChanged(bool state, uint8_t red, uint8_t green, uint8_t blue,
                uint8_t level) {
  enqueueRgb(state, red, green, blue, level);
}

uint8_t blendWhiteChannel(uint8_t warm, uint8_t cool,
                          uint16_t colorTemperatureMireds) {
  const uint16_t clamped = constrain(
      colorTemperatureMireds, zd::kColorTemperatureMinMireds,
      zd::kColorTemperatureMaxMireds);
  const uint16_t warmWeight = clamped - zd::kColorTemperatureMinMireds;
  const uint16_t range =
      zd::kColorTemperatureMaxMireds - zd::kColorTemperatureMinMireds;
  const uint16_t coolWeight = range - warmWeight;
  return static_cast<uint8_t>(
      (static_cast<uint32_t>(warm) * warmWeight +
       static_cast<uint32_t>(cool) * coolWeight) /
      range);
}

void rgbTemperatureChanged(bool state, uint8_t level,
                           uint16_t colorTemperatureMireds) {
  // Approximate 2000 K warm white and 6500 K cool white on an RGB strip.
  const uint8_t red = blendWhiteChannel(255, 200, colorTemperatureMireds);
  const uint8_t green = blendWhiteChannel(128, 220, colorTemperatureMireds);
  const uint8_t blue = blendWhiteChannel(24, 255, colorTemperatureMireds);
  enqueueRgb(state, red, green, blue, level);
}

void identifyDimmable0(uint16_t seconds) {
  enqueueIdentify(CommandType::IdentifyDimmable, 0, seconds);
}
void identifyDimmable1(uint16_t seconds) {
  enqueueIdentify(CommandType::IdentifyDimmable, 1, seconds);
}

void identifyRgb(uint16_t seconds) {
  enqueueIdentify(CommandType::IdentifyRgb, 0, seconds);
}

bool configureEndpoints() {
  void (*dimmableCallbacks[zd::kDimmableCount])(bool, uint8_t) = {
      dimmable0, dimmable1};
  void (*dimmableIdentifyCallbacks[zd::kDimmableCount])(uint16_t) = {
      identifyDimmable0, identifyDimmable1};

  bool configured = true;
  for (uint8_t index = 0; index < zd::kDimmableCount; ++index) {
    configured &= dimmableLights[index].setManufacturerAndModel(
        zd::kManufacturer, zd::kModel);
    dimmableLights[index].onLightChange(dimmableCallbacks[index]);
    dimmableLights[index].onIdentify(dimmableIdentifyCallbacks[index]);
    configured &= Zigbee.addEndpoint(&dimmableLights[index]);
  }

  configured &= rgbLight.setManufacturerAndModel(zd::kManufacturer, zd::kModel);
  const uint16_t rgbCapabilities =
      ZIGBEE_COLOR_CAPABILITY_X_Y | ZIGBEE_COLOR_CAPABILITY_COLOR_TEMP;
  configured &= rgbLight.setLightColorCapabilities(rgbCapabilities);
  configured &= rgbLight.setLightColorTemperatureRange(
      zd::kColorTemperatureMinMireds, zd::kColorTemperatureMaxMireds);
  rgbLight.onLightChangeRgb(rgbChanged);
  rgbLight.onLightChangeTemp(rgbTemperatureChanged);
  rgbLight.onIdentify(identifyRgb);
  configured &= Zigbee.addEndpoint(&rgbLight);
  Serial.printf(
      "[zigbee] RGB endpoint: XY + Color Temperature %u..%u mireds; "
      "brightness=Level Control\n",
      static_cast<unsigned>(zd::kColorTemperatureMinMireds),
      static_cast<unsigned>(zd::kColorTemperatureMaxMireds));
  return configured;
}

bool synchronizeZigbeeAttributes() {
  bool synchronized = true;
  for (uint8_t index = 0; index < zd::kDimmableCount; ++index) {
    synchronized &= dimmableLights[index].setLight(
        deviceState.dimmableOn[index], deviceState.dimmableLevel[index]);
  }
  synchronized &= rgbLight.setLight(deviceState.rgbOn, deviceState.rgbLevel,
                                    deviceState.red, deviceState.green,
                                    deviceState.blue);
  return synchronized;
}

void processCommand(const DeviceCommand &command) {
  switch (command.type) {
    case CommandType::Dimmable: {
      if (command.index >= zd::kDimmableCount) {
        return;
      }
      const bool changed =
          deviceState.dimmableOn[command.index] != command.state ||
          deviceState.dimmableLevel[command.index] != command.level;
      deviceState.dimmableOn[command.index] = command.state;
      deviceState.dimmableLevel[command.index] = command.level;
      outputManager.applyDimmable(command.index, command.state, command.level);
      if (changed) {
        stateStore.markDirty(zd::kLevelSaveDelayMs);
      }
      break;
    }
    case CommandType::Rgb: {
      const bool changed =
          deviceState.rgbOn != command.state ||
          deviceState.rgbLevel != command.level || deviceState.red != command.red ||
          deviceState.green != command.green || deviceState.blue != command.blue;
      deviceState.rgbOn = command.state;
      deviceState.rgbLevel = command.level;
      deviceState.red = command.red;
      deviceState.green = command.green;
      deviceState.blue = command.blue;
      outputManager.applyRgb(command.state, command.level, command.red,
                             command.green, command.blue);
      if (changed) {
        stateStore.markDirty(zd::kLevelSaveDelayMs);
      }
      break;
    }
    case CommandType::IdentifyDimmable:
      outputManager.identify(zd::ChannelType::Dimmable, command.index,
                             command.identifySeconds, deviceState);
      break;
    case CommandType::IdentifyRgb:
      outputManager.identify(zd::ChannelType::Rgb, 0, command.identifySeconds,
                             deviceState);
      break;
  }
}

void recoverControlStateFromEndpoints() {
  Serial.println("[queue] WARNING: recovering latest control state from endpoint attributes");
  for (uint8_t index = 0; index < zd::kDimmableCount; ++index) {
    processCommand({CommandType::Dimmable, index,
                    dimmableLights[index].getLightState(),
                    dimmableLights[index].getLightLevel(), 0, 0, 0, 0});
  }
  processCommand({CommandType::Rgb, 0, rgbLight.getLightState(),
                  rgbLight.getLightLevel(), rgbLight.getLightRed(),
                  rgbLight.getLightGreen(), rgbLight.getLightBlue(), 0});
  ++queueRecoveryCount;
}

void printStatus() {
  Serial.println("[status] -----");
  Serial.printf("[status] firmware=%s model=%s\n", zd::kFirmwareVersion, zd::kModel);
  Serial.printf("[status] profile=%s; endpoints=%u..%u\n", zd::kProfileName,
                static_cast<unsigned>(zd::kFirstEndpoint),
                static_cast<unsigned>(zd::kLastEndpoint));
  Serial.printf("[status] zigbee=%s state_dirty=%s snapshot_available=%s\n",
                Zigbee.connected() ? "connected" : "not-connected",
                stateStore.isDirty() ? "yes" : "no",
                stateStore.hasSavedSnapshot() ? "yes" : "no");
  Serial.printf("[status] loaded_at_boot=%s sequence=%lu\n",
                stateStore.loadedValidSnapshot() ? "yes" : "no",
                static_cast<unsigned long>(stateStore.lastSequence()));
  Serial.printf("[status] nvs_writes=%lu nvs_failures=%lu rejected=%lu dropped=%lu\n",
                static_cast<unsigned long>(stateStore.writeCount()),
                static_cast<unsigned long>(stateStore.writeFailureCount()),
                static_cast<unsigned long>(stateStore.rejectedSnapshotCount()),
                static_cast<unsigned long>(
                    droppedCommandCount.load(std::memory_order_relaxed)));
  Serial.printf("[status] queue_recoveries=%lu serial_rejected=%lu\n",
                static_cast<unsigned long>(queueRecoveryCount),
                static_cast<unsigned long>(rejectedSerialCommandCount));
  for (uint8_t index = 0; index < zd::kDimmableCount; ++index) {
    Serial.printf("[status] endpoint=%u Dimmable=%s level=%u\n",
                  zd::kDimmableEndpointFirst + index,
                  deviceState.dimmableOn[index] ? "ON" : "OFF",
                  deviceState.dimmableLevel[index]);
  }
  Serial.printf("[status] endpoint=%u RGB=%s level=%u rgb=(%u,%u,%u)\n",
                zd::kRgbEndpoint,
                deviceState.rgbOn ? "ON" : "OFF", deviceState.rgbLevel,
                deviceState.red, deviceState.green, deviceState.blue);
}

void printHelp() {
  Serial.println("[serial] Commands:");
  Serial.println("[serial]   help | status | save-now | reboot | all-off");
  Serial.printf("[serial]   key <1..%u>  (simulate a local short press)\n",
                zd::kLocalButtonCount);
  Serial.printf("[serial]   set dim <1..%u> <on|off> <0..255>\n",
                zd::kDimmableCount);
  Serial.println("[serial]   set rgb <on|off> <r> <g> <b> <level>, values 0..255");
  Serial.println("[serial]   state-reset | zigbee-reset | factory-reset");
}

bool parseState(const char *text, bool &state) {
  if (strcasecmp(text, "on") == 0 || strcmp(text, "1") == 0) {
    state = true;
    return true;
  }
  if (strcasecmp(text, "off") == 0 || strcmp(text, "0") == 0) {
    state = false;
    return true;
  }
  return false;
}

bool parseByte(const char *text, uint8_t &value) {
  if (text == nullptr || *text == '\0') {
    return false;
  }
  char *end = nullptr;
  const unsigned long parsed = strtoul(text, &end, 10);
  if (*end != '\0' || parsed > 255) {
    return false;
  }
  value = static_cast<uint8_t>(parsed);
  return true;
}

bool processSetCommand() {
  char buffer[128] = {};
  serialCommand.toCharArray(buffer, sizeof(buffer));
  char *context = nullptr;
  const char *verb = strtok_r(buffer, " ", &context);
  const char *type = strtok_r(nullptr, " ", &context);
  if (verb == nullptr || type == nullptr || strcasecmp(verb, "set") != 0) {
    return false;
  }

  if (strcasecmp(type, "dim") == 0) {
    uint8_t channel = 0;
    uint8_t level = 0;
    bool state = false;
    const char *channelText = strtok_r(nullptr, " ", &context);
    const char *stateText = strtok_r(nullptr, " ", &context);
    const char *levelText = strtok_r(nullptr, " ", &context);
    if (!parseByte(channelText, channel) || channel < 1 ||
        channel > zd::kDimmableCount || stateText == nullptr ||
        !parseState(stateText, state) || !parseByte(levelText, level) ||
        strtok_r(nullptr, " ", &context) != nullptr) {
      return false;
    }
    return dimmableLights[channel - 1].setLight(state, level);
  }

  if (strcasecmp(type, "rgb") == 0) {
    bool state = false;
    uint8_t red = 0;
    uint8_t green = 0;
    uint8_t blue = 0;
    uint8_t level = 0;
    const char *stateText = strtok_r(nullptr, " ", &context);
    const char *redText = strtok_r(nullptr, " ", &context);
    const char *greenText = strtok_r(nullptr, " ", &context);
    const char *blueText = strtok_r(nullptr, " ", &context);
    const char *levelText = strtok_r(nullptr, " ", &context);
    if (stateText == nullptr || !parseState(stateText, state) ||
        !parseByte(redText, red) || !parseByte(greenText, green) ||
        !parseByte(blueText, blue) || !parseByte(levelText, level) ||
        strtok_r(nullptr, " ", &context) != nullptr) {
      return false;
    }
    return rgbLight.setLight(state, level, red, green, blue);
  }

  return false;
}

bool turnAllOff() {
  bool success = true;
  for (ZigbeeDimmableLight &light : dimmableLights) {
    success &= light.setLightState(false);
  }
  success &= rgbLight.setLightState(false);
  return success;
}

bool toggleLocalChannel(uint8_t channel) {
  if (channel < 1 || channel > zd::kLocalButtonCount) {
    return false;
  }

  uint8_t index = channel - 1;
  if (index < zd::kDimmableCount) {
    return dimmableLights[index].setLight(
        !deviceState.dimmableOn[index], deviceState.dimmableLevel[index]);
  }

  return rgbLight.setLight(!deviceState.rgbOn, deviceState.rgbLevel,
                           deviceState.red, deviceState.green,
                           deviceState.blue);
}

bool processKeyCommand() {
  char buffer[64] = {};
  serialCommand.toCharArray(buffer, sizeof(buffer));
  char *context = nullptr;
  const char *verb = strtok_r(buffer, " ", &context);
  const char *channelText = strtok_r(nullptr, " ", &context);
  uint8_t channel = 0;
  if (verb == nullptr || strcasecmp(verb, "key") != 0 ||
      !parseByte(channelText, channel) ||
      strtok_r(nullptr, " ", &context) != nullptr) {
    return false;
  }
  return toggleLocalChannel(channel);
}

void serviceInputs() {
  zd::InputEvent event;
  if (!inputManager.poll(event)) {
    return;
  }

  if (event.type == zd::InputEventType::LocalShortPress) {
    const bool accepted = toggleLocalChannel(event.channel);
    Serial.printf("[input] Local key %u: %s\n",
                  static_cast<unsigned>(event.channel),
                  accepted ? "accepted" : "ERROR");
    return;
  }

  if (event.type == zd::InputEventType::ZigbeeCommissioningResetArmed) {
    Serial.println("[input] Service key armed; release BOOT to clear Zigbee network");
    return;
  }

  if (event.type == zd::InputEventType::ZigbeeCommissioningReset) {
    Serial.println("[input] Service key released: clearing Zigbee network and entering commissioning");
    if (stateStore.isDirty()) {
      stateStore.saveNow(deviceState);
    }
    outputManager.beginSafe();
    Serial.flush();
    delay(100);
    Zigbee.factoryReset();
  }
}

void processSerialCommand() {
  serialCommand.trim();
  if (serialCommand.equalsIgnoreCase("help")) {
    printHelp();
  } else if (serialCommand.equalsIgnoreCase("status")) {
    statusRequested = true;
  } else if (serialCommand.equalsIgnoreCase("save-now")) {
    saveRequested = true;
    Serial.println("[state] Save requested after queued commands are applied");
  } else if (serialCommand.equalsIgnoreCase("reboot")) {
    rebootRequested = true;
    Serial.println("[reset] Clean reboot requested after queued commands are applied");
  } else if (serialCommand.equalsIgnoreCase("all-off")) {
    Serial.printf("[serial] All outputs: %s\n",
                  turnAllOff() ? "commanded OFF" : "ERROR");
  } else if (serialCommand.startsWith("key ")) {
    const bool accepted = processKeyCommand();
    Serial.printf("[input] Simulated local key: %s\n",
                  accepted ? "accepted" : "ERROR: invalid or failed");
    if (!accepted) {
      ++rejectedSerialCommandCount;
      printHelp();
    }
  } else if (serialCommand.startsWith("set ")) {
    const bool accepted = processSetCommand();
    Serial.printf("[serial] Set command: %s\n",
                  accepted ? "accepted" : "ERROR: invalid or failed");
    if (!accepted) {
      ++rejectedSerialCommandCount;
      printHelp();
    }
  } else if (serialCommand.equalsIgnoreCase("state-reset")) {
    Serial.println("[reset] Clearing application state and rebooting");
    Serial.printf("[reset] Application state: %s\n",
                  stateStore.reset() ? "cleared" : "ERROR: clear failed");
    outputManager.beginSafe();
    Serial.flush();
    delay(100);
    ESP.restart();
  } else if (serialCommand.equalsIgnoreCase("zigbee-reset")) {
    Serial.println("[reset] Clearing Zigbee network state; application state is preserved");
    Serial.flush();
    delay(100);
    Zigbee.factoryReset();
  } else if (serialCommand.equalsIgnoreCase("factory-reset")) {
    Serial.println("[reset] Clearing application and Zigbee network state");
    Serial.printf("[reset] Application state: %s\n",
                  stateStore.reset() ? "cleared" : "ERROR: clear failed");
    outputManager.beginSafe();
    Serial.flush();
    delay(100);
    Zigbee.factoryReset();
  } else if (!serialCommand.isEmpty()) {
    ++rejectedSerialCommandCount;
    Serial.printf("[serial] Unknown command: %s\n", serialCommand.c_str());
    printHelp();
  }
  serialCommand.clear();
}

void serviceSerial() {
  while (Serial.available() > 0) {
    const char value = static_cast<char>(Serial.read());
    if (value == '\n' || value == '\r') {
      if (serialLineOverflow) {
        ++rejectedSerialCommandCount;
        Serial.println("[serial] ERROR: command line is too long and was discarded");
        serialLineOverflow = false;
        serialCommand.clear();
      } else if (!serialCommand.isEmpty()) {
        processSerialCommand();
      }
    } else if (!serialLineOverflow) {
      if (serialCommand.length() < zd::kSerialCommandMaxLength) {
        serialCommand += value;
      } else {
        serialLineOverflow = true;
      }
    }
  }
}

}  // namespace

void setup() {
  const size_t serialRxBuffer = Serial.setRxBufferSize(zd::kSerialRxBufferSize);
  Serial.begin(115200);
  delay(1200);
  serialCommand.reserve(zd::kSerialCommandMaxLength + 1);

  Serial.println();
  Serial.printf("[boot] VlasovLabTech universal Zigbee controller %s\n", zd::kFirmwareVersion);
  Serial.printf("[boot] Reset reason=%u\n", static_cast<unsigned>(esp_reset_reason()));
  Serial.printf("[boot] Serial RX buffer=%u bytes\n",
                static_cast<unsigned>(serialRxBuffer));
  Serial.println("[boot] Zigbee End Device; Wi-Fi and Bluetooth are not initialized");

  statusIndicator.begin();
  statusIndicator.showStartupPattern();
  outputManager.beginSafe();
  inputManager.begin();
  stateStore.begin(deviceState);
  outputManager.applyAll(deviceState);

  commandQueue = xQueueCreate(kCommandQueueDepth, sizeof(DeviceCommand));
  if (commandQueue == nullptr) {
    Serial.println("[boot] ERROR: command queue allocation failed; rebooting");
    delay(1000);
    ESP.restart();
  }

  if (!configureEndpoints()) {
    Serial.println("[zigbee] ERROR: endpoint configuration failed; rebooting");
    delay(2000);
    ESP.restart();
  }
  Serial.printf("[zigbee] Registered %u endpoints (%u..%u); starting stack\n",
                static_cast<unsigned>(zd::kChannelCount),
                static_cast<unsigned>(zd::kFirstEndpoint),
                static_cast<unsigned>(zd::kLastEndpoint));
  if (!Zigbee.begin()) {
    Serial.println("[zigbee] ERROR: stack failed to start; rebooting");
    delay(2000);
    ESP.restart();
  }

  if (!synchronizeZigbeeAttributes()) {
    Serial.println("[zigbee] ERROR: initial attribute synchronization failed; rebooting");
    delay(2000);
    ESP.restart();
  }
  lastConnected = Zigbee.connected();
  Serial.printf("[zigbee] Stack started; network=%s\n",
                lastConnected ? "connected" : "commissioning/rejoin");
  enableLoopWDT();
  Serial.println("[boot] Main loop watchdog enabled");
  printHelp();

#if ZD_OUTPUT_BACKEND_HAS_PHYSICAL_IO && ZD_DEBUG_STARTUP_COLOR_BANDS == 1
  // Apply any callback commands created by initial Zigbee synchronization
  // first, then override only the physical strip. DeviceState and NVS remain
  // untouched, so removing this temporary bench mode cannot corrupt settings.
  DeviceCommand synchronizedCommand = {};
  while (xQueueReceive(commandQueue, &synchronizedCommand, 0) == pdTRUE) {
    processCommand(synchronizedCommand);
  }
  outputManager.applyStartupColorBands();
#endif
}

void loop() {
  serviceSerial();
  serviceInputs();

  DeviceCommand command = {};
  while (xQueueReceive(commandQueue, &command, 0) == pdTRUE) {
    processCommand(command);
  }

  const uint32_t dropped = droppedCommandCount.load(std::memory_order_relaxed);
  if (dropped != recoveredDroppedCommandCount) {
    recoveredDroppedCommandCount = dropped;
    recoverControlStateFromEndpoints();
  }

  if (saveRequested) {
    saveRequested = false;
    stateStore.saveNow(deviceState);
  }

  if (statusRequested) {
    statusRequested = false;
    printStatus();
  }

  if (rebootRequested) {
    rebootRequested = false;
    if (stateStore.isDirty() && !stateStore.saveNow(deviceState)) {
      Serial.println("[reset] ERROR: reboot cancelled because state save failed");
    } else {
      Serial.println("[reset] Restarting now");
      Serial.flush();
      delay(100);
      ESP.restart();
    }
  }

  stateStore.service(deviceState);

  const bool connected = Zigbee.connected();
  if (connected != lastConnected) {
    lastConnected = connected;
    Serial.printf("[zigbee] Network state changed: %s\n",
                  connected ? "connected" : "disconnected/commissioning");
  }

  delay(10);
}
