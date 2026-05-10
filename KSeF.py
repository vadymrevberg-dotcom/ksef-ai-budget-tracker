import streamlit as st

import pandas as pd

import sqlite3

import io

import xml.etree.ElementTree as ET

from openai import OpenAI





DB_FILE = "ksef_tracker.db"



def init_db():

    with sqlite3.connect(DB_FILE) as conn:

        c = conn.cursor()

        c.execute('''CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY, name TEXT UNIQUE)''')

        c.execute('''CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, project_id INTEGER, name TEXT, quantity REAL)''')

        c.execute('''CREATE TABLE IF NOT EXISTS purchases (id INTEGER PRIMARY KEY, project_id INTEGER, invoice_ref TEXT, ksef_name TEXT, matched_name TEXT, quantity REAL)''')

        conn.commit()



init_db()





def get_projects():

    with sqlite3.connect(DB_FILE) as conn:

        return pd.read_sql("SELECT id, name FROM projects", conn)



def create_project(name):

    with sqlite3.connect(DB_FILE) as conn:

        try:

            conn.cursor().execute("INSERT INTO projects (name) VALUES (?)", (name,))

            conn.commit()

            return True

        except sqlite3.IntegrityError:

            return False 



def save_budget(project_id, df):

    with sqlite3.connect(DB_FILE) as conn:

        

        conn.cursor().execute("DELETE FROM budget WHERE project_id = ?", (project_id,))

        for _, row in df.iterrows():

            conn.cursor().execute("INSERT INTO budget (project_id, name, quantity) VALUES (?, ?, ?)",

                                  (project_id, row['Nazwa'], row['Ilosc_Zaplanowana']))

        conn.commit()



def save_purchases(project_id, invoice_ref, matched_df):

    with sqlite3.connect(DB_FILE) as conn:

        for _, row in matched_df.iterrows():

            if row['Dopasowano_do'] != 'BRAK':

                conn.cursor().execute(

                    "INSERT INTO purchases (project_id, invoice_ref, ksef_name, matched_name, quantity) VALUES (?, ?, ?, ?, ?)",

                    (project_id, invoice_ref, row['Nazwa_KSeF'], row['Dopasowano_do'], row['Ilosc_Kupiona'])

                )

        conn.commit()



def get_project_report(project_id):

    with sqlite3.connect(DB_FILE) as conn:

        budget_df = pd.read_sql("SELECT name as Nazwa, quantity as Ilosc_Zaplanowana FROM budget WHERE project_id = ?", conn, params=(project_id,))

        purchases_df = pd.read_sql("SELECT matched_name as Nazwa, SUM(quantity) as Ilosc_Kupiona FROM purchases WHERE project_id = ? GROUP BY matched_name", conn, params=(project_id,))

       

    if budget_df.empty: return pd.DataFrame()

   

    report = pd.merge(budget_df, purchases_df, on='Nazwa', how='left')

    report['Ilosc_Kupiona'] = report['Ilosc_Kupiona'].fillna(0)

    report['Zostało do zamówienia'] = report['Ilosc_Zaplanowana'] - report['Ilosc_Kupiona']

    return report





st.set_page_config(page_title="KSeF Construction Tracker", layout="wide")

st.title("🏗️ KSeF: Kontrola Budżetu i Materiałów")



api_key = st.sidebar.text_input("Wprowadź klucz OpenAI (GPT-4o-mini)", type="password")





st.sidebar.header("Zarządzanie Inwestycją")

projects_df = get_projects()

project_options = {row['name']: row['id'] for _, row in projects_df.iterrows()}



selected_project_name = st.sidebar.selectbox("Wybierz projekt", options=["-- Wybierz --"] + list(project_options.keys()))

new_project_name = st.sidebar.text_input("Lub stwórz nowy projekt:")

if st.sidebar.button("Utwórz"):

    if new_project_name and create_project(new_project_name):

        st.sidebar.success(f"Utworzono: {new_project_name}")

        st.rerun()

    else:

        st.sidebar.error("Błąd lub projekt już istnieje.")



if selected_project_name == "-- Wybierz --":

    st.info("👈 Wybierz lub stwórz projekt w panelu bocznym, aby rozpocząć.")

    st.stop()



current_project_id = project_options[selected_project_name]

st.header(f"Inwestycja: {selected_project_name}")





def _local_name(tag: str) -> str: return tag.split("}", 1)[1] if "}" in tag else tag



def parse_ksef_xml(file) -> pd.DataFrame:

    root = ET.fromstring(file.getvalue())

    rows = []

    for el in root.iter():

        if _local_name(el.tag) != "FakturaWiersz": continue

        p7, p8b = "", "0"

        for child in list(el):

            name = _local_name(child.tag)

            if name == "P_7": p7 = (child.text or "").strip()

            elif name == "P_8B": p8b = (child.text or "").strip()

        rows.append({"Nazwa_KSeF": p7, "Ilosc_Kupiona": float(p8b) if p8b.replace('.','',1).isdigit() else 0.0})

    return pd.DataFrame(rows)



def ai_match_batch(ksef_names, budget_names, api_key):

    client = OpenAI(api_key=api_key)

    prompt = f"Kosztorys: {budget_names}\n\nFaktury: {ksef_names}"

    sys_prompt = "Dopasuj każdą pozycję z faktury do dokładnej nazwy z kosztorysu. Format: Faktura | Kosztorys. Brak dopasowania = BRAK."

    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}], temperature=0.1)

    return {line.split("|")[0].strip(): line.split("|")[1].strip() for line in (resp.choices[0].message.content or "").strip().split('\n') if "|" in line}





tab1, tab2, tab3 = st.tabs(["📊 Dashboard (Raport)", "📥 Wgraj Kosztorys (Excel)", "🧾 Wgraj Fakturę (XML)"])



with tab2:

    st.info("Wgranie nowego pliku Excel nadpisze poprzedni kosztorys dla tego projektu.")

    excel_file = st.file_uploader("Kosztorys (.xlsx)", type=["xlsx", "xls"], key="excel")

    if excel_file and st.button("Zapisz kosztorys w bazie"):

        df = pd.read_excel(io.BytesIO(excel_file.getvalue()))

        if 'Nazwa' in df.columns and 'Ilosc' in df.columns:

            df['Ilosc_Zaplanowana'] = pd.to_numeric(df['Ilosc'], errors='coerce').fillna(0)

            save_budget(current_project_id, df[['Nazwa', 'Ilosc_Zaplanowana']])

            st.success("Kosztorys zapisany! Przejdź do wgrywania faktur.")

        else:

            st.error("Brak kolumn 'Nazwa' lub 'Ilosc'.")



with tab3:

    xml_file = st.file_uploader("Faktura KSeF (.xml)", type=["xml"], key="xml")

    invoice_ref = st.text_input("Numer faktury (opcjonalnie, do historii):", value="FAKTURA_KSEF_1")

   

    if xml_file and st.button("Przetwórz Fakturę i Zapisz"):

        if not api_key: st.error("Wymagany klucz OpenAI w panelu bocznym."); st.stop()

       

        with sqlite3.connect(DB_FILE) as conn:

            budget_names = pd.read_sql("SELECT name FROM budget WHERE project_id = ?", conn, params=(current_project_id,))['name'].tolist()

           

        if not budget_names: st.error("Najpierw wgraj kosztorys (zakładka 2)."); st.stop()



        with st.spinner("Analiza..."):

            ksef_df = parse_ksef_xml(xml_file)

            ksef_names = ksef_df['Nazwa_KSeF'].unique().tolist()

            match_dict = ai_match_batch(ksef_names, budget_names, api_key)

           

            ksef_df['Dopasowano_do'] = ksef_df['Nazwa_KSeF'].map(match_dict)

            save_purchases(current_project_id, invoice_ref, ksef_df)

            st.success(f"Zapisano dane z faktury: {invoice_ref}. Sprawdź Dashboard.")



with tab1:

    report_df = get_project_report(current_project_id)

    if report_df.empty:

        st.warning("Brak danych budżetowych. Wgraj kosztorys.")

    else:

        st.subheader("Aktualne braki materiałowe i alerty")

        def highlight(val):

            return 'background-color: #ff4b4b' if val < 0 else 'background-color: #00cc66' if val == 0 else ''

       

        

        styled_df = report_df.style \

            .map(highlight, subset=['Zostało do zamówienia']) \

            .format({

                'Ilosc_Zaplanowana': '{:g}',

                'Ilosc_Kupiona': '{:g}',

                'Zostało do zamówienia': '{:g}'

            })

           

        st.dataframe(styled_df, use_container_width=True, hide_index=True)