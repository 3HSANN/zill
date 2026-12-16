import requests, pandas as pd
url = "https://archive-api.open-meteo.com/v1/archive"
p = {"latitude": 25.35, "longitude": 55.42,
     "start_date": "2023-05-01", "end_date": "2025-09-30",
     "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m,shortwave_radiation,direct_radiation,diffuse_radiation,surface_pressure",
     "wind_speed_unit": "ms",
     "timezone": "Asia/Dubai"}
h = requests.get(url, params=p).json()["hourly"]
pd.DataFrame(h).to_csv("data/sharjah_hourly.csv", index=False)