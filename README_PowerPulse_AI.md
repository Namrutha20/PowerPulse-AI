# ⚡ PowerPulse AI — Electricity Demand Forecasting & Anomaly Detection

PowerPulse AI is a Flask-based web application that analyzes historical electricity consumption data, forecasts the next month's demand, explores user-defined demand scenarios, and highlights unusually high consumption.

The application combines machine-learning regression models with statistical time-series models and presents results through a web dashboard.

## Features

- **User registration and login** with SQLite-backed user records.
- **Electricity demand forecasting** for the next month using a weighted ensemble of forecasting models.
- **Scenario forecasting** using changes in temperature, weekend days, and holiday days.
- **Anomaly detection** to flag months with electricity demand above the historical average for the same calendar month.
- **Demand analysis dashboard** with monthly trends, seasonal averages, yearly comparisons, and temperature-versus-demand visualizations.
- **KPI summary** including latest demand, average demand, peak month, growth rate, and recent alert count.

## Models and approach

The forecasting pipeline in `forecast_engine.py`:

1. Loads the historical data from `electricity_data.csv`.
2. Parses timestamps, removes invalid dates, filters non-positive demand and temperatures outside the configured range.
3. Aggregates daily/record-level observations into monthly demand and temperature statistics.
4. Creates calendar, seasonal, lag, and rolling-window features.
5. Splits the monthly series chronologically into training and test portions.
6. Trains and evaluates baseline, statistical, and machine-learning models.
7. Selects the five models with the lowest validation RMSE and combines their predictions using normalized inverse-RMSE weights.

Models currently implemented:

| Model | Type |
|---|---|
| Naive | Baseline |
| Seasonal Naive | Baseline |
| SARIMA | Statistical time-series |
| Holt-Winters | Statistical time-series |
| Linear Regression | Machine learning |
| Ridge Regression | Machine learning |
| Lasso Regression | Machine learning |
| Random Forest Regressor | Machine learning |
| LightGBM Regressor | Machine learning |

The anomaly detector compares each month's demand with the average demand for the same calendar month across the available dataset and flags higher-than-baseline values using the threshold implemented in the source code.

## Technology stack

- **Language:** Python
- **Web framework:** Flask
- **Data processing:** pandas, NumPy
- **Machine learning:** scikit-learn, LightGBM
- **Time-series modelling:** statsmodels (SARIMAX and Exponential Smoothing)
- **Visualizations:** Plotly
- **Database:** SQLite
- **Frontend:** HTML, CSS, JavaScript

## Project structure

The application source is in the `Code/` directory:

```text
Code/
├── app.py
├── forecast_engine.py
├── model_accuracy.py
├── electricity_data.csv
├── electricity_data_first_used.csv
├── users.db
├── static/
│   ├── style.css
│   └── spark.js
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── forecast.html
│   ├── scenario.html
│   ├── anomalies.html
│   └── analysis.html
├── test_flask.py
├── test_metrics.py
└── test_system.py
```

There are also duplicate/nested development files in the supplied archive. The structure above describes the main `Code/` application files; confirm the intended project root before pushing the repository.

## Getting started

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repository>.git
cd <your-repository>/Code
```

If you move the contents of `Code/` to the repository root, run the commands from that root instead.

### 2. Create and activate a virtual environment

**Windows**

```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

The supplied project archive does not include a `requirements.txt`. Install the libraries used by the application:

```bash
pip install Flask Flask-Mail pandas numpy scikit-learn statsmodels lightgbm plotly
```

For running the tests, also install:

```bash
pip install pytest
```

### 4. Check the dataset location

Make sure `electricity_data.csv` is in the same working directory from which you run `app.py`, because the forecasting engine loads it using a relative file path.

The dataset is expected to contain these columns:

- `timestamp`
- `electricity_demand`
- `temperature`
- `is_weekend`

### 5. Run the application

```bash
python app.py
```

Open `http://127.0.0.1:5000/` in your browser.

The application trains the forecasting models when the Flask application starts. Model training may take some time depending on the dataset and machine.

## Running tests

From the application directory:

```bash
pytest -q
```

The repository includes Flask route tests and scripts for model-metric and end-to-end forecasting checks. The scripts `test_metrics.py` and `test_system.py` can also be run directly:

```bash
python test_metrics.py
python test_system.py
```

## Main application routes

| Route | Purpose |
|---|---|
| `/` | Login |
| `/register` | Registration and OTP workflow |
| `/dashboard` | Main dashboard |
| `/forecast` | Next-month demand forecast |
| `/scenario` | Scenario-based forecast |
| `/anomalies` | High-consumption anomaly results |
| `/analysis` | Demand analysis and KPIs |
| `/logout` | End the current session |

## Important security and deployment notes

Before publishing or deploying this project:

- **Remove all credentials and secrets from source code and Git history.** The supplied `app.py` contains mail credentials and a Flask secret key in code. Revoke/rotate the exposed mail app password immediately and load secrets from environment variables instead.
- Do not commit `users.db` if it contains real user information.
- The current user table stores passwords directly. Replace this with password hashing (for example, Werkzeug's password-hashing utilities) before using real accounts.
- Configure a strong, environment-provided Flask secret key.
- Turn off Flask debug mode in production.
- Keep private datasets and personal information out of the public repository unless you have permission to share them.

## Current scope and limitations

- The application forecasts the next monthly period; it is not currently a live smart-meter streaming system.
- Scenario inputs are model inputs, not causal estimates of how temperature, weekends, or holidays will affect real-world demand.
- The anomaly logic is a historical threshold heuristic, not a separately trained anomaly-classification model.
- The archive does not include a dependency lockfile or `requirements.txt`; create and verify one in your development environment before sharing the project.

## Future improvements

- Add a reproducible `requirements.txt` and sample environment configuration.
- Store trained models and preprocessing artifacts for faster application startup.
- Add model-comparison charts and clearly reported evaluation results.
- Improve anomaly detection with methods such as Isolation Forest, after validating them against labelled or reviewed events.
- Add input validation, password hashing, and secure OTP configuration.
- Add deployment configuration and a documented production setup.

---

**Project:** PowerPulse AI — Electricity Demand Forecasting & Anomaly Detection  
**Domain:** Machine Learning · Time-Series Forecasting · Flask Web Development  
**Year:** 2026
