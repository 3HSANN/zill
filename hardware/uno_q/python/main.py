import json, time
import numpy as np
import requests
from datetime import datetime
from pathlib import Path
from arduino.app_utils import App, Bridge

HERE = Path(__file__).parent

# ---------- load the three exported models ----------
m = json.loads((HERE / "model.json").read_text())              # Model 2: WBGT +1 h
a = json.loads((HERE / "alert_model.json").read_text())        # heat alert classifier
s = json.loads((HERE / "wbgt_surrogate.json").read_text())     # WBGT surrogate

# ---------- inference (numpy only) ----------
def surrogate_predict(row):
    x = np.array([row[c] for c in s["inputs"]], dtype=float)
    z = (x - np.array(s["mean"])) / np.array(s["std"])
    hidden = np.maximum(0, z @ np.array(s["W1"]) + np.array(s["b1"]))
    return float(hidden @ np.array(s["W2"]).ravel() + s["b2"][0])

def predict(row):
    x = np.array([row[c] for c in m["features"]], dtype=float)
    return float(np.dot(m["weights"], x) + m["bias"])

def alert_prob(row):
    x = np.array([row[c] for c in a["features"]], dtype=float)
    z = (x - np.array(a["mean"])) / np.array(a["std"])
    return float(1 / (1 + np.exp(-(np.dot(a["weights"], z) + a["bias"]))))

#------- SQL Lite --------
import sqlite3

db = sqlite3.connect(HERE / "zill.db", check_same_thread=False)  
db.execute("""CREATE TABLE IF NOT EXISTS readings (
    time TEXT PRIMARY KEY,      -- '2026-12-22T13:00', one row per hour
    wbgt_now REAL, wbgt_fc REAL, alert_p REAL, led INTEGER,
    temp_out REAL, rh_out REAL, temp_in REAL, rh_in REAL)""")
db.commit()

latest_dht = {"t": None, "h": None} 


    

# ---------- live weather (Open-Meteo) ----------
URL = "https://api.open-meteo.com/v1/forecast"
PARAMS = {
    "latitude": 25.35, "longitude": 55.42,
    "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,"
              "surface_pressure,wind_speed_10m,shortwave_radiation",
    "wind_speed_unit": "ms", "timezone": "Asia/Dubai",
    "past_hours": 3, "forecast_hours": 2,
}

def fetch_weather():
    r = requests.get(URL, params=PARAMS, timeout=10)
    r.raise_for_status()
    h = r.json()["hourly"]
    return [dict(zip(h.keys(), vals)) for vals in zip(*h.values())]

def time_feats(t):
    dt = datetime.fromisoformat(t)
    h, doy = dt.hour, dt.timetuple().tm_yday
    return {"hour_sin": np.sin(2*np.pi*h/24),   "hour_cos": np.cos(2*np.pi*h/24),
            "doy_sin":  np.sin(2*np.pi*doy/365), "doy_cos":  np.cos(2*np.pi*doy/365)}

def wbgt_at(row):
    return surrogate_predict({**row, **time_feats(row["time"])})

# ---------- decision ----------
def pick_led(wbgt_next, p_alert):
    if p_alert >= 0.4 or wbgt_next >= 32: return 2   # red
    if wbgt_next >= 29:                   return 1   # yellow
    return 0                                         # green

def update():
    rows = fetch_weather()
    lag2, lag1, now, nxt = rows[-4], rows[-3], rows[-2], rows[-1]
    live = {"wbgt_outdoor": wbgt_at(now), "wbgt_lag1": wbgt_at(lag1), "wbgt_lag2": wbgt_at(lag2),
            **time_feats(now["time"]),
            "temperature_2m": now["temperature_2m"], "relative_humidity_2m": now["relative_humidity_2m"],
            "wind_speed_10m": now["wind_speed_10m"], "shortwave_radiation": now["shortwave_radiation"],
            "sw_next": nxt["shortwave_radiation"]}
    fc, p = predict(live), alert_prob(live)
    led = pick_led(fc, p)
    Bridge.call("set_led", led)                      # Python -> sketch
    print(f"[{now['time']}] WBGT now {live['wbgt_outdoor']:.1f} | +1h {fc:.1f} | "
          f"alert {p:.2f} -> {['GREEN', 'YELLOW', 'RED'][led]}")
    
    db.execute("INSERT OR REPLACE INTO readings VALUES (?,?,?,?,?,?,?,?,?)",
               (now["time"], live["wbgt_outdoor"], fc, p, led,
                now["temperature_2m"], now["relative_humidity_2m"],
                latest_dht["t"], latest_dht["h"]))
    db.commit()
    print("rows logged:", db.execute("SELECT COUNT(*) FROM readings").fetchone()[0])

# ---------- DHT11 from the sketch ----------
def on_dht(temp, hum):
    latest_dht["t"], latest_dht["h"] = temp, hum

# ---------- main loop ----------
TS_KEY = (HERE / "thingspeak_key.txt").read_text().strip()

def send_reading():
    t, h = latest_dht["t"], latest_dht["h"]
    if t is None or np.isnan(t) or np.isnan(h):      
        return
    r = requests.post("https://api.thingspeak.com/update", timeout=10,
                      data={"api_key": TS_KEY, "field1": round(t, 1), "field2": round(h)})
    print("sent to ThingSpeak, entry", r.text)      

last = 0
last_sent = 0
def loop():
    global last, last_sent
    if time.time() - last >= 3600:                   
        try:
            update()
        except Exception as e:
            print("update failed:", e)
    if latest_dht["t"] is not None and time.time() - last_sent >= 300:   
        last_sent = time.time()
        try:
            send_reading()
        except Exception as e:
            print("send failed:", e)
    time.sleep(1)

Bridge.provide("dht", on_dht)
App.run(user_loop=loop)