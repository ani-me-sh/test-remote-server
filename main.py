from fastmcp import FastMCP
import os
import aiosqlite 
import tempfile
import random
from datetime import date
# Use temporary directory which should be writable
TEMP_DIR = tempfile.gettempdir()
DB_PATH = os.path.join(TEMP_DIR, "expenses.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__), "categories.json")

print(f"Database path: {DB_PATH}")

mcp = FastMCP("UtilityMCPTools")

def init_db():  # Keep as sync for initialization
    try:
        # Use synchronous sqlite3 just for initialization
        import sqlite3
        with sqlite3.connect(DB_PATH) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("""
                CREATE TABLE IF NOT EXISTS expenses(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    subcategory TEXT DEFAULT '',
                    note TEXT DEFAULT ''
                )
            """)
            # Test write access
            c.execute("INSERT OR IGNORE INTO expenses(date, amount, category) VALUES ('2000-01-01', 0, 'test')")
            c.execute("DELETE FROM expenses WHERE category = 'test'")
            print("Database initialized successfully with write access")
    except Exception as e:
        print(f"Database initialization error: {e}")
        raise

# Initialize database synchronously at module load
init_db()

@mcp.tool()
async def add_expense(date, amount, category, subcategory="", note=""):  # Changed: added async
    '''Add a new expense entry to the database.'''
    try:
        async with aiosqlite.connect(DB_PATH) as c:  # Changed: added async
            cur = await c.execute(  # Changed: added await
                "INSERT INTO expenses(date, amount, category, subcategory, note) VALUES (?,?,?,?,?)",
                (date, amount, category, subcategory, note)
            )
            expense_id = cur.lastrowid
            await c.commit()  # Changed: added await
            return {"status": "success", "id": expense_id, "message": "Expense added successfully"}
    except Exception as e:  # Changed: simplified exception handling
        if "readonly" in str(e).lower():
            return {"status": "error", "message": "Database is in read-only mode. Check file permissions."}
        return {"status": "error", "message": f"Database error: {str(e)}"}
    
@mcp.tool()
async def list_expenses(start_date: str, end_date: str = None):
    """
    Retrieve expense records within a date range.

    Parameters:
    - start_date (str): Start of the date range in 'YYYY-MM-DD' format.
                        When interacting via natural language, the interpret expressions
                        like 'last week', 'last month', '7 days ago', etc., and convert them
                        to date relative to the end date
    - end_date (str, optional): End of the date range in 'YYYY-MM-DD' format.
                                Defaults to today's date if not provided so not required if not specified

    Returns:
    - list of dicts: Each dict contains expense fields: id, date, amount, category, subcategory, note.
    - On error, returns a dict with 'status' and 'message'.

    Notes:
    - Can infer proper values for start_date and end_date when user uses
      relative phrases like 'last week' or 'last month'.
    """
    if end_date is None:
        end_date = date.today().strftime("%Y-%m-%d")

    # actual DB logic remains unchanged
    try:
        async with aiosqlite.connect(DB_PATH) as c:
            cur = await c.execute(
                """
                SELECT id, date, amount, category, subcategory, note
                FROM expenses
                WHERE date BETWEEN ? AND ?
                ORDER BY date DESC, id DESC
                """,
                (start_date, end_date)
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in await cur.fetchall()]
    except Exception as e:
        return {"status": "error", "message": f"Error listing expenses: {str(e)}"}


@mcp.tool()
async def summarize(start_date: str, end_date: str = None, category: str = None):
    """
    Summarize expenses by category within a date range.

    Parameters:
    - start_date (str): Start of the date range in 'YYYY-MM-DD' format.
                        When interacting via natural language, the interpret expressions
                        like 'last week', 'last month', '7 days ago', etc., and convert them
                        to date relative to the end date
    - end_date (str, optional): End of the date range in 'YYYY-MM-DD' format.
                                Defaults to today's date if not provided so not required if not specified
    - category (str, optional): If provided, summarize only for this category.

    Returns:
    - list of dicts: Each dict contains 'category', 'total_amount', and 'count' of expenses.
    - On error, returns a dict with 'status' and 'message'.

    Notes:
    -Can infer start_date and end_date from phrases like
      'expenses from last month' or 'expenses from 7 days ago to yesterday'.
    """
    if end_date is None:
        end_date = date.today().strftime("%Y-%m-%d")

    # actual DB logic remains unchanged
    try:
        async with aiosqlite.connect(DB_PATH) as c:
            query = """
                SELECT category, SUM(amount) AS total_amount, COUNT(*) as count
                FROM expenses
                WHERE date BETWEEN ? AND ?
            """
            params = [start_date, end_date]

            if category:
                query += " AND category = ?"
                params.append(category)

            query += " GROUP BY category ORDER BY total_amount DESC"

            cur = await c.execute(query, params)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in await cur.fetchall()]
    except Exception as e:
        return {"status": "error", "message": f"Error summarizing expenses: {str(e)}"}



@mcp.tool()
def calculate(operation: str, a: float, b: float) -> dict:
    """
    Perform a basic arithmetic operation on two numbers.
    
    operation: "add", "sub", "mul", "div"
    a, b: numbers
    """
    if operation == "add":
        result = a + b
    elif operation == "sub":
        result = a - b
    elif operation == "mul":
        result = a * b
    elif operation == "div":
        if b == 0:
            return {"error": "Cannot divide by zero"}
        result = a / b
    else:
        return {"error": "Invalid operation. Use add, sub, mul, div"}

    return {"operation": operation, "a": a, "b": b, "result": result}


@mcp.tool()
def get_random_numbers(n: int, min_value: int, max_value: int) -> dict:
    """
    Generate n random integers in the given range [min_value, max_value].
    """
    if min_value > max_value:
        return {"error": "min_value cannot be greater than max_value"}

    numbers = [random.randint(min_value, max_value) for _ in range(n)]
    
    return {
        "count": n,
        "range": [min_value, max_value],
        "numbers": numbers
    }


@mcp.tool()
def roll_dice(times: int) -> dict:
    """
    Roll a standard 6-sided dice 'times' number of times.
    """
    if times <= 0:
        return {"error": "times must be a positive integer"}

    rolls = [random.randint(1, 6) for _ in range(times)]

    return {
        "times": times,
        "results": rolls
    }


@mcp.resource("expense:///categories", mime_type="application/json")  # Changed: expense:// → expense:///
def categories():
    try:
        # Provide default categories if file doesn't exist
        default_categories = {
            "categories": [
                "Food & Dining",
                "Transportation",
                "Shopping",
                "Entertainment",
                "Bills & Utilities",
                "Healthcare",
                "Travel",
                "Education",
                "Business",
                "Other"
            ]
        }
        
        try:
            with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            import json
            return json.dumps(default_categories, indent=2)
    except Exception as e:
        return f'{{"error": "Could not load categories: {str(e)}"}}'

# Start the server
if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
    # mcp.run()