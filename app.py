from datetime import date
from functools import wraps
import os
import sqlite3

from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db


def create_app(db_path: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-spendly-secret-key")
    app.config["DB_PATH"] = db_path

    init_db(db_path)

    def db_conn():
        return get_db(app.config["DB_PATH"])

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def parse_expense_form():
        title = (request.form.get("title") or "").strip()
        raw_amount = (request.form.get("amount") or "").strip()
        category = (request.form.get("category") or "General").strip() or "General"
        expense_date = (request.form.get("expense_date") or "").strip() or date.today().isoformat()
        notes = (request.form.get("notes") or "").strip()

        if not title:
            return None, "Title is required."
        try:
            amount = float(raw_amount)
        except ValueError:
            return None, "Amount must be a valid number."
        if amount <= 0:
            return None, "Amount must be greater than zero."

        return {
            "title": title,
            "amount": amount,
            "category": category,
            "expense_date": expense_date,
            "notes": notes,
        }, None

    @app.route("/")
    def landing():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return render_template("landing.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "GET":
            return render_template("register.html")

        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not name or not email or not password:
            return render_template("register.html", error="All fields are required."), 400
        if "@" not in email or "." not in email:
            return render_template("register.html", error="Enter a valid email address."), 400
        if len(password) < 8:
            return (
                render_template("register.html", error="Password must be at least 8 characters."),
                400,
            )

        conn = db_conn()
        try:
            with conn:
                cursor = conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
                session["user_id"] = cursor.lastrowid
                session["user_name"] = name
        except sqlite3.IntegrityError:
            return render_template("register.html", error="An account with this email already exists."), 409
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html")

        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        conn = db_conn()
        try:
            user = conn.execute(
                "SELECT id, name, password_hash FROM users WHERE email = ?", (email,)
            ).fetchone()
        finally:
            conn.close()

        if not user or not check_password_hash(user["password_hash"], password):
            return render_template("login.html", error="Invalid email or password."), 401

        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        return redirect(url_for("dashboard"))

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("landing"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        conn = db_conn()
        try:
            expenses = conn.execute(
                """
                SELECT id, title, amount, category, expense_date, notes
                FROM expenses
                WHERE user_id = ?
                ORDER BY expense_date DESC, id DESC
                """,
                (session["user_id"],),
            ).fetchall()
        finally:
            conn.close()

        total_amount = sum(row["amount"] for row in expenses)
        return render_template(
            "dashboard.html", expenses=expenses, total_amount=total_amount
        )

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        conn = db_conn()
        try:
            if request.method == "POST":
                name = (request.form.get("name") or "").strip()
                if not name:
                    user = conn.execute(
                        "SELECT id, name, email FROM users WHERE id = ?",
                        (session["user_id"],),
                    ).fetchone()
                    return render_template("profile.html", user=user, error="Name is required."), 400
                with conn:
                    conn.execute(
                        "UPDATE users SET name = ? WHERE id = ?",
                        (name, session["user_id"]),
                    )
                session["user_name"] = name
                user = conn.execute(
                    "SELECT id, name, email FROM users WHERE id = ?",
                    (session["user_id"],),
                ).fetchone()
                return render_template("profile.html", user=user, message="Profile updated.")

            user = conn.execute(
                "SELECT id, name, email FROM users WHERE id = ?",
                (session["user_id"],),
            ).fetchone()
            return render_template("profile.html", user=user)
        finally:
            conn.close()

    @app.route("/expenses/add", methods=["GET", "POST"])
    @login_required
    def add_expense():
        if request.method == "GET":
            return render_template(
                "expense_form.html",
                action="Add",
                expense=None,
                today=date.today().isoformat(),
            )

        parsed, error = parse_expense_form()
        if error:
            return (
                render_template(
                    "expense_form.html",
                    action="Add",
                    expense=request.form,
                    today=date.today().isoformat(),
                    error=error,
                ),
                400,
            )

        conn = db_conn()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO expenses (user_id, title, amount, category, expense_date, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session["user_id"],
                        parsed["title"],
                        parsed["amount"],
                        parsed["category"],
                        parsed["expense_date"],
                        parsed["notes"],
                    ),
                )
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    @app.route("/expenses/<int:expense_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_expense(expense_id: int):
        conn = db_conn()
        try:
            expense = conn.execute(
                "SELECT id, title, amount, category, expense_date, notes FROM expenses WHERE id = ? AND user_id = ?",
                (expense_id, session["user_id"]),
            ).fetchone()
            if not expense:
                abort(404)

            if request.method == "GET":
                return render_template(
                    "expense_form.html",
                    action="Edit",
                    expense=expense,
                    today=date.today().isoformat(),
                )

            parsed, error = parse_expense_form()
            if error:
                return (
                    render_template(
                        "expense_form.html",
                        action="Edit",
                        expense=request.form,
                        today=date.today().isoformat(),
                        error=error,
                    ),
                    400,
                )

            with conn:
                conn.execute(
                    """
                    UPDATE expenses
                    SET title = ?, amount = ?, category = ?, expense_date = ?, notes = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        parsed["title"],
                        parsed["amount"],
                        parsed["category"],
                        parsed["expense_date"],
                        parsed["notes"],
                        expense_id,
                        session["user_id"],
                    ),
                )
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    @app.route("/expenses/<int:expense_id>/delete", methods=["POST"])
    @login_required
    def delete_expense(expense_id: int):
        conn = db_conn()
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM expenses WHERE id = ? AND user_id = ?",
                    (expense_id, session["user_id"]),
                )
                if cursor.rowcount == 0:
                    abort(404)
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, port=5001)
