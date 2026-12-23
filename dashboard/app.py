import altair as alt
import streamlit as st
from zill_core import run_models
import numpy as np
import pydeck as pdk
from zill_core import run_models, wbgt_map

st.set_page_config(page_title="Zill", page_icon="🌡️", layout="wide")

@st.cache_data(ttl=600)                 # reuse the result for 10 min
def get_live():
    return run_models()

now, live, fc, p, led, hist = get_live()

# ---------- header + live tiles ----------
st.title("Zill: heat stress, forecast at the edge")
st.caption(f"Sharjah · {now['time'].replace('T', ' ')} · Open-Meteo + 3 models")

c1, c2, c3 = st.columns(3)
c1.metric("WBGT now", f"{live['wbgt_outdoor']:.1f} °C")
c2.metric("Forecast +1 h", f"{fc:.1f} °C",
          f"{fc - live['wbgt_outdoor']:+.1f}", delta_color="inverse")
c3.metric("Heat alert chance (3 h)", f"{p:.0%}")

st.markdown(f"### Status: {['🟢 Safe', '🟡 Caution', '🔴 Heat alert'][led]}")

# ---------- on-site sensor ----------
import pandas as pd
import requests
CHANNEL_ID = 3628115           

@st.cache_data(ttl=60)
def get_sensor():
    try:
        r = requests.get(f"https://api.thingspeak.com/channels/{CHANNEL_ID}/feeds/last.json", timeout=10)
        d = r.json()
        return float(d["field1"]), float(d["field2"]), d["created_at"]
    except Exception:                   # board or service offline: don't break the page
        return None

st.subheader("On-site sensor reading")
sensor = get_sensor()
if sensor:
    t_in, h_in, ts = sensor
    age = (pd.Timestamp.now(tz="UTC") - pd.Timestamp(ts)).total_seconds() / 60
    s1, s2 = st.columns(2)
    s1.metric("Temperature", f"{t_in:.1f} °C")
    s2.metric("Humidity", f"{h_in:.0f} %")
    st.caption(f"DHT11 on the Arduino UNO Q, indoors · {age:.0f} min ago"
               + (" · ⚠️ board offline" if age > 15 else ""))
else:
    st.info("Sensor offline")


# ---------- last 24 h chart ----------
st.subheader("Last 24 hours: forecast vs actual")
mae = (hist["Actual"] - hist["Forecast"]).abs().mean()
st.caption(f"Average error {mae:.2f} °C. Replayed from Open-Meteo data; 'actual' is the surrogate's WBGT.")

long = hist.melt("time", var_name="Series", value_name="WBGT").dropna()
chart = alt.Chart(long).mark_line(strokeWidth=3).encode(
    x=alt.X("time:T", title=None, axis=alt.Axis(format="%H:%M")),
    y=alt.Y("WBGT:Q", title="WBGT (°C)", scale=alt.Scale(zero=False)),
    color=alt.Color("Series:N", title=None,
                    scale=alt.Scale(domain=["Actual", "Forecast"], range=["#4FA3FF", "#FF9F43"])),
    tooltip=[alt.Tooltip("time:T", format="%d %b %H:%M"), "Series:N", alt.Tooltip("WBGT:Q", format=".1f")])
st.altair_chart(chart)

# ---------- heat map ----------
@st.cache_data(ttl=3600)                # 63 locations, so only once an hour
def get_map():
    return wbgt_map()

grid = get_map().copy()
lo, hi = grid["wbgt"].min(), grid["wbgt"].max()
t = (grid["wbgt"] - lo) / max(hi - lo, 0.1)          # 0 = coolest, 1 = hottest
stops = [0, 0.33, 0.66, 1]                           # pale yellow -> orange -> red -> dark red
grid["r"] = np.interp(t, stops, [255, 253, 240, 128]).astype(int)
grid["g"] = np.interp(t, stops, [237, 160, 59, 0]).astype(int)
grid["b"] = np.interp(t, stops, [160, 60, 32, 38]).astype(int)
grid["height"] = 200 + 3000 * t
grid["label"] = grid["wbgt"].map("{:.1f} °C".format)

st.subheader("WBGT across Dubai and Sharjah")
st.caption(f"Now: {lo:.1f} to {hi:.1f} °C. Weather at 63 points, interpolated. Drag to pan, right-drag to tilt.")
layer = pdk.Layer("ColumnLayer", grid, get_position=["lon", "lat"], get_elevation="height",
                  get_fill_color=["r", "g", "b", 120], radius=560, disk_resolution=6,
                  angle=30, pickable=True)
st.pydeck_chart(pdk.Deck(layers=[layer], map_provider="carto", map_style="dark",
    initial_view_state=pdk.ViewState(latitude=25.27, longitude=55.38, zoom=9.8, pitch=45, bearing=-20),
    tooltip={"text": "WBGT {label}"}))