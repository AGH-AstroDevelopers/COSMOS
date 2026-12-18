#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// I2C pins chosen for this project (the board's defaults would be 21/22).
const int PIN_SDA = 22;
const int PIN_SCL = 23;

const int SCREEN_WIDTH = 128;
const int SCREEN_HEIGHT = 64;
const uint8_t OLED_ADDRESS = 0x3C;

// The last argument -1 means the display has no separate reset pin.
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

void setup() {
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL);

    if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
        Serial.println("OLED not found");
        while (true) delay(1000);  // nothing to do without the display
    }
    display.setTextColor(SSD1306_WHITE);
}

void loop() {
    display.clearDisplay();  // empty the picture in memory

    display.setTextSize(2);
    display.setCursor(0, 0);
    display.println("FlatSat");

    display.setTextSize(1);
    display.setCursor(0, 24);
    display.println("OLED test");

    display.setCursor(0, 40);
    display.print("uptime: ");
    display.print(millis() / 1000);
    display.println(" s");

    display.display();  // send the picture to the screen
    delay(200);
}