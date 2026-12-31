#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

const int PIN_SDA = 22;
const int PIN_SCL = 23;
const int PIN_LIGHT = 15; // ADC1 (wpisz 15, jeśli zostawiasz biały przewód na D15)

const int SCREEN_WIDTH = 128;
const int SCREEN_HEIGHT = 64;
const uint8_t OLED_ADDRESS = 0x3C;

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL);

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println("OLED not found");
    while (true) { delay(1000); }
  }
  display.setTextColor(SSD1306_WHITE);
}

void loop() {
  int light = analogRead(PIN_LIGHT);
  Serial.println(light);

  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(0, 0);
  display.println("FlatSat");
  display.setTextSize(1);
  display.setCursor(0, 28);
  display.print("light: ");
  display.println(light);
  display.setCursor(0, 44);
  display.print("uptime: ");
  display.print(millis() / 1000);
  display.println(" s");
  display.display();

  delay(200);
}