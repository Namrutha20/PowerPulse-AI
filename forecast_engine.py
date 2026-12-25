import pandas as pd
import numpy as np

monthly = None
X_cols = None

# trained models
lr = None
ridge = None
lasso = None
rf = None
lgbm = None
sarima = None
hw = None
top5_df = None


# ================= MODEL TRAINING =================

def train_models():

    global monthly, X_cols, lr, ridge, lasso, rf, lgbm, sarima, hw, top5_df

    from sklearn.linear_model import LinearRegression, Ridge, Lasso
    from sklearn.ensemble import RandomForestRegressor
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    from lightgbm import LGBMRegressor
    from sklearn.metrics import mean_squared_error

    def rmse(y_true, y_pred):
        return np.sqrt(mean_squared_error(y_true, y_pred))

    print("🔵 Training models...")

    # ---------- Load Data ----------
    df = pd.read_csv("electricity_data.csv")

    # ⭐⭐⭐ CRITICAL FIX (DATE PARSING) ⭐⭐⭐
    # your dataset is DD/MM/YYYY
    df["timestamp"] = pd.to_datetime(df["timestamp"], dayfirst=True, errors="coerce")

    df = df.dropna(subset=["timestamp"])

    # DEBUG (you can keep for viva)
    print("Last timestamp in raw dataset:", df["timestamp"].max())

    df = df.sort_values("timestamp")
    df.set_index("timestamp", inplace=True)

    df = df[df["electricity_demand"] > 0]
    df = df[df["temperature"].between(-10, 55)]

    # ---------- Monthly Aggregation ----------
    monthly = df.resample("ME").agg({
        "electricity_demand": "sum",
        "temperature": ["mean", "max", "min"],
        "is_weekend": "mean"
    })

    monthly.columns = [
        "monthly_demand",
        "avg_temp",
        "max_temp",
        "min_temp",
        "weekend_ratio"
    ]

    print("Last month after resampling:", monthly.index.max())

    # 🔥 Holiday effect
    monthly["holiday_effect"] = (monthly["weekend_ratio"] > 0.30).astype(int)

    # ---------- Time Features ----------
    monthly["year"] = monthly.index.year
    monthly["month"] = monthly.index.month
    monthly["trend"] = np.arange(len(monthly))

    monthly["season"] = monthly["month"].map({
        12: "Winter", 1: "Winter", 2: "Winter",
        3: "Summer", 4: "Summer", 5: "Summer",
        6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon",
        10: "PostMonsoon", 11: "PostMonsoon"
    })

    monthly = pd.get_dummies(monthly, columns=["season"], drop_first=True)

    # ---------- Outlier Handling ----------
    Q1 = monthly["monthly_demand"].quantile(0.25)
    Q3 = monthly["monthly_demand"].quantile(0.75)
    IQR = Q3 - Q1
    monthly["monthly_demand"] = monthly["monthly_demand"].clip(Q1 - 1.5*IQR, Q3 + 1.5*IQR)

    # ---------- Lag Features ----------
    for lag in [1,3,6,12]:
        monthly[f"lag_{lag}"] = monthly["monthly_demand"].shift(lag)

    # ---------- Rolling Stats ----------
    for win in [3,6,12]:
        monthly[f"roll_mean_{win}"] = monthly["monthly_demand"].rolling(win).mean()
        monthly[f"roll_std_{win}"] = monthly["monthly_demand"].rolling(win).std()

    monthly = monthly.dropna()

    # ---------- Train/Test Split ----------
    train_size = int(len(monthly)*0.85)
    train = monthly.iloc[:train_size]
    test  = monthly.iloc[train_size:]

    X_cols = [c for c in monthly.columns if c!="monthly_demand"]

    X_train = train[X_cols]
    y_train = train["monthly_demand"]
    X_test  = test[X_cols]
    y_test  = test["monthly_demand"]

    model_preds = {}

    # Baselines
    model_preds["Naive"] = test["lag_1"].values
    model_preds["Seasonal_Naive"] = test["lag_12"].values

    # SARIMA
    sarima = SARIMAX(train["monthly_demand"],order=(1,1,1),seasonal_order=(1,1,1,12)).fit(disp=False)
    model_preds["SARIMA"] = sarima.forecast(len(test)).values

    # Holt Winters
    hw = ExponentialSmoothing(train["monthly_demand"],trend="add",seasonal="add",seasonal_periods=12).fit()
    model_preds["HoltWinters"] = hw.forecast(len(test)).values

    # ML Models
    lr = LinearRegression().fit(X_train,y_train)
    model_preds["Linear"] = lr.predict(X_test)

    ridge = Ridge(alpha=1.0).fit(X_train,y_train)
    model_preds["Ridge"] = ridge.predict(X_test)

    lasso = Lasso(alpha=0.001).fit(X_train,y_train)
    model_preds["Lasso"] = lasso.predict(X_test)

    rf = RandomForestRegressor(n_estimators=400,random_state=42,n_jobs=1).fit(X_train,y_train)
    model_preds["RandomForest"] = rf.predict(X_test)

    lgbm = LGBMRegressor(n_estimators=600,learning_rate=0.05,max_depth=6,random_state=42,n_jobs=1).fit(X_train,y_train)
    model_preds["LightGBM"] = lgbm.predict(X_test)

    # ---------- Ensemble Selection ----------
    model_scores={}
    for name,pred in model_preds.items():
        model_scores[name]=rmse(y_test,pred)

    results_df=pd.DataFrame(model_scores.items(),columns=["Model","RMSE"]).sort_values("RMSE")
    top5_df=results_df.head(5).copy()

    top5_df["weight"]=1/top5_df["RMSE"]
    top5_df["weight"]=top5_df["weight"]/top5_df["weight"].sum()

    print("✅ Training completed and models stored in memory")


# ================= NORMAL FORECAST =================
def run_forecast():

    import pandas as pd
    global monthly, X_cols, lr, ridge, lasso, rf, lgbm, sarima, hw, top5_df

    # safer next month calculation
    last_month = monthly.index.max()
    next_month_index = last_month + pd.offsets.MonthEnd(1)

    last_row = monthly.loc[last_month].copy()

    last_row["trend"] += 1
    last_row["month"] = (last_row["month"]%12)+1

    next_df=pd.DataFrame([last_row])
    next_df.index=[next_month_index]

    preds={}
    preds["Linear"]=lr.predict(next_df[X_cols])[0]
    preds["Ridge"]=ridge.predict(next_df[X_cols])[0]
    preds["Lasso"]=lasso.predict(next_df[X_cols])[0]
    preds["RandomForest"]=rf.predict(next_df[X_cols])[0]
    preds["LightGBM"]=lgbm.predict(next_df[X_cols])[0]
    preds["SARIMA"]=sarima.forecast(1).values[0]
    preds["HoltWinters"]=hw.forecast(1).values[0]
    preds["Naive"]=next_df["lag_1"].values[0]
    preds["Seasonal_Naive"]=next_df["lag_12"].values[0]

    final=0
    for _,row in top5_df.iterrows():
        final+=row["weight"]*preds[row["Model"]]

    return round(final,2), next_month_index.strftime("%B %Y")
# ================= SCENARIO FORECAST =================
def run_scenario(temp_change, weekend, holiday):

    import pandas as pd
    global monthly, X_cols, lr, ridge, lasso, rf, lgbm, sarima, hw, top5_df

    if monthly is None:
        raise Exception("Model not trained. Restart server.")

    # take last month
    last_month = monthly.index.max()
    last_row = monthly.loc[last_month].copy()

    # apply temperature change
    last_row["avg_temp"] += temp_change
    last_row["max_temp"] += temp_change
    last_row["min_temp"] += temp_change

    # weekend effect (0 or 1)
    last_row["weekend_ratio"] = 1 if weekend == 1 else 0

    # holiday effect (0 or 1)
    last_row["holiday_effect"] = 1 if holiday == 1 else 0

    # move to next month
    next_month_index = last_month + pd.offsets.MonthEnd(1)

    last_row["trend"] += 1
    last_row["month"] = (last_row["month"] % 12) + 1

    next_df = pd.DataFrame([last_row])
    next_df.index = [next_month_index]

    # predictions
    preds = {}
    preds["Linear"] = lr.predict(next_df[X_cols])[0]
    preds["Ridge"] = ridge.predict(next_df[X_cols])[0]
    preds["Lasso"] = lasso.predict(next_df[X_cols])[0]
    preds["RandomForest"] = rf.predict(next_df[X_cols])[0]
    preds["LightGBM"] = lgbm.predict(next_df[X_cols])[0]
    preds["SARIMA"] = sarima.forecast(1).values[0]
    preds["HoltWinters"] = hw.forecast(1).values[0]
    preds["Naive"] = next_df["lag_1"].values[0]
    preds["Seasonal_Naive"] = next_df["lag_12"].values[0]

    final = 0
    for _, row in top5_df.iterrows():
        final += row["weight"] * preds[row["Model"]]

    return round(final, 2)

# ================= ANOMALY DETECTION =================
def detect_anomalies():

    global monthly

    if monthly is None:
        return []

    data = monthly.copy()

    anomalies = []

    for i in range(len(data)):

        row = data.iloc[i]
        index = data.index[i]

        month_num = index.month

        # use previous data only (historical baseline)
        history = data.iloc[:i]

        history = history[history.index.month == month_num]

        if len(history) < 3:
            continue

        expected_avg = history["monthly_demand"].mean()

        lower_range = expected_avg * 0.93
        upper_range = expected_avg * 1.07

        actual_usage = row["monthly_demand"]

        if actual_usage > upper_range:

            extra_usage = actual_usage - upper_range

            anomalies.append({
                "date": index,
                "month": index.strftime("%B %Y"),
                "range_low": round(lower_range,0),
                "range_high": round(upper_range,0),
                "actual": round(actual_usage,0),
                "extra": round(extra_usage,0)
            })

    anomalies = sorted(anomalies, key=lambda x: x["date"], reverse=True)

    return anomalies



from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

def evaluate_model():

    global monthly, X_cols, lr

    if monthly is None or len(monthly) == 0:
        return {}

    # split data
    split = int(len(monthly) * 0.8)
    train = monthly.iloc[:split]
    test = monthly.iloc[split:]

    X_train = train[X_cols]
    y_train = train["monthly_demand"]

    X_test = test[X_cols]
    y_test = test["monthly_demand"]

    # train model
    lr.fit(X_train, y_train)

    preds = lr.predict(X_test)

    # metrics
    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    mape = np.mean(np.abs((y_test - preds) / y_test)) * 100
    r2 = r2_score(y_test, preds)

    return {
        "MAE": float(round(mae, 2)),
        "RMSE": float(round(rmse, 2)),
        "MAPE": float(round(mape, 2)),
        "R2": float(round(r2, 3))
    }