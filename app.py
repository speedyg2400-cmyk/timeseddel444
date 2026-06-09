import os
import sqlite3
from datetime import date, datetime, timedelta
from flask import Flask, g, render_template, request, redirect, url_for, send_file, flash

APP_NAME = "Containercare Time"
COMPANY_NAME = "Containercare"
EMPLOYEE_NAME = "Mike Bondesen"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-locally")

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(DATA_DIR, "timesheets.sqlite3"))


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_date TEXT NOT NULL,
            clock_in TEXT NOT NULL,
            clock_out TEXT NOT NULL,
            break_minutes INTEGER NOT NULL DEFAULT 0,
            ot50_from TEXT,
            ot50_to TEXT,
            ot100_from TEXT,
            ot100_to TEXT,
            note TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    db.commit()


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def pay_period_for(day: date):
    if day.day >= 21:
        start = date(day.year, day.month, 21)
        if day.month == 12:
            end = date(day.year + 1, 1, 20)
        else:
            end = date(day.year, day.month + 1, 20)
    else:
        end = date(day.year, day.month, 20)
        if day.month == 1:
            start = date(day.year - 1, 12, 21)
        else:
            start = date(day.year, day.month - 1, 21)
    return start, end


def next_period(start: date):
    probe = start + timedelta(days=35)
    return pay_period_for(probe)[0]


def prev_period(start: date):
    probe = start - timedelta(days=1)
    return pay_period_for(probe)[0]


def minutes_between(day_s, start_s, end_s):
    if not start_s or not end_s:
        return 0
    start = datetime.strptime(f"{day_s} {start_s}", "%Y-%m-%d %H:%M")
    end = datetime.strptime(f"{day_s} {end_s}", "%Y-%m-%d %H:%M")
    if end < start:
        end += timedelta(days=1)
    return max(0, int((end - start).total_seconds() // 60))


def fmt_hours(minutes):
    return f"{minutes / 60:.2f}".replace(".", ",")


def period_entries(start: date, end: date):
    db = get_db()
    rows = db.execute(
        "SELECT * FROM entries WHERE work_date BETWEEN ? AND ? ORDER BY work_date ASC, clock_in ASC",
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    enriched = []
    totals = {"normal": 0, "ot50": 0, "ot100": 0, "break": 0, "gross": 0}
    for r in rows:
        gross = minutes_between(r["work_date"], r["clock_in"], r["clock_out"])
        break_m = int(r["break_minutes"] or 0)
        ot50 = minutes_between(r["work_date"], r["ot50_from"], r["ot50_to"])
        ot100 = minutes_between(r["work_date"], r["ot100_from"], r["ot100_to"])
        normal = max(0, gross - break_m - ot50 - ot100)
        totals["gross"] += gross
        totals["break"] += break_m
        totals["normal"] += normal
        totals["ot50"] += ot50
        totals["ot100"] += ot100
        item = dict(r)
        item.update({
            "gross_h": fmt_hours(gross),
            "break_h": fmt_hours(break_m),
            "normal_h": fmt_hours(normal),
            "ot50_h": fmt_hours(ot50),
            "ot100_h": fmt_hours(ot100),
            "date_dk": parse_date(r["work_date"]).strftime("%d-%m-%Y"),
        })
        enriched.append(item)
    totals_h = {k + "_h": fmt_hours(v) for k, v in totals.items()}
    totals.update(totals_h)
    return enriched, totals


def all_days(start: date, end: date):
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


@app.before_request
def before_request():
    init_db()


@app.route("/", methods=["GET", "POST"])
def index():
    selected = request.args.get("period")
    today = date.today()
    if selected:
        start = parse_date(selected)
        end = pay_period_for(start)[1]
    else:
        start, end = pay_period_for(today)

    if request.method == "POST":
        work_date = request.form["work_date"]
        now = datetime.utcnow().isoformat(timespec="seconds")
        data = (
            work_date,
            request.form["clock_in"],
            request.form["clock_out"],
            int(request.form.get("break_minutes") or 0),
            request.form.get("ot50_from") or None,
            request.form.get("ot50_to") or None,
            request.form.get("ot100_from") or None,
            request.form.get("ot100_to") or None,
            request.form.get("note") or None,
            now,
            now,
        )
        get_db().execute(
            """INSERT INTO entries
            (work_date, clock_in, clock_out, break_minutes, ot50_from, ot50_to, ot100_from, ot100_to, note, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            data,
        )
        get_db().commit()
        flash("Registreringen er gemt.")
        return redirect(url_for("index", period=pay_period_for(parse_date(work_date))[0].isoformat()))

    entries, totals = period_entries(start, end)
    return render_template(
        "index.html",
        app_name=APP_NAME,
        company=COMPANY_NAME,
        employee=EMPLOYEE_NAME,
        start=start,
        end=end,
        prev_start=prev_period(start),
        next_start=next_period(start),
        entries=entries,
        totals=totals,
    )


@app.route("/delete/<int:entry_id>", methods=["POST"])
def delete_entry(entry_id):
    row = get_db().execute("SELECT work_date FROM entries WHERE id=?", (entry_id,)).fetchone()
    get_db().execute("DELETE FROM entries WHERE id=?", (entry_id,))
    get_db().commit()
    period = pay_period_for(parse_date(row["work_date"]))[0].isoformat() if row else date.today().isoformat()
    flash("Registreringen er slettet.")
    return redirect(url_for("index", period=period))


@app.route("/history")
def history():
    rows = get_db().execute("SELECT DISTINCT work_date FROM entries ORDER BY work_date DESC").fetchall()
    periods = []
    seen = set()
    for r in rows:
        s, e = pay_period_for(parse_date(r["work_date"]))
        if s.isoformat() in seen:
            continue
        seen.add(s.isoformat())
        entries, totals = period_entries(s, e)
        periods.append({"start": s, "end": e, "count": len(entries), "totals": totals})
    return render_template("history.html", periods=periods, app_name=APP_NAME, company=COMPANY_NAME, employee=EMPLOYEE_NAME)


@app.route("/print/<period>")
def print_sheet(period):
    start = parse_date(period)
    _, end = pay_period_for(start)
    entries, totals = period_entries(start, end)
    return render_template(
        "print.html",
        app_name=APP_NAME,
        company=COMPANY_NAME,
        employee=EMPLOYEE_NAME,
        start=start,
        end=end,
        days=all_days(start, end),
        entries=entries,
        totals=totals,
        generated=datetime.now().strftime("%d-%m-%Y %H:%M"),
    )


@app.route("/download-db")
def download_db():
    return send_file(DB_PATH, as_attachment=True, download_name="containercare-timesheets.sqlite3")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
