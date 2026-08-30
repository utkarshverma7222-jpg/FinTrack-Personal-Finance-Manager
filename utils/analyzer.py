import psycopg2
from datetime import datetime
from dotenv import load_dotenv
import os
from decimal import Decimal

load_dotenv()


def get_db_connection():
    """Connect to the local PostgreSQL database."""
    try:
        conn = psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            database=os.getenv("POSTGRES_DB", "expense_tracker"),
            user=os.getenv("POSTGRES_USER", "postgres"),
            password=os.getenv("POSTGRES_PASSWORD", ""),
            port=os.getenv("POSTGRES_PORT", "5432")
        )

        return conn

    except psycopg2.Error as e:
        print(f"Error connecting to PostgreSQL database: {e}")
        return None


def analyze_spending(user_id, month):
    """Analyzes spending patterns and provides advice."""

    conn = get_db_connection()

    if conn is None:
        return ["Unable to connect to the database."]

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                COALESCE(
                    SUM(
                        CASE
                            WHEN type = 'Income'
                            THEN amount
                            ELSE 0
                        END
                    )::float,
                    0
                ) AS income,

                COALESCE(
                    SUM(
                        CASE
                            WHEN type = 'Expense'
                            THEN amount
                            ELSE 0
                        END
                    )::float,
                    0
                ) AS expense

            FROM transactions

            WHERE user_id = %s
            AND to_char(date, 'YYYY-MM') = %s
        """, (user_id, month))

        total_income, total_expense = cursor.fetchone()

        if isinstance(total_income, Decimal):
            total_income = float(total_income)

        if isinstance(total_expense, Decimal):
            total_expense = float(total_expense)

        savings = total_income - total_expense

        advice = []

        if savings < 0:

            advice.append(
                "⚠️ You're spending more than you earn this month! "
                "Consider reducing expenses."
            )

        elif savings > 0 and savings < (0.2 * total_income):

            advice.append(
                "💡 You're saving some money, but try to save "
                "at least 20% of your income."
            )

        elif savings >= (0.2 * total_income):

            advice.append(
                "✅ Great job! You're saving a healthy portion "
                "of your income."
            )

        cursor.execute("""
            SELECT
                category,
                SUM(amount)::float AS total

            FROM transactions

            WHERE user_id = %s
            AND type = 'Expense'
            AND to_char(date, 'YYYY-MM') = %s

            GROUP BY category

            ORDER BY total DESC
        """, (user_id, month))

        expenses_by_category = cursor.fetchall()

        if expenses_by_category and total_expense > 0:

            for category, amount in expenses_by_category:

                if isinstance(amount, Decimal):
                    amount = float(amount)

                if amount > 0.5 * total_expense:

                    advice.append(
                        f"⚠️ You're spending "
                        f"{amount / total_expense * 100:.1f}% "
                        f"of your expenses on '{category}'. "
                        "Consider diversifying your spending."
                    )

                if amount > 0.3 * total_expense:

                    advice.append(
                        f"💸 You're spending a lot on '{category}'. "
                        "Maybe look for ways to reduce this expense."
                    )

        if total_expense == 0 and total_income > 0:

            advice.append(
                "🌟 You haven't recorded any expenses this month. "
                "Great savings!"
            )

        if total_income == 0:

            advice.append(
                "🔄 You haven't recorded any income this month. "
                "Don't forget to track your earnings!"
            )

        return advice

    except psycopg2.Error as e:

        print(f"Database error: {e}")

        return [
            "An error occurred while analyzing your spending."
        ]

    finally:

        cursor.close()
        conn.close()