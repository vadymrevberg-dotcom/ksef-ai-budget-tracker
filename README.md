# KSeF Budget & Invoice AI Tracker

## The Business Problem
With the implementation of the National e-Invoice System (KSeF) in Poland, construction companies and general contractors are forced to process invoices as raw XML files. Project managers and accountants spend countless hours manually cross-referencing these XML invoices against planned Excel budgets to track material shortages and overspends. 

## The Solution
A micro-SaaS Streamlit application that automates construction budget tracking. It ingests planned budgets (Excel) and parses incoming KSeF invoices (XML). Using an LLM (OpenAI GPT-4o-mini), it performs semantic matching to bridge the gap between "Vendor Invoice Names" and "Internal Budget Names", storing the progress in a relational database and displaying a real-time shortage dashboard.

## Tech Stack & Architecture
- **Frontend:** `Streamlit` (Rapid UI/UX for internal business tools).
- **Database:** `SQLite` (Persistent storage for projects, budgets, and purchases).
- **Data Engineering:** `pandas`, `xml.etree.ElementTree` (XML KSeF parsing).
- **AI Integration:** `OpenAI API` (Semantic string matching and fuzzy logic).

## Project Structure
```text
├── app.py                  # Main Streamlit application and backend logic
├── requirements.txt        # Python dependencies
├── .gitignore              # Ignores local .db files to protect financial data
└── demo_data/              # Sample budget (.xlsx) and KSeF invoice (.xml) for testing