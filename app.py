import streamlit as st
import re
import time
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL
from langchain_community.chat_models import ChatOllama
import os
from dotenv import load_dotenv

st.set_page_config(page_title="AI SQL Assistant", layout="wide")

st.title("Enterprise AI SQL Assistant (Local - Phi3)")

load_dotenv()

if not os.getenv("DB_HOST") or not os.getenv("DB_NAME"):
    st.error("Database configuration missing in .env file.")
    st.stop()

connection_url = URL.create(
    "mssql+pyodbc",
    host=os.getenv("DB_HOST"),
    database=os.getenv("DB_NAME"),
    query={
        "driver": "ODBC Driver 17 for SQL Server",
        "trusted_connection": "yes"
    },
)

engine = create_engine(connection_url)

# -----------------------------
# Local LLM
# -----------------------------
llm = ChatOllama(model="phi3", temperature=0)

# -----------------------------
# Sidebar - Database Explorer
# -----------------------------
inspector = inspect(engine)
tables = inspector.get_table_names()
if not tables:
    st.error("No tables found in database.")
    st.stop()

st.sidebar.title("📂 Database Explorer")

selected_table = st.sidebar.selectbox("Select Table", tables)
columns = inspector.get_columns(selected_table)

with st.sidebar.expander(f"📄 Columns in {selected_table}", expanded=True):
    for col in columns:
        st.write(f"- {col['name']} ({col['type']})")

# -----------------------------
# Query History (Store Prompt)
# -----------------------------
if "history" not in st.session_state:
    st.session_state.history = []

st.sidebar.markdown("## 🕘 Prompt History")
for q in st.session_state.history[-5:]:
    st.sidebar.write(f"- {q}")

# -----------------------------
# Helper: Clean SQL
# -----------------------------
def clean_model_sql(raw_output):
    clean_sql = re.sub(r"```sql|```", "", raw_output)
    match = re.search(
        r"(SELECT|WITH).*?;",
        clean_sql,
        re.IGNORECASE | re.DOTALL
    )
    return match.group(0).strip() if match else clean_sql.strip()

# -----------------------------
# Performance Optimizer
# -----------------------------
def optimize_query(sql_query):
    if "TOP" not in sql_query.upper() and "COUNT" not in sql_query.upper():
        sql_query = re.sub(
            r"SELECT",
            "SELECT TOP 100",
            sql_query,
            count=1,
            flags=re.IGNORECASE
        )
    return sql_query

# -----------------------------
# Execution with Retry
# -----------------------------
def execute_with_retry(sql_query, max_retries=2):
    correction_log = []

    for attempt in range(1, max_retries + 2):

        st.info(f"🔄 Attempt {attempt}")

        try:
            start_time = time.time()

            with engine.connect() as conn:
                result = conn.execute(text(sql_query))
                rows = result.fetchmany(1001)

            if len(rows) > 1000:
                st.warning("Large result set returned. Showing first 1000 rows.")
                rows = rows[:1000]
                
                exec_time = round(time.time() - start_time, 3)

            # Explain & Confidence
            explain_prompt = f"""
                Explain this SQL query and analyze performance risk.

                SQL:
                {sql_query}

                Return format:
                Explanation: <text>
                Performance: <low/medium/high>
                Confidence: <0-100>
            """

            explanation = llm.invoke(explain_prompt).content.strip()

            return rows, None, None, correction_log, explanation, exec_time

        except Exception as e:
            error_message = str(e)

            if attempt > max_retries:
                return None, None, error_message, correction_log, None, None

            st.warning("❌ Query failed. Asking AI to fix it...")

            fix_prompt = f"""
                Fix this SQL Server query.

                SQL:
                {sql_query}

                Error:
                {error_message}

                Return ONLY corrected SQL.
            """

            corrected = llm.invoke(fix_prompt).content.strip()
            corrected_sql = clean_model_sql(corrected)

            correction_log.append({
                "attempt": attempt,
                "error": error_message,
                "corrected_sql": corrected_sql
            })

            sql_query = corrected_sql

    return None, None, "Unexpected failure", correction_log, None, None

# -----------------------------
# User Input
# -----------------------------
user_query = st.text_input("Ask a question about the selected table:")

if user_query:

    schema_info = f"Table: {selected_table}\nColumns:\n"
    for col in columns:
        schema_info += f"- {col['name']}\n"

    prompt = f"""
        You are a SQL Server expert.

        Schema:
        {schema_info}

        Generate a valid T-SQL query.

        Return ONLY SQL.
        User Question:
        {user_query}
    """

    raw_output = llm.invoke(prompt).content.strip()
    generated_sql = clean_model_sql(raw_output)
    optimized_sql = optimize_query(generated_sql)

    st.subheader("Editable SQL")
    editable_sql = st.text_area("Modify if needed:", value=optimized_sql, height=150)

    # Safety Layer
    forbidden = ["DROP", "DELETE", "TRUNCATE", "ALTER", "UPDATE", "INSERT"]
    if any(word in editable_sql.upper() for word in forbidden):
        st.error("⚠ Destructive queries blocked.")
    else:
        if st.button("▶ Execute Query"):

            rows, cols, error, correction_log, explanation, exec_time = execute_with_retry(editable_sql)

            # Store USER PROMPT
            st.session_state.history.append(user_query)

            # Show correction log
            if correction_log:
                st.subheader("🛠 Correction Log")
                for log in correction_log:
                    st.markdown(f"Attempt {log['attempt']}")
                    st.error(log["error"])
                    st.code(log["corrected_sql"], language="sql")

            if error:
                st.error(error)
            else:
                st.subheader("Query Result")
                st.dataframe(rows, use_container_width=True)

                st.success(f"Execution Time: {exec_time} sec")

                if explanation:
                    st.subheader("AI Analysis")
                    st.write(explanation)