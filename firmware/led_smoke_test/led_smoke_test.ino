#include <Arduino.h>

namespace {
constexpr uint8_t kRgbDataGpio = 8;
constexpr uint8_t kBrightness = 32;

void setRgb(uint8_t red, uint8_t green, uint8_t blue) {
  rgbLedWrite(kRgbDataGpio, red, green, blue);
}
}  // namespace

void setup() {
  Serial.begin(115200);
  delay(1500);

  Serial.println("[led-test] nanoESP32-C6 RGB smoke test");
  Serial.println("[led-test] GPIO8: red, green, blue, off");

  setRgb(kBrightness, 0, 0);
  delay(700);
  setRgb(0, kBrightness, 0);
  delay(700);
  setRgb(0, 0, kBrightness);
  delay(700);
  setRgb(0, 0, 0);
  delay(700);
}

void loop() {
  Serial.println("[led-test] green ON");
  setRgb(0, kBrightness, 0);
  delay(1000);

  Serial.println("[led-test] OFF");
  setRgb(0, 0, 0);
  delay(1000);
}
