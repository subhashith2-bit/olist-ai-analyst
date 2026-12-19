import pandas as pd
from app.ui_helpers import refusal_message

sql = "SELECT 'Error: Cannot access .env' AS error_message LIMIT 0"

result = refusal_message(sql, pd.DataFrame())

print("Refusal test:", result)