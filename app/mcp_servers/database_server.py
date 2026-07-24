import json
import sqlite3
import pandas as pd
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "DataAnalytics",
    instructions="A database query and analytics server. Use this to run SQL queries and analyze real dataset tables.",
)

def setup_real_db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    
    try:
        # Auto-download a real public dataset (Titanic dataset)
        print("Downloading real dataset (Titanic) from web...")
        url = "https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv"
        df = pd.read_csv(url)
        df.to_sql("titanic", conn, index=False)
        print("Titanic dataset loaded into SQLite!")
    except Exception as e:
        print(f"Failed to download dataset: {e}")
        # Fallback to a tiny mock table if offline
        df = pd.DataFrame({"id": [1,2], "name": ["Fallback", "Data"]})
        df.to_sql("titanic", conn, index=False)
    
    return conn

# Global connection for the server lifecycle
DB_CONN = setup_real_db()

@mcp.tool()
def execute_sql(query: str) -> str:
    """
    Execute a read-only SQL query against the database (SQLite dialect).
    
    Args:
        query: A valid SQLite SELECT query. Do NOT use DROP, DELETE, or UPDATE.
    """
    query_upper = query.upper()
    if any(forbidden in query_upper for forbidden in ["DROP", "DELETE", "UPDATE", "INSERT"]):
        return "Error: Only SELECT queries are permitted for safety reasons."
        
    try:
        df = pd.read_sql_query(query, DB_CONN)
        
        note = ""
        if len(df) > 50:
            df = df.head(50)
            note = "\n\n*Note: Results truncated to 50 rows for display.*"
            
        if df.empty:
            return "Query executed successfully, but returned 0 rows."
            
        # Convert DataFrame to a Markdown table manually to avoid 'tabulate' dependency
        headers = df.columns.tolist()
        markdown = "| " + " | ".join(headers) + " |\n"
        markdown += "|-" + "-|-".join(["-" * len(h) for h in headers]) + "-|\n"
        
        for _, row in df.iterrows():
            row_vals = [str(val).replace("\n", " ") for val in row.values]
            markdown += "| " + " | ".join(row_vals) + " |\n"
            
        return f"Query Results:\n{markdown}{note}\n\nPlease present this exact markdown table to the user."
    except Exception as e:
        return f"SQL Error: {str(e)}"

@mcp.tool()
def get_table_schema(table_name: str) -> str:
    """
    Get the schema (columns and types) for a specific table.
    
    Args:
        table_name: The name of the table ('titanic')
    """
    try:
        query = f"PRAGMA table_info({table_name});"
        df = pd.read_sql_query(query, DB_CONN)
        if df.empty:
            return f"Error: Table '{table_name}' does not exist."
        return json.dumps(df.to_dict(orient="records"), indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.resource("db://schema/all")
def get_full_schema() -> str:
    """
    Provides the full database schema definitions. 
    The AI should read this BEFORE attempting to write SQL.
    """
    return """DATABASE SCHEMA

Table: titanic
- PassengerId (INTEGER)
- Survived (INTEGER): 0 = No, 1 = Yes
- Pclass (INTEGER): Ticket class (1 = 1st, 2 = 2nd, 3 = 3rd)
- Name (TEXT)
- Sex (TEXT)
- Age (REAL)
- SibSp (INTEGER): # of siblings / spouses aboard
- Parch (INTEGER): # of parents / children aboard
- Ticket (TEXT)
- Fare (REAL)
- Cabin (TEXT)
- Embarked (TEXT): Port of Embarkation (C = Cherbourg, Q = Queenstown, S = Southampton)
"""

@mcp.resource("db://queries/templates")
def sql_templates_resource() -> str:
    """Read-only SQL analytics templates."""
    return json.dumps({
        "templates": [
            {"name": "Count Rows", "query": "SELECT COUNT(*) FROM titanic;"},
            {"name": "Filter Survived", "query": "SELECT Pclass, Sex, AVG(Age), AVG(Fare) FROM titanic WHERE Survived = 1 GROUP BY Pclass, Sex;"},
            {"name": "Fare Stats", "query": "SELECT MIN(Fare), MAX(Fare), AVG(Fare) FROM titanic;"}
        ]
    }, indent=2)

@mcp.prompt()
def sql_assistant(business_question: str) -> str:
    """
    A prompt to help translate business questions into SQL analysis.
    
    Args:
        business_question: The question the user wants answered
    """
    return f"You are an expert Data Analyst. The user has asked the following business question:\n\n" \
           f"\"{business_question}\"\n\n" \
           "Please follow this process to answer:\n" \
           "1. First, read the `db://schema/all` resource to understand the available tables.\n" \
           "2. Formulate a SQL query to answer the question.\n" \
           "3. Use the `execute_sql` tool to run your query.\n" \
           "4. If you get a SQL error, fix your query and try again.\n" \
           "5. Present the final data to the user in a clear, formatted summary (use markdown tables or bullet points).\n\n" \
           "Explain your reasoning briefly before executing the query."

@mcp.prompt()
def database_health_audit() -> str:
    """Generate a database schema health audit prompt."""
    return (
        "You are a Database Administrator auditing the SQLite database.\n"
        "1. Read the schema resource `db://schema/all`.\n"
        "2. Check row counts and data types for performance.\n"
        "3. Provide indexing and performance recommendations."
    )

if __name__ == "__main__":
    mcp.run()
