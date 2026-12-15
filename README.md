# Zill: heat-stress station with ML forecasting

Zill measures temperature and humidity, estimates **WBGT** (wet-bulb globe temperature, the standard heat-stress index), and shows the risk level on a traffic light. It also uses machine learning to **forecast WBGT ahead**. The models are trained on a laptop and are designed to run on the **Arduino UNO Q** itself.

![Zill station](hardware/photos/PHOTO_NAME.jpg)
<!-- Replace PHOTO_NAME.jpg with your best photo from hardware/photos/ -->

## What it does
- **Station:** a DHT11 sensor on an Arduino UNO Q reads temperature and humidity, estimates WBGT, and lights a green, yellow or red LED for the heat risk.
- **Forecast:** a linear regression model predicts WBGT 1 hour ahead from recent readings and the time of day.
- **Planned:** a heat-alert classifier (logistic regression), a Streamlit dashboard, logging to SQLite, and on-device inference on the UNO Q's Linux side.

## Hardware
| Part | Connection |
|---|---|
| Arduino UNO Q | — |
| DHT11 temperature/humidity module | S → D2, + → 3V3, − → GND |
| Green / yellow / red LEDs + 220 Ω resistors | D9 / D10 / D11 → GND rail |

The sketch is in `hardware/`. It uses the [DHTesp](https://github.com/beegee-tokyo/DHTesp) library by beegee_tokyo (GPL-3.0), copied into the sketch folder because App Lab doesn't list it for the UNO Q. Adafruit's DHT library didn't produce readings on the UNO Q.

## Project structure
```
data/        weather data (Open-Meteo) and calculated WBGT
notebooks/   exploration and model experiments
src/         reusable code: data download, WBGT function, models
dashboard/   dashboard app and result plots
hardware/    UNO Q sketch, DHTesp library, photos
```

## Setup
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Model results: predicting WBGT 1 hour ahead

**Data:** hourly Sharjah weather from Open-Meteo, May to Sep 2025. WBGT is calculated with `wbgt_simple` (temperature and humidity only).
**Split:** by date. The first 80% (May to Aug) is used for training and the last 20% (about September) for testing. The split is not random, so the model is always tested on a future it hasn't seen.
**Metric:** mean absolute error (MAE) in °C on the test set. Lower is better.

| Model | Features | Test MAE (°C) | vs baseline |
|---|---|---|---|
| Baseline | "next hour = this hour" | 0.490 | — |
| Linear, 1 feature | WBGT now | 0.485 | 1% better |
| **Linear, multi-feature (v2)** | WBGT now, 1 h ago, 2 h ago, hour of day (sin/cos) | **0.415** | **15% better** |
| Linear, + weather | v2 + temperature, humidity, wind, solar radiation | 0.417 | 15% better (no gain over v2) |

![Baseline](dashboard/model_baseline.png)
![1-feature model](dashboard/model_1feature.png)
![Multi-feature model](dashboard/model_multi.png)
![Multi-feature + weather model](dashboard/model_weather.png)
![MAE comparison](dashboard/model_comparison.png)

### Findings
- **One feature isn't enough.** With only "WBGT now", the model learns w ≈ 0.96 and b ≈ 1.32, which is almost a copy of the current value. Its predictions run about one hour behind reality, especially at sunrise and sunset.
- **Trend and time of day fix most of the lag.** The learned weights (+1.23 on now, −0.37 on 1 h ago) mean the model projects the recent trend forward: if WBGT rose last hour, it expects it to keep rising. This cut the error by 15% against the baseline.
- **Remaining errors** are overshoots at daily peaks (the trend continues past the turning point) and late reactions to sudden drops (sunset, sea breeze).
- **Weather features added nothing (0.417 vs 0.415).** `wbgt_simple` is calculated only from temperature and humidity, so they're already inside WBGT. Wind and solar radiation don't appear in the formula, so they can't affect the target. v2 is kept as the simpler model with equal accuracy.

### Limitations and next steps
- **`wbgt_simple` ignores sun and wind**, which drive real outdoor WBGT. It also produces values up to 39 °C, which is higher than realistic outdoor WBGT in the UAE. The next step is an outdoor WBGT estimate that includes solar radiation and wind, after which the weather features should start to matter.
- **The test set is mostly September,** which is slightly cooler than peak summer.
- **Only one summer of data so far.** More years would make the evaluation more reliable.

## Progress log
- **Dec 8:** repo and Python set up; station working on the UNO Q (DHT11 + LEDs), tested with a hair dryer.
- **Dec 14:** downloaded Sharjah hourly weather (May to Sep 2025) and wrote the WBGT function.
- **Dec 15:** baseline, 1-feature and multi-feature forecast models; multi-feature model 15% better than baseline.

## Learning
The models were built alongside Andrew Ng's *Supervised Machine Learning: Regression and Classification* (DeepLearning.AI / Stanford, Coursera).

## License
The hardware sketch uses DHTesp by beegee_tokyo, licensed under GPL-3.0 (see `hardware/LICENSE`).
