from flask import Flask, render_template, request, session, redirect, url_for
import sqlite3
import random
from flask_mail import Mail, Message
import forecast_engine

app = Flask(__name__)
app.secret_key = "electric_secret"

# ================= MODEL LOADING =================
MODEL_READY = True
MODEL_ERROR = ""
try:
    forecast_engine.train_models()
except Exception as e:
    MODEL_READY = False
    MODEL_ERROR = str(e)

# ================= ADMIN EMAIL =================
ADMIN_EMAILS = [
    "roshankumar020205@gmail.com",
    "prakashalistor@gmail.com",
    "anamruthasrinidhi@gmail.com"
]

# ================= MAIL CONFIG =================
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = "roshgtm007@gmail.com"
app.config["MAIL_PASSWORD"] = "iljs sxqw hmdr ydis"

mail = Mail(app)

# ================= DATABASE =================
def get_db():
    return sqlite3.connect("users.db")

def init_db():
    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            phone TEXT UNIQUE
        )
    """)
    db.commit()
    db.close()

init_db()

# ================= SEND OTP =================
def send_otp_to_admin_email(otp):
    msg = Message(
        subject="Admin Approval OTP",
        sender=app.config["MAIL_USERNAME"],
        recipients=ADMIN_EMAILS
    )
    msg.body = f"""
ADMIN APPROVAL REQUIRED

OTP: {otp}

Please share this OTP only if the user is verified.
"""
    mail.send(msg)

# ================= REGISTER =================
@app.route("/register", methods=["GET", "POST"])
def register():

    message = ""
    username_value = session.get("username", "")
    phone_value = session.get("phone", "")

    if request.method == "POST":
        action = request.form.get("action")

        if action == "send_otp":
            username = request.form.get("username").strip()
            password = request.form.get("password").strip()
            phone = request.form.get("phone").strip()

            db = get_db()
            cursor = db.cursor()

            cursor.execute(
                "SELECT * FROM users WHERE username=? OR phone=?",
                (username, phone)
            )
            existing = cursor.fetchone()
            db.close()

            if existing:
                message = "Username or Mobile number already exists"
                username_value = username
                phone_value = phone
            else:
                session["username"] = username
                session["password"] = password
                session["phone"] = phone

                otp = str(random.randint(100000, 999999))
                session["otp"] = otp

                send_otp_to_admin_email(otp)
                message = "OTP sent to Admin Email"

                username_value = username
                phone_value = phone

        elif action == "verify_otp":

            required_keys = ("username", "password", "phone", "otp")

            if not all(key in session for key in required_keys):
                message = "Session expired. Please request OTP again."

            elif request.form.get("otp") == session.get("otp"):

                db = get_db()
                cursor = db.cursor()

                cursor.execute(
                    "SELECT * FROM users WHERE username=? OR phone=?",
                    (session["username"], session["phone"])
                )
                existing = cursor.fetchone()

                if existing:
                    message = "Username or Mobile number already exists"
                else:
                    cursor.execute(
                        "INSERT INTO users (username, password, phone) VALUES (?, ?, ?)",
                        (session["username"], session["password"], session["phone"])
                    )
                    db.commit()
                    message = "Registration Successful! Please login"

                db.close()
                session.clear()

            else:
                message = "Invalid OTP"

    return render_template(
        "register.html",
        message=message,
        username_value=username_value,
        phone_value=phone_value
    )

# ================= LOGIN =================
@app.route("/", methods=["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        cursor = db.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )
        user = cursor.fetchone()
        db.close()

        if user:
            session["user"] = username
            return redirect(url_for("dashboard"))
        else:
            message = "Invalid Username or Password"

    return render_template("login.html", message=message)

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html", username=session["user"])

# ================= FORECAST =================
@app.route("/forecast")
def forecast():
    if "user" not in session:
        return redirect(url_for("login"))

    if not MODEL_READY:
        return render_template("forecast.html",
                               prediction=None,
                               month=None,
                               error=f"Forecast model not ready: {MODEL_ERROR}")

    prediction, month = forecast_engine.run_forecast()
    print("DEBUG →", prediction, month)
    return render_template("forecast.html", prediction=prediction, month=month)

# ================= SCENARIO FORECAST =================
@app.route("/scenario", methods=["GET", "POST"])
def scenario():
    if "user" not in session:
        return redirect(url_for("login"))

    prediction = None
    base_prediction = None
    change_percent = None
    change_label = ""
    message = ""

    temp_value = ""
    weekend_value = ""
    holiday_value = ""

    if request.method == "POST":

        temp_raw = request.form.get("temp_change", "").strip()
        weekend_raw = request.form.get("weekend_days", "").strip()
        holiday_raw = request.form.get("holiday_days", "").strip()

        temp_value = temp_raw
        weekend_value = weekend_raw
        holiday_value = holiday_raw

        try:
            # temperature
            temp_change = float(temp_raw) if temp_raw else 0.0

            # weekend days
            weekend_days = int(weekend_raw) if weekend_raw else 8
            if weekend_days < 0 or weekend_days > 31:
                message = "Weekend days must be between 0 and 31"
                return render_template("scenario.html",
                                       prediction=None,
                                       message=message,
                                       temp_value=temp_value,
                                       weekend_value=weekend_value,
                                       holiday_value=holiday_value)

            # holiday days
            holiday_days = int(holiday_raw) if holiday_raw else 0
            if holiday_days < 0 or holiday_days > 31:
                message = "Holiday days must be between 0 and 31"
                return render_template("scenario.html",
                                       prediction=None,
                                       message=message,
                                       temp_value=temp_value,
                                       weekend_value=weekend_value,
                                       holiday_value=holiday_value)

            days_in_month = 30

            weekend_ratio = weekend_days / days_in_month
            holiday_ratio = holiday_days / days_in_month

            # ✅ BASE (EXPECTED) DEMAND
            base_prediction, _ = forecast_engine.run_forecast()

            # ✅ SCENARIO DEMAND
            prediction = forecast_engine.run_scenario(
                temp_change,
                weekend_ratio,
                holiday_ratio
            )

            # ✅ CHANGE %
            if base_prediction and base_prediction != 0:
                change_percent = ((prediction - base_prediction) / base_prediction) * 100

                if change_percent > 0:
                    change_label = "Higher ⬆"
                elif change_percent < 0:
                    change_label = "Lower ⬇"
                else:
                    change_label = "No Change"

        except ValueError:
            message = "Enter valid numeric values."

    return render_template(
        "scenario.html",
        prediction=prediction,
        base_prediction=round(base_prediction, 2) if base_prediction else None,
        change_percent=round(change_percent, 2) if change_percent is not None else None,
        change_label=change_label,
        message=message,
        temp_value=temp_value,
        weekend_value=weekend_value,
        holiday_value=holiday_value
    )

# ================= ANOMALY DETECTION =================
@app.route("/anomalies")
def anomalies():

    if "user" not in session:
        return redirect(url_for("login"))

    if not MODEL_READY:
        return render_template("anomalies.html",
                               anomalies=[],
                               error=f"Model not ready: {MODEL_ERROR}")

    anomaly_data = forecast_engine.detect_anomalies()

    return render_template("anomalies.html",
                           anomalies=anomaly_data,
                           error=None)

# ================= ANALYSIS =================
@app.route("/analysis")
def analysis():

    if "user" not in session:
        return redirect(url_for("login"))

    graphs, summary = forecast_engine.get_demand_analysis()
    kpi = forecast_engine.get_kpi_metrics()

    return render_template("analysis.html",
                           graphs=graphs,
                           summary=summary,
                           kpi=kpi)    

# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True,use_reloader=False)