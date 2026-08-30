import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from datetime import datetime
import psycopg2
import os
from dotenv import load_dotenv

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


def generate_graph(user_id, month):
    """Generates a financial overview graph."""

    conn = get_db_connection()

    if conn is None:
        return None

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                date,
                SUM(
                    CASE
                        WHEN type = 'Income'
                        THEN amount
                        ELSE 0
                    END
                ) AS income,

                SUM(
                    CASE
                        WHEN type = 'Expense'
                        THEN amount
                        ELSE 0
                    END
                ) AS expense,

                SUM(
                    CASE
                        WHEN type = 'Savings'
                        THEN amount
                        ELSE 0
                    END
                ) AS savings

            FROM transactions

            WHERE user_id = %s
            AND to_char(date, 'YYYY-MM') = %s

            GROUP BY date
            ORDER BY date
        """, (user_id, month))

        data = cursor.fetchall()

        if not data:
            return None

        dates = [row[0].strftime("%d") for row in data]

        income = [float(row[1] or 0) for row in data]
        expenses = [float(row[2] or 0) for row in data]
        savings = [float(row[3] or 0) for row in data]

        # Cumulative values
        cum_income = []
        cum_expenses = []
        cum_savings = []

        total_income = 0
        total_expenses = 0
        total_savings = 0

        for i, e, s in zip(income, expenses, savings):

            total_income += i
            total_expenses += e
            total_savings += s

            cum_income.append(total_income)
            cum_expenses.append(total_expenses)
            cum_savings.append(total_savings)

        # Create graph
        plt.figure(figsize=(10, 6))

        bar_width = 0.2
        x = range(len(dates))

        plt.bar(
            [i - bar_width for i in x],
            cum_income,
            width=bar_width,
            label="Income"
        )

        plt.bar(
            x,
            cum_expenses,
            width=bar_width,
            label="Expenses"
        )

        plt.bar(
            [i + bar_width for i in x],
            cum_savings,
            width=bar_width,
            label="Savings"
        )

        plt.xticks(x, dates)

        plt.title(
            f"Financial Overview - "
            f"{datetime.strptime(month, '%Y-%m').strftime('%B %Y')}"
        )

        plt.xlabel("Day of Month")
        plt.ylabel("Amount")

        plt.legend()
        plt.grid(True)

        # Save graph
        os.makedirs("static/graphs", exist_ok=True)

        graph_path = (
            f"static/graphs/"
            f"graph_{user_id}_{month}.png"
        )

        plt.savefig(
            graph_path,
            dpi=100,
            bbox_inches="tight"
        )

        plt.close()

        return f"graphs/graph_{user_id}_{month}.png"

    except psycopg2.Error as e:

        print(f"Database error: {e}")

        return None

    except Exception as e:

        print(f"Error generating graph: {e}")

        return None

    finally:

        cursor.close()
        conn.close()