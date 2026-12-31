#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <esp_now.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

const int PIN_SDA = 22;
const int PIN_SCL = 23;

const int SCREEN_WIDTH = 128;
const int SCREEN_HEIGHT = 64;
const uint8_t OLED_ADDRESS = 0x3C;

// MAC address of the antenna board
uint8_t ANTENNA_MAC[6] = {0x38, 0x3E, 0x51, 0x58, 0xA0, 0x18};

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

int counter = 0;
bool lastSendOk = false;

// Called after each send: remember whether the antenna acknowledged it.
void onSent(const esp_now_send_info_t *info, esp_now_send_status_t status) {
  lastSendOk = (status == ESP_NOW_SEND_SUCCESS);
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL);

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println("OLED not found");
    while (true) { delay(1000); }
  }
  display.setTextColor(SSD1306_WHITE);

  WiFi.mode(WIFI_STA);
  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed");
    while (true) { delay(1000); }
  }
  esp_now_register_send_cb(onSent);

  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, ANTENNA_MAC, 6);
  peer.channel = 0;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) != ESP_OK) {
    Serial.println("Failed to add antenna as peer");
    while (true) { delay(1000); }
  }
}

void loop() {
  counter++;
  char msg[32];
  snprintf(msg, sizeof(msg), "packet %d", counter);
  esp_now_send(ANTENNA_MAC, (uint8_t *)msg, strlen(msg));

  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(0, 0);
  display.println("FlatSat");
  display.setTextSize(1);
  display.setCursor(0, 28);
  display.print("sent: ");
  display.println(counter);
  display.setCursor(0, 44);
  display.print("link: ");
  display.println(lastSendOk ? "OK" : "no ack");
  display.display();

  delay(1000);
}