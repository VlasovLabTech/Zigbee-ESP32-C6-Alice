#include <Arduino.h>

#ifndef ZIGBEE_MODE_ED
#error "Build with Zigbee ED (end device) mode"
#endif

#include "Zigbee.h"

namespace {
constexpr uint8_t kEndpoint = 1;
constexpr uint8_t kRgbDataGpio = 8;
constexpr uint8_t kOnBrightness = 32;

ZigbeeLight light(kEndpoint);
String serialCommand;

void setIndicator(bool on) {
  if (on) {
    rgbLedWrite(kRgbDataGpio, 0, kOnBrightness, 0);
  } else {
    rgbLedWrite(kRgbDataGpio, 0, 0, 0);
  }

  Serial.printf("[zigbee] On/Off callback: %s\n", on ? "ON" : "OFF");
}

void processSerialCommand() {
  serialCommand.trim();

  if (serialCommand.equalsIgnoreCase("factory-reset")) {
    Serial.println("[zigbee] Factory reset requested over local serial.");
    Serial.println("[zigbee] Clearing Zigbee network state and rebooting...");
    Serial.flush();
    delay(250);
    Zigbee.factoryReset();
  } else if (!serialCommand.isEmpty()) {
    Serial.printf("[serial] Unknown command: %s\n", serialCommand.c_str());
    Serial.println("[serial] Available command: factory-reset");
  }

  serialCommand.clear();
}

void serviceSerial() {
  while (Serial.available() > 0) {
    const char ch = static_cast<char>(Serial.read());
    if (ch == '\n' || ch == '\r') {
      if (!serialCommand.isEmpty()) {
        processSerialCommand();
      }
    } else if (serialCommand.length() < 64) {
      serialCommand += ch;
    }
  }
}
}  // namespace

void setup() {
  Serial.begin(115200);
  delay(1500);

  Serial.println();
  Serial.println("[boot] VlasovLabTech ESP32-C6 Zigbee device for Alice");
  Serial.printf("[boot] Endpoint: %u, HA device: On/Off Light (0x0100)\n", kEndpoint);
  Serial.println("[boot] Role: Zigbee End Device; Wi-Fi and MQTT are not initialized");

  setIndicator(false);

  if (!light.setManufacturerAndModel("VlasovLabTech", "NanoC6-OnOff-Light")) {
    Serial.println("[zigbee] WARNING: manufacturer/model attributes were not set");
  }
  light.onLightChange(setIndicator);

  Serial.println("[zigbee] Registering endpoint 1");
  Zigbee.addEndpoint(&light);

  Serial.println("[zigbee] Starting stack and commissioning");
  if (!Zigbee.begin()) {
    Serial.println("[zigbee] ERROR: stack failed to start; rebooting in 2 seconds");
    delay(2000);
    ESP.restart();
  }

  Serial.println("[zigbee] Stack started; waiting for a Zigbee network");
  uint32_t lastWaitingLog = 0;
  while (!Zigbee.connected()) {
    serviceSerial();
    const uint32_t now = millis();
    if (now - lastWaitingLog >= 2000) {
      Serial.println("[zigbee] Commissioning: searching/joining...");
      lastWaitingLog = now;
    }
    delay(20);
  }

  Serial.println("[zigbee] Joined network successfully");
  light.restoreLight();
  Serial.println("[serial] Type factory-reset and press Enter to leave/re-pair");
}

void loop() {
  serviceSerial();
  delay(20);
}
