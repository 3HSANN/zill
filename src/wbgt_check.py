import pandas as pd
from wbgt import wbgt_simple

df = pd.read_csv("data/sharjah_hourly.csv")
df["wbgt"] = wbgt_simple(df["temperature_2m"], df["relative_humidity_2m"])
print(df["wbgt"].describe())
print(df.nlargest(10, "wbgt")[["time", "temperature_2m", "relative_humidity_2m", "wbgt"]])
df.to_csv("data/sharjah_wbgt.csv", index = False)



