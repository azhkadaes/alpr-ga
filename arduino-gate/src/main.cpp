// ALPR-controlled gate.
//
// Same wiring as the original distance-sensor sketch (D:/Apps/PlatformIO/Projects/gate-access, src/main.cpp),
// but the gate opens only when the ALPR system says so: the gate controller on the PC
// (`python -m app.worker.controller --gate arduino`) sends "OPEN" over
// USB serial after a whitelisted plate is read. The distance sensor then closes the gate once the
// vehicle has passed, and still keeps it from closing on a vehicle.
//
// Serial protocol, 9600 baud, one line per message:
//   PC -> Arduino: OPEN | STATUS | SHOW <top row>|<bottom row>
//   Arduino -> PC: READY (after reset) | ACK OPEN | GATE OPEN | GATE CLOSED | ACK SHOW
//
// SHOW puts a passage outcome on the LCD (the plate read, and DITERIMA, DITOLAK or GAGAL BACA) for
// DECISION_SHOW_MS; the LCD then goes back to the gate's status.
#include <Arduino.h>
#include <Servo.h>
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>

// traffic light module
const byte RED_PIN = 6;
const byte YELLOW_PIN = 7;
const byte GREEN_PIN = 8;

// hc-sr04 sensor
const byte TRIG_PIN = 9;
const byte ECHO_PIN = 10;

// sg90 servo
const byte SERVO_PIN = 5;

const int CLOSED_ANGLE = 90;
const int OPEN_ANGLE = 0;
const unsigned long YELLOW_WARNING_MS = 700UL;
const unsigned long SERVO_TRAVEL_MS = 500UL;

// A vehicle this close is at the gate; the gate closes once it is this far again.
const float VEHICLE_AT_GATE_CM = 10.0;
const float CLOSED_DISTANCE_CM = 15.0;

// An opened gate that no vehicle reaches closes again after this long.
const unsigned long NO_VEHICLE_TIMEOUT_MS = 1500UL;

const byte LCD_COLUMNS = 16;
const unsigned long DECISION_SHOW_MS = 5000UL;
const byte LCD_ROWS = 2;

Servo gateServo;
bool gateOpen = false;
bool vehicleSeen = false;
unsigned long openedAt = 0;

hd44780_I2Cexp lcd;
bool lcdReady = false;

// Fits "SHOW " and two 16-character rows with their separator.
char command[40];

char decisionTop[LCD_COLUMNS + 1];
char decisionBottom[LCD_COLUMNS + 1];
bool showingDecision = false;
unsigned long decisionShownAt = 0;
byte commandLength = 0;

void startDisplay() {
  Wire.begin();
#if defined(WIRE_HAS_TIMEOUT)
  Wire.setWireTimeout(2500, true);
#endif
  const int status = lcd.begin(LCD_COLUMNS, LCD_ROWS);
#if defined(WIRE_HAS_TIMEOUT)
  if (Wire.getWireTimeoutFlag()) return;
#endif
  if (status != 0) return;
  lcdReady = true;
  lcd.backlight();
}

void padLcdRow(size_t printed) {
  for (; printed < LCD_COLUMNS; ++printed) lcd.write(' ');
}

void showStatus(float distance) {
  if (!lcdReady) return;
  if (showingDecision && millis() - decisionShownAt < DECISION_SHOW_MS) {
    lcd.setCursor(0, 0);
    padLcdRow(lcd.print(decisionTop));
    lcd.setCursor(0, 1);
    padLcdRow(lcd.print(decisionBottom));
    return;
  }
  showingDecision = false;
  lcd.setCursor(0, 0);
  padLcdRow(lcd.print(gateOpen ? F("Gate OPEN") : F("Gate CLOSED")));
  lcd.setCursor(0, 1);
  if (!gateOpen) {
    padLcdRow(lcd.print(F("Waiting ALPR")));
  } else if (distance < 0) {
    padLcdRow(lcd.print(F("No echo")));
  } else {
    size_t printed = lcd.print(F("Dist: "));
    printed += lcd.print(distance, 1);
    printed += lcd.print(F(" cm"));
    padLcdRow(printed);
  }
}

void setLights(bool red, bool yellow, bool green) {
  digitalWrite(RED_PIN, red ? HIGH : LOW);
  digitalWrite(YELLOW_PIN, yellow ? HIGH : LOW);
  digitalWrite(GREEN_PIN, green ? HIGH : LOW);
}

// measure distance, return -1 if no echo arrives
float readDistanceCm() {
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  unsigned long duration = pulseIn(ECHO_PIN, HIGH, 30000UL);
  if (duration == 0) return -1;
  return duration * 0.0343 / 2.0;
}

void reportGate() {
  Serial.println(gateOpen ? F("GATE OPEN") : F("GATE CLOSED"));
}

void openGate() {
  if (!gateOpen) {
    setLights(false, true, false);
    delay(YELLOW_WARNING_MS);
    gateServo.write(OPEN_ANGLE);
    delay(SERVO_TRAVEL_MS);
    gateOpen = true;
    setLights(false, false, true);
  }
  // A second OPEN while open restarts the wait for a vehicle. The gate controller never sends one: it asks
  // for STATUS and holds the next vehicle's OPEN until the gate has closed.
  vehicleSeen = false;
  openedAt = millis();
  reportGate();
}

void closeGate() {
  setLights(false, true, false);
  delay(YELLOW_WARNING_MS);

  float distance = readDistanceCm();

  // A vehicle can enter the sensor zone during the warning.
  if (distance >= 0 && distance < CLOSED_DISTANCE_CM) {
    setLights(false, false, true);
    return;
  }
  gateServo.write(CLOSED_ANGLE);
  delay(SERVO_TRAVEL_MS);

  gateOpen = false;
  vehicleSeen = false; 
  
  setLights(true, false, false);
  reportGate();
}

// Copies at most one LCD row of text, stopping at the row separator.
const char *copyRow(const char *text, char *row) {
  byte length = 0;
  while (*text && *text != '|' && length < LCD_COLUMNS) row[length++] = *text++;
  row[length] = '\0';
  while (*text && *text != '|') ++text;
  return *text == '|' ? text + 1 : text;
}

void showDecision(const char *rows) {
  copyRow(copyRow(rows, decisionTop), decisionBottom);
  showingDecision = true;
  decisionShownAt = millis();
  Serial.println(F("ACK SHOW"));
  showStatus(-1);
}

void handleCommand() {
  command[commandLength] = '\0';
  commandLength = 0;
  if (strcmp(command, "OPEN") == 0) {
    Serial.println(F("ACK OPEN"));
    openGate();
  } else if (strncmp(command, "SHOW ", 5) == 0) {
    showDecision(command + 5);
  } else if (strcmp(command, "STATUS") == 0) {
    reportGate();
  }
}

void readCommands() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      handleCommand();
    } else if (commandLength < sizeof(command) - 1) {
      command[commandLength++] = c;
    }
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
  pinMode(RED_PIN, OUTPUT);
  pinMode(YELLOW_PIN, OUTPUT);
  pinMode(GREEN_PIN, OUTPUT);

  // start with gate closed, red light
  setLights(true, false, false);
  gateServo.attach(SERVO_PIN);
  gateServo.write(CLOSED_ANGLE);
  startDisplay();
  showStatus(-1);
  delay(500);
  Serial.println(F("READY"));
}

void loop() {
  readCommands();
  float distance = readDistanceCm();
  if (gateOpen) {
    if (distance >= 0 && distance <= VEHICLE_AT_GATE_CM) vehicleSeen = true;
    // Close once the vehicle has passed, or when none came; closeGate refuses while anything is under it.
    // if (distance >= CLOSED_DISTANCE_CM &&
    //     (vehicleSeen || millis() - openedAt >= NO_VEHICLE_TIMEOUT_MS)) {
    //   closeGate();
    // }

    // auto close 
    bool gateAreaClear = 
    distance < 0 || distance >= CLOSED_DISTANCE_CM;

    // make sure gate area clear/vehivle passed 
    bool vehiclePassed = vehicleSeen && gateAreaClear;

    // autoclose when no vehicle pass (timeout)
    bool timeoutReached = millis() - openedAt >= NO_VEHICLE_TIMEOUT_MS;
  
    if(gateAreaClear && (vehiclePassed || timeoutReached)) {
      closeGate();
    }
  }
  showStatus(distance);
  delay(100);
}
