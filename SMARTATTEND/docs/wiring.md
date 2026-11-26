# SmartAttend Wiring

Disconnect USB power before changing wiring.

- RC522 3.3V -> ESP32-S3 3.3V; GND -> GND
- RC522 SDA/SS -> GPIO 9
- RC522 SCK -> GPIO 10
- RC522 MOSI -> GPIO 11
- RC522 MISO -> GPIO 12
- RC522 RST -> GPIO 13
- LCD SDA -> GPIO 15; SCL -> GPIO 16
- Green LED -> GPIO 17 through a current-limiting resistor
- Red LED -> GPIO 18 through a current-limiting resistor
- Buzzer signal -> GPIO 8

All modules must share GND. Never apply 5V to ESP32-S3 GPIO pins.
