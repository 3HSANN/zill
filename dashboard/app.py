import io
import altair as alt
import matplotlib
matplotlib.use("Agg")           
from matplotlib.figure import Figure
import numpy as np
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st
from zill_core import run_models, wbgt_map

CHANNEL_ID = 3628115                  
GITHUB = "https://github.com/3HSANN/zill"

st.set_page_config(page_title="Zill", page_icon="🌡️", layout="wide")

# ---------- data (cached so clicks don't refetch) ----------
@st.cache_data(ttl=600)
def get_live():
    return run_models()

@st.cache_data(ttl=3600)                # 63 locations, so only once an hour
def get_map():
    return wbgt_map()

@st.cache_data(ttl=60)
def get_sensor():
    try:
        r = requests.get(f"https://api.thingspeak.com/channels/{CHANNEL_ID}/feeds/last.json", timeout=10)
        d = r.json()
        return float(d["field1"]), float(d["field2"]), d["created_at"]
    except Exception:                   # board or service offline: don't break the page
        return None

@st.cache_data(ttl=3600)
def map_png(grid, when):
    """Flat version of the map as PNG bytes, for the export button."""
    fig = Figure(figsize=(9, 7), facecolor="#09090B")
    ax = fig.add_subplot(facecolor="#09090B")
    dots = ax.scatter(grid["lon"], grid["lat"], c=grid["wbgt"], cmap="YlOrRd", marker="h", s=95, linewidths=0)
    for name, lon, lat in [("Dubai", 55.30, 25.23), ("Sharjah", 55.42, 25.35)]:
        ax.text(lon, lat, name, color="#09090B", weight="bold", fontsize=11)
    bar = fig.colorbar(dots, ax=ax, shrink=0.7)
    bar.set_label("WBGT (°C)", color="#FAFAF9")
    bar.ax.tick_params(colors="#FAFAF9")
    ax.set_title(f"Zill · WBGT across Dubai and Sharjah · {when}", color="#FAFAF9", loc="left")
    ax.set_aspect(1.1)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight", facecolor=fig.get_facecolor())
    return buf.getvalue()

# ---------- styling ----------
st.html("""<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&display=swap');
[data-testid="stHeader"] { background: transparent; }
.block-container { padding: 1.4rem 1.6rem 1rem; max-width: 1640px; }
[class*="st-key-card"] { background: #131316; border: 1px solid #27272A; border-radius: 20px; padding: 16px 18px; }
.z-head { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; padding-right: 110px; }
.z-logo { font: 700 30px 'Space Grotesk', sans-serif; }
.z-badge { font-size: 13px; padding: 4px 12px; border-radius: 999px; border: 1px solid #27272A; color: #D4D4D8; }
.z-head a { margin-left: auto; color: #D4D4D8; font-size: 14px; }
.z-label { font-size: 13px; color: #A1A1AA; }
.z-big { font: 600 46px/1.1 'Space Grotesk', sans-serif; font-variant-numeric: tabular-nums; }
.z-mid { font: 600 26px/1.2 'Space Grotesk', sans-serif; font-variant-numeric: tabular-nums; }
.z-note { font-size: 12px; color: #A1A1AA; margin-top: 6px; }
.z-row { display: flex; gap: 26px; margin-top: 4px; }
.z-ring { width: 204px; height: 204px; border-radius: 50%; margin: 10px auto; display: grid; place-items: center; }
.z-ring > div { width: 166px; height: 166px; border-radius: 50%; background: #131316; display: grid;
                place-content: center; text-align: center; }
.z-status { text-align: center; font: 600 18px 'Space Grotesk', sans-serif; }
.z-kpis { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 12px; margin-top: 8px; }
.z-scale { height: 10px; border-radius: 999px; background: linear-gradient(90deg, #FFEDA0, #FDA03C, #F03B20, #800026); }
.z-ends { display: flex; justify-content: space-between; font-size: 12px; color: #A1A1AA; margin-top: 4px; }
</style>""")

try:
    now, live, fc, p, led, hist = get_live()
except Exception:
    st.error("The weather service isn't answering right now. Please try again in a few minutes.")
    st.stop()

when = pd.Timestamp(now["time"]).strftime("%d %b %Y, %H:%M")
color = ["#22C55E", "#FACC15", "#EF4444"][led]
status = ["Safe", "Caution", "Heat alert"][led]

st.html(f"""<div class="z-head"><span class="z-logo">Zill</span>
<span>Heat stress, forecast at the edge</span>
<span class="z-badge">Sharjah · {when}</span>
<a href="{GITHUB}" target="_blank">View on GitHub ↗</a></div>""")

left, mid, right = st.columns([1.05, 1.6, 0.85])

# ---------- left: WBGT now, sensor, chart ----------
with left:
    with st.container(key="card_now"):
        st.html(f"""<div class="z-label">Outdoor WBGT now</div>
        <div class="z-big">{live['wbgt_outdoor']:.1f} °C</div>
        <div class="z-note">1 h ago {live['wbgt_lag1']:.1f}° · 2 h ago {live['wbgt_lag2']:.1f}° ·
        air {now['temperature_2m']:.0f}°, humidity {now['relative_humidity_2m']:.0f}%</div>""")

    with st.container(key="card_sensor"):
        sensor = get_sensor()
        if sensor:
            t_in, h_in, ts = sensor
            age = (pd.Timestamp.now(tz="UTC") - pd.Timestamp(ts)).total_seconds() / 60
            seen = f"{age:.0f} min ago" if age <= 15 else "⚠️ board offline, last known value"
            st.html(f"""<div class="z-label">On-site sensor reading</div>
            <div class="z-row"><div class="z-mid">{t_in:.1f} °C</div><div class="z-mid">{h_in:.0f} % RH</div></div>
            <div class="z-note">DHT11 on the Arduino UNO Q, indoors · {seen}</div>""")
        else:
            st.html('<div class="z-label">On-site sensor reading</div><div class="z-mid">Offline</div>')

    with st.container(key="card_chart"):
        mae = (hist["Actual"] - hist["Forecast"]).abs().mean()
        st.html(f"""<div class="z-label">Last 24 hours: forecast vs actual</div>
        <div class="z-note">Average error {mae:.2f} °C. Replayed from Open-Meteo data;
        "actual" is the surrogate's WBGT.</div>""")
        long = hist.melt("time", var_name="Series", value_name="WBGT").dropna()
        chart = alt.Chart(long).mark_line(strokeWidth=2.5).encode(
            x=alt.X("time:T", title=None, axis=alt.Axis(format="%H:%M", tickCount=6, grid=False)),
            y=alt.Y("WBGT:Q", title="°C", scale=alt.Scale(zero=False), axis=alt.Axis(tickCount=5)),
            color=alt.Color("Series:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["Actual", "Forecast"], range=["#4FA3FF", "#FF9F43"])),
            tooltip=[alt.Tooltip("time:T", format="%d %b %H:%M"), "Series:N",
                     alt.Tooltip("WBGT:Q", format=".1f")],
        ).properties(height=312, background="transparent")
        st.altair_chart(chart)

with mid:
    with st.container(key="card_map"):
        try:
            grid = get_map().copy()
        except Exception:
            grid = None
        if grid is None:
            st.info("The map data isn't available right now.")
        else:
            lo, hi = grid["wbgt"].min(), grid["wbgt"].max()
            t = (grid["wbgt"] - lo) / max(hi - lo, 0.1)      
            stops = [0, 0.33, 0.66, 1]                       
            grid["r"] = np.interp(t, stops, [255, 253, 240, 128]).astype(int)
            grid["g"] = np.interp(t, stops, [237, 160, 59, 0]).astype(int)
            grid["b"] = np.interp(t, stops, [160, 60, 32, 38]).astype(int)
            grid["height"] = 200 + 3000 * t
            grid["label"] = grid["wbgt"].map("{:.1f} °C".format)

            head, toggle, button = st.columns([2.2, 1, 1], vertical_alignment="center")
            head.html("""<div class="z-label">WBGT across Dubai and Sharjah, now</div>
            <div class="z-note">63 weather points through the model, interpolated.</div>""")
            view = toggle.segmented_control("Map view", ["3D", "Flat"], default="3D",
                                            label_visibility="collapsed")
            flat = view == "Flat"
            button.download_button("Export PNG", map_png(grid[["lat", "lon", "wbgt"]], when),
                                   file_name="zill-wbgt-map.png", mime="image/png", width="stretch")

            layer = pdk.Layer("ColumnLayer", grid, get_position=["lon", "lat"], get_elevation="height",
                              get_fill_color=["r", "g", "b", 130], radius=560, disk_resolution=6,
                              angle=30, pickable=True, extruded=not flat)
            st.pydeck_chart(pdk.Deck(layers=[layer], map_provider="carto", map_style="dark",
                initial_view_state=pdk.ViewState(latitude=25.28, longitude=55.36, zoom=9.35,
                                                 pitch=0 if flat else 45, bearing=0 if flat else -20),
                tooltip={"text": "WBGT {label}"}), height=540, key=f"map_{view}")
            st.html(f"""<div class="z-scale"></div><div class="z-ends"><span>{lo:.1f} °C</span>
            <span>colours show the range right now, not danger</span><span>{hi:.1f} °C</span></div>""")

# ---------- right: alert and model scores ----------
with right:
    with st.container(key="card_alert"):
        st.html(f"""<div class="z-label">Heat alert chance, next 3 h</div>
        <div class="z-ring" style="background: conic-gradient({color} {p * 100:.0f}%, #27272A 0)">
        <div><div class="z-big" style="font-size:44px">{p:.0%}</div></div></div>
        <div class="z-status"><span style="color:{color}">●</span> {status}</div>
        <div class="z-note" style="text-align:center">Red at 40 % chance, or a forecast of 32 °C</div>""")

    with st.container(key="card_forecast"):
        st.html(f"""<div class="z-label">Forecast in 1 hour</div>
        <div class="z-big">{fc:.1f} °C</div>
        <div class="z-note">{fc - live['wbgt_outdoor']:+.1f}° from now</div>""")

    with st.container(key="card_models"):
        st.html("""<div class="z-label">Model scores, summer 2025 test</div><div class="z-kpis">
        <div><div class="z-mid">0.51°</div><div class="z-note">forecast error</div></div>
        <div><div class="z-mid">31%</div><div class="z-note">better than baseline</div></div>
        <div><div class="z-mid">0.87</div><div class="z-note">alert recall</div></div>
        <div><div class="z-mid">0.17°</div><div class="z-note">surrogate error</div></div></div>
        <div class="z-note">The same 3 models also run on the Arduino UNO Q.</div>""")
