// AirBeat 2.0 | Hudaifa Alqatrawi
// Classic ATmega328P Arduino UNO, 2 x HC-SR04 and centered 6x6 1088BS.
#include <Arduino.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "MatrixFrames.h"

const byte rows[6] = {A0, A5, A4, A3, A2, A1};  // Top to bottom, 1k per row
const byte cols[6] = {3, 8, 9, 10, 11, 12};      // Left to right
const byte trigPins[2] = {4, 6};
const byte echoPins[2] = {5, 7};
const byte echoMasks[2] = {_BV(PD5), _BV(PD7)};
const uint32_t PING_GAP_US = 60000;
const uint32_t ECHO_TIMEOUT_US = 12000;
const uint32_t SLOT_US = 600;

MatrixFrames matrix;
byte scanSlot = 11;
byte activeRowMask = 0;
uint32_t lastSlot = 0;

void disablePin(byte pin) {
  pinMode(pin, INPUT);
  digitalWrite(pin, LOW);
}

void enablePin(byte pin, byte state) {
  digitalWrite(pin, state);
  pinMode(pin, OUTPUT);
}

void matrixService() {
  uint32_t now = micros();
  if (now - lastSlot < SLOT_US) return;
  lastSlot = now;

  // Break before make. Disable the previous rows and column before driving any new LED.
  byte previousStart = (scanSlot % 2) * 3;
  for (byte r = previousStart; r < previousStart + 3; ++r) {
    if (activeRowMask & _BV(r)) disablePin(rows[r]);
  }
  disablePin(cols[scanSlot / 2]);
  activeRowMask = 0;
  scanSlot = (scanSlot == 11) ? 0 : scanSlot + 1;
  byte column = scanSlot / 2;
  byte start = (scanSlot % 2) * 3;
  byte firstLit = 6 - matrix.heights[column];
  if (firstLit >= start + 3) return;

  enablePin(cols[column], LOW);
  for (byte r = max(start, firstLit); r < start + 3; ++r) {
    enablePin(rows[r], HIGH);
    activeRowMask |= _BV(r);
  }
}

void serialService() {
  // Keep a bounded amount of parsing work in each iteration.
  uint32_t now = millis();
  for (byte n = 0; n < 8 && Serial.available(); ++n) {
    matrix.feed((char)Serial.read(), now);
  }
  matrix.expire(now);
}

enum EchoPhase : byte {OFF, WAIT_RISE, WAIT_FALL, CAPTURED};
volatile EchoPhase echoPhase = OFF;
volatile byte echoMask = 0;
volatile uint32_t riseAt = 0, echoWidth = 0;

ISR(PCINT2_vect) {
  bool high = (PIND & echoMask) != 0;
  if (echoPhase == WAIT_RISE && high) {
    riseAt = micros();
    echoPhase = WAIT_FALL;
  } else if (echoPhase == WAIT_FALL && !high) {
    echoWidth = micros() - riseAt;
    echoPhase = CAPTURED;
  }
}

byte sensor = 0;
uint32_t lastPing = 0;
bool waiting = false;
bool pairReady = false;
int16_t distances[2] = {-1, -1};  // Hundredths of a centimetre

void finishEcho(uint32_t width) {
  // 0.0343 cm/us round-trip. Reject physical distances outside 2–100 cm.
  distances[sensor] = (width >= 117 && width <= 5830) ? (width * 343 + 100) / 200 : -1;
  if (sensor == 1) pairReady = true;
  sensor ^= 1;
  waiting = false;
}

void sensorService() {
  uint32_t now = micros();
  if (waiting) {
    if (echoPhase == CAPTURED || now - lastPing >= ECHO_TIMEOUT_US) {
      uint32_t width = 0;
      ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        if (echoPhase == CAPTURED) width = echoWidth;
        echoPhase = OFF;
      }
      finishEcho(width);
    }
    return;
  }
  if (now - lastPing < PING_GAP_US || pairReady) return;
  lastPing = now;
  if (digitalRead(echoPins[sensor]) == HIGH) {
    finishEcho(0);
    return;
  }
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    echoMask = echoMasks[sensor];
    echoPhase = WAIT_RISE;
  }
  waiting = true;
  digitalWrite(trigPins[sensor], HIGH);
  delayMicroseconds(12);
  digitalWrite(trigPins[sensor], LOW);
}

void printDistance(int16_t distance) {
  if (distance < 0) {
    Serial.print(F("-1"));
    return;
  }
  Serial.print(distance / 100);
  Serial.write('.');
  byte decimal = distance % 100;
  if (decimal < 10) Serial.write('0');
  Serial.print(decimal);
}

void setup() {
  Serial.begin(115200);
  for (byte i = 0; i < 6; ++i) {
    disablePin(rows[i]);
    disablePin(cols[i]);
  }
  disablePin(2);
  disablePin(13);
  for (byte i = 0; i < 2; ++i) {
    digitalWrite(trigPins[i], LOW);
    pinMode(trigPins[i], OUTPUT);
    pinMode(echoPins[i], INPUT);
  }
  PCMSK2 |= _BV(PCINT21) | _BV(PCINT23);
  PCIFR = _BV(PCIF2);
  PCICR |= _BV(PCIE2);
  lastPing = micros() - PING_GAP_US;
}

void loop() {
  sensorService();
  matrixService();
  serialService();
  if (pairReady && Serial.availableForWrite() >= 32) {
    Serial.print(F("AB1,"));
    printDistance(distances[0]);
    Serial.write(',');
    printDistance(distances[1]);
    Serial.println();
    pairReady = false;
  }
}

