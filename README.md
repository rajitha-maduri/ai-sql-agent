AI SQL Agent
Self-Healing, Explainable, Local LLM-Powered SQL Assistant

An enterprise-style AI-powered SQL assistant built using:

🖥 Streamlit
🗄 Microsoft SQL Server
🤖 Phi-3 (Local LLM via Ollama)
🔁 Self-healing retry engine
⚡ Performance-aware query optimization
🔒 Built-in safety layer

This project demonstrates how to build a self-correcting, explainable AI SQL system without relying on cloud APIs.

🚀 Features
### ✅ Natural Language → SQL
Ask business questions in plain English and automatically generate valid T-SQL.
Example: "Get the most experienced employees from each department"

### ✅ Self-Healing SQL Execution
If a query fails:
Captures SQL Server error
Sends error back to LLM
Automatically fixes query
Retries execution
Displays correction log

### ✅ Safety Layer
Prevents destructive queries: DROP, DELETE, UPDATE, ALTER, TRUNCATE, INSERT

### ✅ Performance Optimizer
Automatically adds TOP 100 if query has no row limit to prevent full table scans.

### ✅ AI-Powered Query Analysis
After execution, the system provides:
Query explanation
Performance risk level (Low / Medium / High)
Confidence score (0–100)

### ✅Execution Monitoring
Tracks query execution time
Warns for large result sets

### ✅ Prompt History
Stores user questions only, not raw SQL — improving auditability and UX clarity.

### ✅ Multi-table JOIN Support
AI can generate JOIN queries across multiple tables using full database schema awareness.

### ✅ CSV Export
Download query results directly as CSV for reporting and sharing.

Architecture
User Prompt
      ↓
Phi-3 (Local via Ollama)
      ↓
SQL Generation
      ↓
SQL Cleaner & Optimizer
      ↓
SQL Server Execution
      ↓
Error Feedback Loop (Auto-Fix if needed)
      ↓
AI Explanation + Performance Analysis

Tech Stack
Python
Streamlit
SQLAlchemy
Microsoft SQL Server
Ollama
Phi-3 LLM
Regex-based SQL sanitizer
dotenv for environment configuration

Setup Instructions
1. Install Ollama

Download:
https://ollama.com

Pull Phi-3 model: ollama pull phi3

2. Create .env File
Create a .env file in project root:
DB_HOST=localhost\SQLEXPRESS
DB_NAME=your_database_name

3. Install Dependencies
pip install -r requirements.txt

4. Run Application
streamlit run app.py

Example Use Cases
Show top 5 customers by revenue
Count transactions by month
Get highest performing store per region
Find employees with maximum experience per department

Author
Rajitha Maduri
Data Science | AI Systems | SQL Automation

If You Like This Project
Feel free to fork, contribute, or connect!