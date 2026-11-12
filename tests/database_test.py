from src.shared.database import get_connection

# Test database connection
with get_connection() as conn:
    result = conn.execute("SELECT current_database()").fetchone()
    print(result)
