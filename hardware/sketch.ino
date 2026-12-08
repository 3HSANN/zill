// Zill prototype: heat traffic light on Arduino UNO Q
// Reads temperature + humidity from a DHT11, estimates shade WBGT,
// and lights green / yellow / red. Red blinks at the highest level.
// Yellow blinks if the sensor is not reading.
//
// Uses the DHTesp library ("DHT sensor library for ESPx" by beegee_tokyo),
// because the Adafruit DHT library does not read reliably on the UNO Q.
//
// IMPORTANT for the pitch: this is an ESTIMATED shade WBGT from temperature
// and humidity only (no globe/radiant-heat sensor, no wind). It is a demo,
// not a calibrated measurement.
//
// Libraries:
//   - DHTesp: App Lab's library search doesn't list it, so DHTesp.h and
//     DHTesp.cpp (from github.com/beegee-tokyo/DHTesp) sit in the sketch folder
//   - Arduino_RouterBridge (for Monitor, which prints to the App Lab console;
//     on the UNO Q, Serial does NOT show up in App Lab)

#include <Arduino_RouterBridge.h>
#include "DHTesp.h"   // library files copied into the sketch folder
#include <math.h>

// ---------- Settings ----------
const int DHT_PIN = 2;

const int GREEN_PIN  = 9;
const int YELLOW_PIN = 10;
const int RED_PIN    = 11;

// Demo thresholds (estimated WBGT, °C). Red levels follow Singapore MOM's
// break thresholds for heavy work (32 °C and 33 °C). Easy to change.
const float YELLOW_FROM = 29.0;
const float RED_FROM    = 32.0;
const float BLINK_FROM  = 33.0;

const unsigned long READ_EVERY_MS = 3000;  // DHT22 needs >= 2 s between reads
// ------------------------------

DHTesp dht;

float lastWbgt = NAN;
unsigned long lastRead = 0;
unsigned long lastBlink = 0;
bool blinkOn = true;

// Simplified shade WBGT (Australian Bureau of Meteorology approximation):
// WBGT = 0.567*T + 0.393*e + 3.94, where e = water vapour pressure in hPa.
float estimateWbgt(float tempC, float rh) {
  float e = (rh / 100.0) * 6.105 * exp(17.27 * tempC / (237.7 + tempC));
  return 0.567 * tempC + 0.393 * e + 3.94;
}

void setLights(bool g, bool y, bool r) {
  digitalWrite(GREEN_PIN,  g ? HIGH : LOW);
  digitalWrite(YELLOW_PIN, y ? HIGH : LOW);
  digitalWrite(RED_PIN,    r ? HIGH : LOW);
}

void setup() {
  Monitor.begin();
  pinMode(GREEN_PIN,  OUTPUT);
  pinMode(YELLOW_PIN, OUTPUT);
  pinMode(RED_PIN,    OUTPUT);
  dht.setup(DHT_PIN, DHTesp::DHT11);   // blue sensor = DHT11 (white = DHT22)

  // Startup check: each LED on in turn
  setLights(true, false, false);  delay(300);
  setLights(false, true, false);  delay(300);
  setLights(false, false, true);  delay(300);
  setLights(false, false, false);

  delay(2000);  // give the DHT22 time to settle after power-up
  Monitor.println("Zill heat light started (DHTesp)");
}

void loop() {
  unsigned long now = millis();

  // Read the sensor every few seconds
  if (now - lastRead >= READ_EVERY_MS) {
    lastRead = now;
    TempAndHumidity v = dht.getTempAndHumidity();

    if (dht.getStatus() != DHTesp::ERROR_NONE || isnan(v.temperature) || isnan(v.humidity)) {
      Monitor.println(String("Sensor read failed: ") + dht.getStatusString());
      lastWbgt = NAN;
    } else {
      lastWbgt = estimateWbgt(v.temperature, v.humidity);
      String level = (lastWbgt >= BLINK_FROM)  ? "RED (blink)" :
                     (lastWbgt >= RED_FROM)    ? "RED" :
                     (lastWbgt >= YELLOW_FROM) ? "YELLOW" : "GREEN";
      Monitor.println("Temp " + String(v.temperature, 1) + " C | Humidity " +
                      String(v.humidity, 0) + " % | Est. WBGT " +
                      String(lastWbgt, 1) + " C | " + level);
    }
  }

  // Update LEDs
  if (isnan(lastWbgt)) {
    // Sensor problem: yellow blinks slowly
    if (now - lastBlink >= 500) { lastBlink = now; blinkOn = !blinkOn; }
    setLights(false, blinkOn, false);
  } else if (lastWbgt >= BLINK_FROM) {
    if (now - lastBlink >= 300) { lastBlink = now; blinkOn = !blinkOn; }
    setLights(false, false, blinkOn);
  } else if (lastWbgt >= RED_FROM) {
    setLights(false, false, true);
  } else if (lastWbgt >= YELLOW_FROM) {
    setLights(false, true, false);
  } else {
    setLights(true, false, false);
  }
}
