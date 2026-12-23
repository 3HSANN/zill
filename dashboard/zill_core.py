import json
import numpy as np
import pandas as pd
import requests
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).parent.parent / "src"          
m = json.loads((SRC / "model.json").read_text())
a = json.loads((SRC / "alert_model.json").read_text())
s = json.loads((SRC / "wbgt_surrogate.json").read_text())

# ---------- inference (numpy only, same as the board) ----------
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

# ---------- live weather ----------
URL = "https://api.open-meteo.com/v1/forecast"
PARAMS = {
    "latitude": 25.35, "longitude": 55.42,
    "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,"
              "surface_pressure,wind_speed_10m,shortwave_radiation",
    "wind_speed_unit": "ms", "timezone": "Asia/Dubai",
    "past_hours": 27, "forecast_hours": 2,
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

def pick_led(wbgt_next, p_alert):
    if p_alert >= 0.4 or wbgt_next >= 32: return 2   # red
    if wbgt_next >= 29:                   return 1   # yellow
    return 0                                         # green

def features_at(rows, i):
    """All model inputs for hour i (needs 2 hours before it and 1 after)."""
    now, nxt = rows[i], rows[i + 1]
    return {"wbgt_outdoor": wbgt_at(now),
            "wbgt_lag1": wbgt_at(rows[i - 1]), "wbgt_lag2": wbgt_at(rows[i - 2]),
            **time_feats(now["time"]),
            "temperature_2m": now["temperature_2m"], "relative_humidity_2m": now["relative_humidity_2m"],
            "wind_speed_10m": now["wind_speed_10m"], "shortwave_radiation": now["shortwave_radiation"],
            "sw_next": nxt["shortwave_radiation"]}

def history(rows):
    out = []
    for i in range(3, len(rows)):
        actual = wbgt_at(rows[i]) if i < len(rows) - 1 else None   # last hour hasn't happened yet
        out.append({"time": rows[i]["time"], "Actual": actual,
                    "Forecast": predict(features_at(rows, i - 1))})  # made 1 h earlier
    df = pd.DataFrame(out)
    df["time"] = pd.to_datetime(df["time"])
    return df

def run_models():
    rows = fetch_weather()
    i = len(rows) - 2                                # index of "now"
    live = features_at(rows, i)
    fc, p = predict(live), alert_prob(live)
    return rows[i], live, fc, p, pick_led(fc, p), history(rows)

# ---------- WBGT map: 7 x 9 weather points -> surrogate -> fine hex grid ----------
LATS = np.linspace(25.10, 25.45, 7)
LONS = np.linspace(55.10, 55.60, 9)
# rough coastline, so no hexagons are drawn over the sea
COAST_LAT = [25.10, 25.14, 25.20, 25.27, 25.34, 25.38, 25.45]
COAST_LON = [55.15, 55.19, 55.24, 55.29, 55.37, 55.40, 55.47]

def wbgt_map():
    la, lo = np.meshgrid(LATS, LONS, indexing="ij")
    q = {**PARAMS, "past_hours": 0, "forecast_hours": 1,       # only the current hour
         "latitude":  ",".join(f"{v:.4f}" for v in la.ravel()),
         "longitude": ",".join(f"{v:.4f}" for v in lo.ravel())}
    r = requests.get(URL, params=q, timeout=30)
    r.raise_for_status()
    vals = [wbgt_at({k: v[0] for k, v in loc["hourly"].items()}) for loc in r.json()]
    grid = np.array(vals).reshape(la.shape)

    out = []
    for i, lat in enumerate(np.arange(25.10, 25.45, 0.0078)):
        row = [np.interp(lat, LATS, grid[:, j]) for j in range(len(LONS))]
        for lon in np.arange(55.10, 55.60, 0.01) + (i % 2) * 0.005:   # shift every 2nd row
            if lon >= np.interp(lat, COAST_LAT, COAST_LON):
                out.append({"lat": lat, "lon": lon, "wbgt": float(np.interp(lon, LONS, row))})
    return pd.DataFrame(out)