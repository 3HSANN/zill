import altair as alt
import streamlit as st
from zill_core import run_models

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