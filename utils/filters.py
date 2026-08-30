import psycopg2
from dotenv import load_dotenv
import os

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


def filter_data(user_id, start_date, end_date, category=None):
    """Filters transaction data based on user criteria."""

    conn = get_db_connection()

    if conn is None:
        return []

    try:
        cursor = conn.cursor()

        query = """
            SELECT type, amount, category, date
            FROM transactions
            WHERE user_id = %s
            AND date BETWEEN %s AND %s
        """

        params = [user_id, start_date, end_date]

        if category:
            query += " AND category = %s"
            params.append(category)

        query += " ORDER BY date"

        cursor.execute(query, tuple(params))

        rows = cursor.fetchall()

        result = []

        for row in rows:

            result.append({
                "type": row[0],
                "amount": float(row[1]),
                "category": row[2],
                "date": row[3].strftime("%Y-%m-%d")
            })

        return result

    except psycopg2.Error as e:

        print(f"Database error: {e}")

        return []

    finally:

        cursor.close()
        conn.close()