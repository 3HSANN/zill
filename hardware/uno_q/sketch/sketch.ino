#include <Arduino_RouterBridge.h>
#include "DHTesp.h"

DHTesp dht;
const int DHT_PIN    = 2;
const int GREEN_PIN  = 9;  
const int YELLOW_PIN = 10;
const int RED_PIN    = 11;

void set_led(int level) {
  digitalWrite(GREEN_PIN,  level == 0);
  digitalWrite(YELLOW_PIN, level == 1);
  digitalWrite(RED_PIN,    level == 2);
}

void setup() {
  pinMode(GREEN_PIN, OUTPUT);
  pinMode(YELLOW_PIN, OUTPUT);
  pinMode(RED_PIN, OUTPUT);
  Bridge.begin();
  Bridge.provide("set_led", set_led);   
  dht.setup(DHT_PIN, DHTesp::DHT11);
}

void loop() {
  TempAndHumidity v = dht.getTempAndHumidity();
  Bridge.notify("dht", v.temperature, v.humidity);  
  delay(5000);
}