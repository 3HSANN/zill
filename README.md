# Zill: heat-stress station with ML forecasting

<img src="dashboard/zill_logo.png" width="96" alt="Zill logo: the Arabic word for shade">

*Zill (ظل) means "shade" in Arabic.*

**Live dashboard:** https://zill-heat.streamlit.app/

<img src="hardware/photos/zill-station-dashboard.jpg" width="600" alt="Zill station on a breadboard with its green LED lit, in front of the live dashboard">

*The station and its live dashboard. Green means the forecast for the next hour is safe.*

Zill measures temperature and humidity, estimates **WBGT** (wet-bulb globe temperature, the standard heat-stress index), and shows the risk level on a traffic light. It also uses machine learning to **forecast WBGT ahead**. The models are trained on a laptop and run on the **Arduino UNO Q** itself.

![Zill replaying a hot day, with the LED going from red to yellow to green](hardware/photos/zill-demo.gif)

*The UNO Q replaying the weather of 15 July 2025 through its three models. The LED goes from red (heat alert) to yellow (caution) to green (OK). Playback speed is edited.*

## What it does
- **Runs on the edge.** Every hour the Arduino UNO Q fetches the weather, runs three machine learning models with numpy, and lights a green, yellow or red LED for the heat risk one hour ahead. The models run on the board, not in the cloud.
- **Estimates WBGT.** A small neural net reproduces the Liljegren outdoor WBGT from raw weather (MAE 0.17 °C).
- **Forecasts WBGT.** A linear regression model predicts it 1 hour ahead (MAE 0.51 °C, 31% better than a no-change baseline).
- **Warns about heat.** A logistic regression model gives the chance that WBGT reaches 32 °C in the next 3 hours (recall 0.87, precision 0.90).
- **Shows it live.** A public dashboard has the current WBGT, the forecast, the on-site sensor, the board's own results and a 3D WBGT map of Dubai and Sharjah.

## Hardware
| Part | Connection |
|---|---|
| Arduino UNO Q | — |
| DHT11 temperature/humidity module | S → D2, + → 3V3, − → GND |
| Green / yellow / red LEDs + 220 Ω resistors | D9 / D10 / D11 → GND rail |

<img src="hardware/photos/zill-hardware.jpg" width="500" alt="Arduino UNO Q wired to a DHT11 sensor and green, yellow and red LEDs">

[![Rotating 3D model of the Zill wiring](hardware/wiring-3d/zill-wiring.gif)](https://3hsann.github.io/zill/hardware/wiring-3d/)

**[Open the interactive 3D wiring model](https://3hsann.github.io/zill/hardware/wiring-3d/)** to turn it around and pick a circuit to see its path. Wires are drawn shorter and tidier than on the real board.

The sketch is in `hardware/uno_q/sketch/` and the board's Python app is in `hardware/uno_q/python/`. The sketch uses the [DHTesp](https://github.com/beegee-tokyo/DHTesp) library by beegee_tokyo (GPL-3.0). Its files are in `hardware/` because App Lab doesn't list it for the UNO Q. Adafruit's DHT library didn't produce readings on the UNO Q.

## Project structure
```
data/                  weather data (Open-Meteo) and calculated WBGT
notebooks/             exploration and model experiments (01 to 05)
src/                   data download, WBGT functions, exported models (JSON)
dashboard/             Streamlit app (app.py, zill_core.py), requirements, result plots
hardware/              DHTesp library and its license
hardware/uno_q/sketch/ UNO Q sketch (microcontroller side)
hardware/uno_q/python/ UNO Q app (main.py) and the three models (JSON)
.streamlit/            dashboard theme
```

## Setup
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Model 1 results: predicting WBGT 1 hour ahead

**Data:** hourly Sharjah weather from Open-Meteo, May to Sep 2025. WBGT is calculated with `wbgt_simple` (temperature and humidity only).
**Split:** by date. The first 80% (May to Aug) is used for training and the last 20% (about September) for testing. The split is not random, so the model is always tested on a future it hasn't seen.
**Metric:** mean absolute error (MAE) in °C on the test set. Lower is better.

| Model | Features | Test MAE (°C) | vs baseline |
|---|---|---|---|
| Baseline | "next hour = this hour" | 0.490 | — |
| Linear, 1 feature | WBGT now | 0.485 | 1% better |
| **Linear, multi-feature (v2)** | WBGT now, 1 h ago, 2 h ago, hour of day (sin/cos) | **0.415** | **15% better** |
| Linear, + weather | v2 + temperature, humidity, wind, solar radiation | 0.417 | 15% better (no gain over v2) |


![1-feature model](dashboard/model_v1.png)
![Multi-feature model](dashboard/model_v2.png)
![Multi-feature + weather model](dashboard/model_v3.png)

### Findings
- **One feature isn't enough.** With only "WBGT now", the model learns w ≈ 0.96 and b ≈ 1.32, which is almost a copy of the current value. Its predictions run about one hour behind reality, especially at sunrise and sunset.
- **Trend and time of day fix most of the lag.** The learned weights (+1.23 on now, −0.37 on 1 h ago) mean the model projects the recent trend forward: if WBGT rose last hour, it expects it to keep rising. This cut the error by 15% against the baseline.
- **Remaining errors** are overshoots at daily peaks (the trend continues past the turning point) and late reactions to sudden drops (sunset, sea breeze).
- **Weather features added nothing (0.417 vs 0.415).** `wbgt_simple` is calculated only from temperature and humidity, so they're already inside WBGT. Wind and solar radiation don't appear in the formula, so they can't affect the target. v2 is kept as the simpler model with equal accuracy.

### Limitations and next steps
- **`wbgt_simple` ignores sun and wind**, which drive real outdoor WBGT. It also produces values up to 39 °C, which is higher than realistic outdoor WBGT in the UAE. The next step is an outdoor WBGT estimate that includes solar radiation and wind, after which the weather features should start to matter.
(addressed in Model 2)
- **The test set is mostly September,** which is slightly cooler than peak summer.
(addressed in Model 2)
- **Only one summer of data so far.** More years would make the evaluation more reliable.
(addressed in Model 2)


## Model 2 results: predicting WBGT 1 hour ahead + next 1 hour ahead solar radiation

**Data:** hourly Sharjah weather from Open-Meteo, increased dataset size from 1 summer to 3 summers from May 2023 - Sep 2025.  WBGT is calculated with `pywbgt.liljegrenWBGT` (time (UTC), latitude, longitude, solar radiation (W/m²), air pressure (hPa), air temperature (°C), dew point (°C), wind speed at 10 m (m/s), urban=1).
**Split:** by date. The first about 83% (May 2023 - April 2025) is used for training and the last 17% (May to September 2025) for testing.
**Metric:** mean absolute error (MAE) in °C on the test set. Lower is better.

### Results with Liljegren WBGT (3 summers, tested on summer 2025)

| Model | Features | Test MAE (°C) | vs baseline |
|---|---|---|---|
| Baseline | "next hour = this hour" | 0.735 | — |
| Linear, 1 feature | WBGT now | 0.722 | 2% better |
| Linear, multi-feature | WBGT now, 1 h ago, 2 h ago, hour of day (sin/cos) | 0.591 | 20% better |
| Linear, + weather | multi-feature + temperature, humidity, wind, solar radiation | 0.545 | 26% better |
| **Linear, + next-hour solar (v3)** | **+ weather + solar radiation forecast for the next hour** | **0.508** | **31% better** |

![1-feature model](dashboard/lil_1feature.png)
![Multi-feature model](dashboard/lil_multi.png)
![Multi-feature + weather model](dashboard/lil_weather.png)
![Final model (v3)](dashboard/lil_v3.png)
![Simple formula vs Liljegren WBGT](dashboard/wbgt_compare.png)
![Learning curve](dashboard/learning_curve.png)


### Findings

**1. Switching to the Liljegren method gives realistic WBGT.**
Liljegren models the physics of a black globe and a wet wick using sun angle, solar radiation, wind, humidity and pressure. Nights now fall to ~27 °C, midday peaks reach 34–37 °C, and 13% of hours are at or above 32 °C. The hottest hours are all at 11:00–12:00 between July and September. Humid heat scores higher than hotter dry heat (42 °C humid > 44 °C dry), because sweat can't evaporate in humid air.

**2. With a realistic target, weather features help.**
Temperature, humidity, wind and solar radiation improved the model to 26% better than the baseline. Adding the next hour's solar radiation, which tells the model the sun is about to rise or set, brought it to **31% better (0.508 °C MAE)**. Raw errors are larger than with the old formula because Liljegren WBGT changes faster with the sun, so models are compared by improvement over the baseline.

**3. More data won't improve this model.**
The learning curve plateaus at ~6,000 hours of training data, once a full summer is included. The big drop comes from adding summer (variety), not from volume. The linear model is now limited by its features, not by the amount of data.

**4. The model runs with numpy alone.**
The final model is exported to `src/model.json` as feature names, weights and a bias. A 4-line numpy function reproduces scikit-learn's predictions exactly, so the Arduino UNO Q needs only numpy and the JSON file to forecast WBGT.


## Heat-alert classifier: "will WBGT reach 32 °C in the next 3 hours?"

**Label:** 1 if the highest WBGT in the next 3 hours is ≥ 32 °C (close to the 32.2 °C "black flag" level used to stop strenuous outdoor activity), otherwise 0.
**Features:** the same 10 inputs as the forecast model (WBGT now, 1 h and 2 h ago, hour of day, temperature, humidity, wind, solar radiation, next-hour solar radiation), scaled with z-scores.
**Split:** train before May 2024, validation May 2024 to April 2025 (used to choose the threshold and compare models), test on the unseen summer of 2025.
**Model:** logistic regression. The alert fires when the predicted probability is ≥ 0.4, chosen on validation to catch at least 90% of dangerous periods.

### Results on summer 2025 (test)

| Method | Recall | Precision |
|---|---|---|
| Simple rule: "alert if WBGT is already ≥ 31 °C" | 0.75 | 0.74 |
| **Logistic regression (threshold 0.4)** | **0.87** | **0.90** |

- **Recall:** of all the periods that really became dangerous, the share that got a warning.
- **Precision:** of all the warnings raised, the share that were real.

The classifier beats the simple rule on both: it catches more of the danger **and** raises fewer false alarms, because it also sees the trend, the sun and the time of day. The threshold was chosen on summer 2024 for 0.90 recall; on the unseen summer of 2025, recall was 0.87 with 0.90 precision.

| | Predicted: no alert | Predicted: alert |
|---|---|---|
| **Actually safe** | 2,283 | 116 (false alarms) |
| **Actually dangerous** | 167 (missed) | 1,103 (caught) |

### Comparing classifiers (validation, summer 2024)

| Model | PR-AUC | Precision at 90% recall |
|---|---|---|
| Random forest | 0.947 | 0.84 |
| Gradient boosting | 0.940 | 0.82 |
| **Logistic regression** | 0.932 | 0.82 |
| kNN (k = 15) | 0.917 | 0.80 |
| Decision tree | 0.898 | 0.81 |

All five models perform within a few points of each other, which suggests the problem is close to linear with these features. Random forest scored slightly higher (+2 points of precision at 90% recall), but logistic regression was kept: it's 10 weights and a bias instead of 200 trees, easy to explain, and runs on the UNO Q with numpy alone. It's exported to `src/alert_model.json` (weights, bias, scaler mean/std, threshold).

### WBGT surrogate: a small neural net on the board

The forecast and alert models need the current outdoor WBGT as an input. On the laptop it comes from the Liljegren method via `pywbgt`, but that package can't be installed on the UNO Q: the App Lab container runs Python 3.13, `pywbgt` only ships ARM wheels for 3.10–3.12, and there's no compiler to build it from source.


So I trained a **surrogate model** that learns to reproduce Liljegren WBGT from raw weather:

- **Inputs (9):** temperature, dew point, wind speed, solar radiation, surface pressure, and hour/day-of-year as sin/cos pairs
- **Target:** Liljegren outdoor WBGT (pywbgt), Sharjah hourly data
- **Split:** train before May 2025, test May–Sep 2025 (same as the forecast model)

| Model | Test MAE |
|---|---|
| Linear regression | 0.49 °C |
| **MLP, 1 hidden layer of 16 ReLU units** | **0.17 °C** |

**Why a neural net here?** WBGT isn't linear in the weather: the wet-bulb part depends on evaporation, which changes non-linearly with temperature and humidity, and the globe part depends on sunshine *and* wind together. A linear model can't bend to fit that; one small hidden layer can, and cut the error by about two thirds.

**Running it on the board.** The net is tiny (9 → 16 → 1, 177 parameters), so it's exported to `wbgt_surrogate.json` (scaler mean/std, weights, biases) and the forward pass is a few lines of numpy:

```python
z = (x - mean) / std                       # same scaling as training
hidden = np.maximum(0, z @ W1 + b1)         # 16 ReLU units
wbgt = hidden @ W2 + b2                     # one output
```

The board's output matches the laptop to two decimals (29.59 °C on the same input), so the UNO Q computes WBGT from live weather with no extra packages beyond numpy.


## Live system

<img src="dashboard/dashboard.png" width="800" alt="Zill dashboard with WBGT now, the forecast, the on-site sensor and a 3D map">

```mermaid
flowchart LR
    OM[Open-Meteo weather] --> S
    subgraph UNO Q
        S[WBGT surrogate<br/>neural net] --> F[Forecast +1 h<br/>linear regression]
        S --> A[Alert, next 3 h<br/>logistic regression]
        F --> L[Green / yellow / red LED]
        A --> L
        F --> DB[(SQLite log)]
        A --> DB
        D[DHT11 sensor] --> DB
    end
    D --> TS[ThingSpeak]
    F --> TS
    TS --> W[Streamlit dashboard]
    OM --> W
```

**On the board, every hour:**
1. Fetch the last hours of Sharjah weather and the next hour's forecast from Open-Meteo.
2. Turn the weather into WBGT for now, 1 h ago and 2 h ago with the surrogate.
3. Run the forecast and alert models.
4. Set the LED: **red** if the alert chance is at least 40% or the forecast is at least 32 °C, **yellow** if the forecast is at least 29 °C, otherwise **green**.
5. Save the result to SQLite, one row per hour.

The microcontroller side reads the DHT11 and drives the LEDs. The Linux side runs the models. The two talk over the Arduino Bridge. Every 5 minutes the board also sends the DHT11 reading and its latest WBGT, forecast and LED colour to ThingSpeak, because the dashboard can't reach a board on a home network.

**The dashboard** runs a second copy of the same three JSON models on the same weather source. It shows live values, the results the board computed itself, a 24-hour replay of forecast against actual, and a map made by running the surrogate on 63 weather points and interpolating between them.

To run it locally:
```
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

### Limitations
- **Weather comes from a weather service, not from the station.** The DHT11 is indoors and has no sun or wind measurement, so it's shown on the dashboard but not used by the models.
- **"Actual" WBGT in the live chart is the surrogate's estimate,** not a measurement from a WBGT meter.
- **The forecast is slowest to react at sunrise and sunset,** when WBGT changes fastest. On 23 December the replay was off by about 1.4 °C at both times, against an average of 0.4 °C.
- **The alert hasn't fired in real use yet.** The live system started in December, when WBGT is far below 32 °C. Its scores come from the summer 2025 test set.
- **The map is regional, not street level,** and the surrogate was trained on Sharjah weather only.

### Future work
- Train on several UAE cities, then extend the map to the whole country.
- Compare the board's own logged forecasts with what happened over a full summer.
- Add an outdoor sensor with sun protection and a black globe to check the WBGT estimate.


## Progress log
- **Dec 8:** repo and Python set up; station working on the UNO Q (DHT11 + LEDs), tested with a hair dryer.
- **Dec 14:** downloaded Sharjah hourly weather (May to Sep 2025) and wrote the WBGT function.
- **Dec 15:** baseline, 1-feature and multi-feature forecast models; multi-feature model 15% better than baseline.
- **Dec 16:** completed the Supervised ML course; wrote gradient descent in numpy.
- **Dec 19:** switched to Liljegren outdoor WBGT with 3 summers of data; final model 31% better than baseline; learning curve; exported `model.json`. Trained the heat-alert classifier (recall 0.87, precision 0.90 vs 0.75 / 0.74 for a simple rule) and exported `alert_model.json`.
- **Dec 19 (evening):** both models running on the UNO Q with numpy only; DHT11 readings bridged from the sketch to Python. `pywbgt` can't install on the board, so I trained a WBGT surrogate neural net (MAE 0.17 °C vs 0.49 for linear) that matches the laptop on-board. Added permutation feature importance.
- **Dec 20:** README sections for the surrogate and feature importance; dashboard design mockups (live readings, Three.js urban heat map, model monitor).
- **Dec 22:** live weather, hourly predictions, LEDs driven by the models, SQLite logging.
- **Dec 23:** public Streamlit dashboard with on-site sensor, 24-hour replay and 3D map.

## Learning
The models were built alongside Andrew Ng's *Supervised Machine Learning: Regression and Classification* (DeepLearning.AI / Stanford, Coursera).
Course certificate completed December 2026: [verify on Coursera](https://www.coursera.org/verify/ZA1WICBXR54F)


## License
The hardware sketch uses DHTesp by beegee_tokyo, licensed under GPL-3.0 (see `hardware/LICENSE`).
