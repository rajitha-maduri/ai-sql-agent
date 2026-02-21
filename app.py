import streamlit as st
import re
import time
import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL
from langchain_community.chat_models import ChatOllama
import os
from dotenv import load_dotenv

st.set_page_config(page_title="AI SQL Assistant", layout="wide")
st.title("AI-Powered SQL Assistant")

# -----------------------------
# Load Environment
# -----------------------------
load_dotenv()

if not os.getenv("DB_HOST") or not os.getenv("DB_NAME"):
    st.error("Database configuration missing in .env file.")
    st.stop()

# -----------------------------
# Cached Resources
# -----------------------------
@st.cache_resource
def get_engine():
    connection_url = URL.create(
        "mssql+pyodbc",
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        query={
            "driver": "ODBC Driver 17 for SQL Server",
            "trusted_connection": "yes"
        },
    )
    return create_engine(connection_url)


@st.cache_resource
def get_llm():
    return ChatOllama(model="phi3", temperature=0)


engine = get_engine()
llm = get_llm()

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
# Session State
# -----------------------------
if "history" not in st.session_state:
    st.session_state.history = []

if "generated_sql" not in st.session_state:
    st.session_state.generated_sql = ""

if "result_df" not in st.session_state:
    st.session_state.result_df = None

# -----------------------------
# Helper Functions
# -----------------------------
def clean_model_sql(raw_output):
    clean_sql = re.sub(r"```sql|```", "", raw_output)
    match = re.search(
        r"(SELECT|WITH).*?;",
        clean_sql,
        re.IGNORECASE | re.DOTALL
    )
    return match.group(0).strip() if match else clean_sql.strip()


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


def detect_tables_in_query(user_query, tables):
    matched_tables = []
    for table in tables:
        if table.lower() in user_query.lower():
            matched_tables.append(table)
    return matched_tables


def execute_query(sql_query):
    start_time = time.time()

    with engine.connect() as conn:
        result = conn.execute(text(sql_query))
        rows = result.fetchmany(1001)
        cols = result.keys()

    exec_time = round(time.time() - start_time, 3)

    df = pd.DataFrame(rows, columns=cols)

    if len(df) > 1000:
        st.warning("Large result set returned. Showing first 1000 rows.")
        df = df.head(1000)

    return df, exec_time


# -----------------------------
# USER INPUT
# -----------------------------
user_query = st.text_input("Ask a question about your database:")

if st.button("Generate SQL") and user_query:

    matched_tables = detect_tables_in_query(user_query, tables)

    # Multi-table case
    if len(matched_tables) > 1:
        schema_context = ""
        for table in matched_tables:
            schema_context += f"\nTable: {table}\nColumns:\n"
            for col in inspector.get_columns(table):
                schema_context += f"- {col['name']}\n"

        instruction = "Generate JOIN query if required."

    # Single-table case
    else:
        schema_context = f"\nTable: {selected_table}\nColumns:\n"
        for col in columns:
            schema_context += f"- {col['name']}\n"

        instruction = f"Generate query using ONLY table '{selected_table}'. Do NOT use JOIN."

    prompt = f"""
You are a Microsoft SQL Server expert.

Schema:
{schema_context}

Rules:
- {instruction}
- Return ONLY valid T-SQL.
- Use TOP instead of LIMIT.

User Question:
{user_query}
"""

    with st.spinner("Generating SQL using AI..."):
        raw_output = llm.invoke(prompt).content.strip()

    generated_sql = clean_model_sql(raw_output)
    optimized_sql = optimize_query(generated_sql)

    st.session_state.generated_sql = optimized_sql


# -----------------------------
# EDITABLE SQL + EXECUTION
# -----------------------------
if st.session_state.generated_sql:

    st.subheader("Editable SQL")

    editable_sql = st.text_area(
        "Modify if needed:",
        value=st.session_state.generated_sql,
        height=150
    )

    forbidden = ["DROP", "DELETE", "TRUNCATE", "ALTER", "UPDATE", "INSERT"]

    if any(word in editable_sql.upper() for word in forbidden):
        st.error("⚠ Destructive queries blocked.")
    else:
        if st.button("Execute Query"):

            try:
                with st.spinner("Executing query..."):
                    df, exec_time = execute_query(editable_sql)

                st.session_state.result_df = df
                st.session_state.history.append(user_query)

                st.subheader("Query Result")
                st.dataframe(df, use_container_width=True)
                st.success(f"Execution Time: {exec_time} sec")

            except Exception as e:
                st.error(f"Execution Error: {str(e)}")


# -----------------------------
# CSV DOWNLOAD
# -----------------------------
if st.session_state.result_df is not None:

    csv_data = st.session_state.result_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="⬇ Download Result as CSV",
        data=csv_data,
        file_name="query_result.csv",
        mime="text/csv"
    )

# -----------------------------
# Sidebar History
# -----------------------------
st.sidebar.markdown("## 🕘 Prompt History")
for q in st.session_state.history[-5:]:
    st.sidebar.write(f"- {q}")