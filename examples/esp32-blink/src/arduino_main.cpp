// ESP32 Arduino blink + serial print.
// Optional environment: `esp32dev-arduino` (framework = arduino, board = esp32dev).
//
// LED: GPIO2 (onboard LED on most ESP32 DevKit boards, active high).
// Serial: UART0, 115200 8N1 (the USB-UART bridge, not USB-CDC).

#include <Arduino.h>

static const int LED_PIN = 2;

void setup() {
  Serial.begin(115200);
  delay(300);  // give the USB-UART bridge / monitor time to attach
  pinMode(LED_PIN, OUTPUT);
  Serial.println();
  Serial.println("ESP32 Arduino blink: LED on GPIO2, serial 115200 8N1");
}

void loop() {
  digitalWrite(LED_PIN, HIGH);
  Serial.println("LED ON");
  delay(500);
  digitalWrite(LED_PIN, LOW);
  Serial.println("LED OFF");
  delay(500);
}
