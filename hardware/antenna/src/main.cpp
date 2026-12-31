#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>

// Firmware for the ground antenna.
// Listens for ESP-NOW packets (max 250 bytes each) and passes them unchanged to USB.

// Called by the ESP-NOW library every time a packet arrives, 'data' points to the received bytes, 'len' is how many there are.
void onReceive(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
  Serial.write(data, len);
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);

  if (esp_now_init() != ESP_OK ){
    Serial.println("ESP-NOW init failed");
    return;
  }

  esp_now_register_recv_cb(onReceive);
  Serial.println("Antenna ready");
}

void loop() {
  // intentionally empty: everything happens in onReceive
}