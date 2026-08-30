
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
from psycopg2.extras import DictCursor
from datetime import datetime
from utils.graph import generate_graph
from utils.analyzer import analyze_spending
from utils.filters import filter_data
import os
from collections import defaultdict
from dotenv import load_dotenv
from urllib.parse import urlparse

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")
app.config["VERSION"] = str(datetime.now().timestamp())
app.config["ADMIN_USERNAME"] = os.getenv("ADMIN_USERNAME", "admin")


# ---------------------------------------------------------
# DATABASE CONNECTION
# ---------------------------------------------------------
def get_db_connection():
    """Connect to PostgreSQL."""
    try:
        if os.getenv("DATABASE_URL"):
            url = urlparse(os.getenv("DATABASE_URL"))
            return psycopg2.connect(
                host=url.hostname,
                database=url.path[1:] if url.path else None,
                user=url.username,
                password=url.password,
                port=url.port or 5432
            )

        return psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            database=os.getenv("POSTGRES_DB", "expense_tracker"),
            user=os.getenv("POSTGRES_USER", "postgres"),
            password=os.getenv("POSTGRES_PASSWORD"),
            port=os.getenv("POSTGRES_PORT", "5432")
        )

    except psycopg2.Error as e:
        print(f"Error connecting to PostgreSQL database: {e}")
        raise


# ---------------------------------------------------------
# DATABASE INITIALIZATION
# ---------------------------------------------------------
def init_db():
    """Create required tables and columns."""

    commands = (
        """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS transactions (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            type VARCHAR(10) NOT NULL,
            amount DECIMAL(10, 2) NOT NULL,
            category VARCHAR(50) NOT NULL,
            date DATE NOT NULL,
            other_details VARCHAR(255),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY,
            full_name VARCHAR(100),
            email VARCHAR(100),
            phone VARCHAR(20),
            address TEXT,
            currency VARCHAR(3) DEFAULT '₹',
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """,

        """
        CREATE TABLE IF NOT EXISTS login_history (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            login_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """
    )

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        for command in commands:
            cursor.execute(command)

        # Safe for an existing database created by the old version.
        cursor.execute("""
            ALTER TABLE transactions
            ADD COLUMN IF NOT EXISTS other_details VARCHAR(255)
        """)

        conn.commit()

    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        print(f"Error creating database tables: {e}")
        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


init_db()


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------
def get_user_id(username):
    """Get user ID from username."""

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM users WHERE username = %s",
            (username,)
        )
        result = cursor.fetchone()
        return result[0] if result else None

    except psycopg2.Error as e:
        print(f"Error getting user ID: {e}")
        return None

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_currency(user_id):
    """Get user's currency symbol."""

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT currency FROM profiles WHERE user_id = %s",
            (user_id,)
        )
        result = cursor.fetchone()
        return result[0] if result else "₹"

    except psycopg2.Error as e:
        print(f"Error getting currency: {e}")
        return "₹"

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def login_required():
    return "username" in session and "user_id" in session


# ---------------------------------------------------------
# AUTH
# ---------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def index():

    if "username" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        action = request.form.get("action")

        if not username or not password:
            flash("Username and password are required.")
            return render_template("index.html")

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            if action == "login":

                cursor.execute(
                    "SELECT id, username, password FROM users WHERE username = %s",
                    (username,)
                )

                user = cursor.fetchone()

                if user and check_password_hash(user[2], password):

                    session["username"] = user[1]
                    session["user_id"] = user[0]

                    # Save login history
                    cursor.execute(
                        """
                        INSERT INTO login_history (user_id, login_time)
                        VALUES (%s, CURRENT_TIMESTAMP)
                        """,
                        (user[0],)
                    )

                    conn.commit()

                    return redirect(url_for("dashboard"))

                flash("Invalid username or password.")

            elif action == "register":

                hashed_password = generate_password_hash(password)

                try:
                    cursor.execute(
                        """
                        INSERT INTO users (username, password)
                        VALUES (%s, %s)
                        """,
                        (username, hashed_password)
                    )

                    conn.commit()
                    flash("Registration successful! Please login.")

                except psycopg2.IntegrityError:
                    conn.rollback()
                    flash("Username already exists.")

            else:
                flash("Invalid action.")

        except psycopg2.Error as e:

            if conn:
                conn.rollback()

            print(f"Database error: {e}")
            flash("An error occurred. Please try again.")

        finally:

            if cursor:
                cursor.close()

            if conn:
                conn.close()

    return render_template("index.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------
@app.route("/dashboard")
def dashboard():

    if not login_required():
        return redirect(url_for("index"))

    user_id = session["user_id"]
    current_month = datetime.now().strftime("%Y-%m")

    graph_path = generate_graph(user_id, current_month)

    conn = None
    cursor = None

    income = 0
    expenses = 0
    savings = 0
    balance = 0
    outstanding = 0
    currency = "₹"
    recent_transactions = []
    category_expenses = {}

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        # Current month income
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
            AND type = 'Income'
            AND to_char(date, 'YYYY-MM') = %s
            """,
            (user_id, current_month)
        )
        income = cursor.fetchone()[0] or 0

        # Current month expenses
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
            AND type = 'Expense'
            AND to_char(date, 'YYYY-MM') = %s
            """,
            (user_id, current_month)
        )
        expenses = cursor.fetchone()[0] or 0

        # Current month savings
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
            AND type = 'Savings'
            AND to_char(date, 'YYYY-MM') = %s
            """,
            (user_id, current_month)
        )
        savings = cursor.fetchone()[0] or 0

        balance = float(income) - float(expenses) - float(savings)

        # Outstanding
        cursor.execute(
            """
            SELECT
                COALESCE(
                    SUM(CASE WHEN type = 'Income' THEN amount ELSE 0 END),
                    0
                ),
                COALESCE(
                    SUM(CASE WHEN type IN ('Expense', 'Savings')
                             THEN amount ELSE 0 END),
                    0
                )
            FROM transactions
            WHERE user_id = %s
            """,
            (user_id,)
        )

        total_income, total_outflow = cursor.fetchone()
        outstanding = max(
            float(total_outflow or 0) - float(total_income or 0),
            0
        )

        # Currency
        cursor.execute(
            "SELECT currency FROM profiles WHERE user_id = %s",
            (user_id,)
        )
        currency_result = cursor.fetchone()
        currency = currency_result[0] if currency_result else "₹"

        # Recent transactions
        cursor.execute(
            """
            SELECT id, date, type, category, other_details, amount
            FROM transactions
            WHERE user_id = %s
            ORDER BY date DESC, id DESC
            LIMIT 20
            """,
            (user_id,)
        )
        recent_transactions = cursor.fetchall()

        # Category breakdown
        cursor.execute(
            """
            SELECT category, COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
            AND type = 'Expense'
            AND to_char(date, 'YYYY-MM') = %s
            GROUP BY category
            ORDER BY SUM(amount) DESC
            """,
            (user_id, current_month)
        )

        category_expenses = {
            row[0]: float(row[1])
            for row in cursor.fetchall()
        }

    except psycopg2.Error as e:

        print(f"Database error: {e}")
        flash("An error occurred while fetching dashboard data.")

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    advice = analyze_spending(user_id, current_month)

    return render_template(
        "dashboard.html",
        graph_path=graph_path,
        income=income,
        expenses=expenses,
        savings=savings,
        balance=balance,
        outstanding=outstanding,
        advice=advice,
        config=app.config,
        currency=currency,
        recent_transactions=recent_transactions,
        category_expenses=category_expenses
    )


# ---------------------------------------------------------
# PROFILE
# ---------------------------------------------------------
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if not login_required():
        return redirect(url_for("index"))

    user_id = session["user_id"]

    if request.method == "POST":

        full_name = request.form.get("full_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        address = request.form.get("address")
        currency = request.form.get("currency", "₹")

        conn = None
        cursor = None

        try:

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT 1 FROM profiles WHERE user_id = %s",
                (user_id,)
            )

            exists = cursor.fetchone()

            if exists:

                cursor.execute(
                    """
                    UPDATE profiles
                    SET full_name = %s,
                        email = %s,
                        phone = %s,
                        address = %s,
                        currency = %s
                    WHERE user_id = %s
                    """,
                    (
                        full_name,
                        email,
                        phone,
                        address,
                        currency,
                        user_id
                    )
                )

            else:

                cursor.execute(
                    """
                    INSERT INTO profiles
                    (user_id, full_name, email, phone, address, currency)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        full_name,
                        email,
                        phone,
                        address,
                        currency
                    )
                )

            conn.commit()
            flash("Profile updated successfully!")
            return redirect(url_for("profile"))

        except psycopg2.Error as e:

            if conn:
                conn.rollback()

            print(f"Database error: {e}")
            flash("An error occurred while updating profile.")

        finally:

            if cursor:
                cursor.close()

            if conn:
                conn.close()

    profile_data = {
        "full_name": "",
        "email": "",
        "phone": "",
        "address": "",
        "currency": "₹"
    }

    conn = None
    cursor = None

    try:

        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=DictCursor)

        cursor.execute(
            "SELECT * FROM profiles WHERE user_id = %s",
            (user_id,)
        )

        row = cursor.fetchone()

        if row:

            profile_data = {
                "full_name": row["full_name"] or "",
                "email": row["email"] or "",
                "phone": row["phone"] or "",
                "address": row["address"] or "",
                "currency": row["currency"] or "₹"
            }

    except psycopg2.Error as e:

        print(f"Database error: {e}")
        flash("An error occurred while loading profile data.")

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    return render_template(
        "profile.html",
        profile=profile_data
    )


# ---------------------------------------------------------
# ADD TRANSACTION
# ---------------------------------------------------------
@app.route("/add", methods=["GET", "POST"])
def add_expense():

    if not login_required():
        return redirect(url_for("index"))

    if request.method == "POST":

        user_id = session["user_id"]

        try:
            trans_type = request.form["type"]
            amount = float(request.form["amount"])
            category = request.form["category"]
            date = request.form["date"]

            other_details = request.form.get(
                "other_details",
                ""
            ).strip()

            if category != "Other":
                other_details = None

            if amount < 0:
                flash("Amount cannot be negative.")
                return render_template(
                    "add_expense.html",
                    datetime=datetime
                )

        except (KeyError, ValueError):

            flash("Please enter valid transaction details.")

            return render_template(
                "add_expense.html",
                datetime=datetime
            )

        conn = None
        cursor = None

        try:

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO transactions
                (
                    user_id,
                    type,
                    amount,
                    category,
                    date,
                    other_details
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    trans_type,
                    amount,
                    category,
                    date,
                    other_details
                )
            )

            conn.commit()

            flash("Transaction added successfully!")
            return redirect(url_for("dashboard"))

        except psycopg2.Error as e:

            if conn:
                conn.rollback()

            print(f"Database error: {e}")
            flash("An error occurred while adding transaction.")

        finally:

            if cursor:
                cursor.close()

            if conn:
                conn.close()

    return render_template(
        "add_expense.html",
        datetime=datetime
    )


# ---------------------------------------------------------
# TRANSACTION HISTORY
# ---------------------------------------------------------
@app.route("/history")
def history():

    if not login_required():
        return redirect(url_for("index"))

    user_id = session["user_id"]

    conn = None
    cursor = None
    transactions = []

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, date, type, category, other_details, amount
            FROM transactions
            WHERE user_id = %s
            ORDER BY date DESC, id DESC
            """,
            (user_id,)
        )

        transactions = cursor.fetchall()

    except psycopg2.Error as e:

        print(f"Database error: {e}")
        flash("Could not load transaction history.")

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    return render_template(
        "history.html",
        transactions=transactions,
        currency=get_currency(user_id)
    )


# ---------------------------------------------------------
# STATISTICS
# ---------------------------------------------------------
@app.route("/statistics", methods=["GET", "POST"])
def statistics():

    if not login_required():
        return redirect(url_for("index"))

    if request.method == "POST":

        start_date = request.form["start_date"]
        end_date = request.form["end_date"]
        category = request.form.get("category", "").strip()

        return redirect(
            url_for(
                "stats_result",
                start_date=start_date,
                end_date=end_date,
                category=category
            )
        )

    return render_template("statistics.html")


@app.route("/stats_result")
def stats_result():

    if not login_required():
        return redirect(url_for("index"))

    user_id = session["user_id"]

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category", "")

    filtered_data = filter_data(
        user_id,
        start_date,
        end_date,
        category
    )

    income = sum(
        t["amount"]
        for t in filtered_data
        if t["type"] == "Income"
    )

    expenses = sum(
        t["amount"]
        for t in filtered_data
        if t["type"] == "Expense"
    )

    savings = sum(
        t["amount"]
        for t in filtered_data
        if t["type"] == "Savings"
    )

    balance = income - expenses - savings

    category_expenses = defaultdict(float)

    for transaction in filtered_data:

        if transaction["type"] == "Expense":

            category_expenses[
                transaction["category"]
            ] += transaction["amount"]

    return render_template(
        "stats_result.html",
        income=income,
        expenses=expenses,
        savings=savings,
        balance=balance,
        start_date=start_date,
        end_date=end_date,
        category_expenses=dict(category_expenses),
        category=category,
        currency=get_currency(user_id)
    )


# ---------------------------------------------------------
# ADMIN / USER HISTORY
# ---------------------------------------------------------
# Set ADMIN_USERNAME in .env.
# Example:
# ADMIN_USERNAME=admin
#
# Then register/login using that username.
def is_admin():
    configured_admin = os.getenv("ADMIN_USERNAME", "admin").strip()
    return session.get("username") == configured_admin


def admin_required():
    return login_required() and is_admin()


@app.route("/admin/users")
def admin_users():

    if not admin_required():
        flash("Admin access required.")
        return redirect(url_for("dashboard"))

    conn = None
    cursor = None
    users = []

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                u.id,
                u.username,
                COUNT(DISTINCT lh.id) AS login_count,
                MAX(lh.login_time) AS last_login
            FROM users u
            LEFT JOIN login_history lh
                ON u.id = lh.user_id
            GROUP BY u.id, u.username
            ORDER BY u.username
            """
        )

        users = cursor.fetchall()

    except psycopg2.Error as e:

        print(f"Database error: {e}")
        flash("Could not load users.")

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    return render_template(
        "admin_users.html",
        users=users
    )


@app.route("/admin/user/<int:user_id>")
def admin_user_detail(user_id):

    if not admin_required():
        flash("Admin access required.")
        return redirect(url_for("dashboard"))

    conn = None
    cursor = None

    username = None
    transactions = []
    login_history = []
    totals = {
        "income": 0,
        "expenses": 0,
        "savings": 0,
        "balance": 0
    }
    category_expenses = {}

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        # User
        cursor.execute(
            "SELECT username FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        if not user:
            flash("User not found.")
            return redirect(url_for("admin_users"))

        username = user[0]

        # Complete transactions
        cursor.execute(
            """
            SELECT id, date, type, category, other_details, amount
            FROM transactions
            WHERE user_id = %s
            ORDER BY date DESC, id DESC
            """,
            (user_id,)
        )

        transactions = cursor.fetchall()

        # Login history
        cursor.execute(
            """
            SELECT login_time
            FROM login_history
            WHERE user_id = %s
            ORDER BY login_time DESC
            """,
            (user_id,)
        )

        login_history = cursor.fetchall()

        # Totals
        cursor.execute(
            """
            SELECT
                COALESCE(
                    SUM(CASE WHEN type = 'Income'
                             THEN amount ELSE 0 END), 0
                ),
                COALESCE(
                    SUM(CASE WHEN type = 'Expense'
                             THEN amount ELSE 0 END), 0
                ),
                COALESCE(
                    SUM(CASE WHEN type = 'Savings'
                             THEN amount ELSE 0 END), 0
                )
            FROM transactions
            WHERE user_id = %s
            """,
            (user_id,)
        )

        income, expenses, savings = cursor.fetchone()

        totals = {
            "income": float(income or 0),
            "expenses": float(expenses or 0),
            "savings": float(savings or 0),
            "balance": (
                float(income or 0)
                - float(expenses or 0)
                - float(savings or 0)
            )
        }

        # Category breakdown
        cursor.execute(
            """
            SELECT
                category,
                COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
            AND type = 'Expense'
            GROUP BY category
            ORDER BY SUM(amount) DESC
            """,
            (user_id,)
        )

        category_expenses = {
            row[0]: float(row[1])
            for row in cursor.fetchall()
        }

    except psycopg2.Error as e:

        print(f"Database error: {e}")
        flash("Could not load user details.")

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    return render_template(
        "admin_user_detail.html",
        username=username,
        transactions=transactions,
        login_history=login_history,
        totals=totals,
        category_expenses=category_expenses,
        currency=get_currency(user_id)
    )


# ---------------------------------------------------------
# RUN
# ---------------------------------------------------------
if __name__ == "__main__":
    app.run()
