import streamlit as st
import pandas as pd
from datetime import datetime
import sqlite3
import requests
import os
import time

# --- 1. PAGE CONFIG ---
st.set_page_config(page_title="Sree Solutions", layout="wide", page_icon="🛍️")

# --- 2. CSS STYLING ---
st.markdown("""
<style>
    [data-testid="stAppViewContainer"] { background-color: #000000 !important; color: #ffffff !important; }
    [data-testid="stSidebar"] { background-color: #000000 !important; border-right: 2px solid #FFD700; }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label { color: #ffffff !important; font-weight: bold !important; }
    button[data-baseweb="tab"] p { color: #ffffff !important; font-weight: bold !important; }
    button[aria-selected="true"] { border-bottom: 4px solid #FFD700 !important; background-color: #1a1a1a !important; }
    button[aria-selected="true"] p { color: #FFD700 !important; }
    .stButton>button {
        background-color: #000000 !important; color: #FFD700 !important; 
        font-weight: bold !important; border: 2px solid #FFD700 !important;
        border-radius: 8px !important; width: 100% !important;
    }
    .stButton>button:hover { background-color: #FFD700 !important; color: #000000 !important; }
    [data-testid="stMetricValue"] { color: #FFD700 !important; font-weight: bold !important; }
    label[data-testid="stWidgetLabel"] p { color: #FFD700 !important; font-weight: bold !important; }
    h1, h2, h3 { color: #FFD700 !important; }
</style>
""", unsafe_allow_html=True)

# --- 3. DATABASE SETUP ---
def get_connection():
    return sqlite3.connect('sree_solutions_stable.db', check_same_thread=False)

def init_db():
    conn = get_connection(); c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS master_stock (product TEXT PRIMARY KEY, mrp REAL, ap_price REAL, sap_price REAL, stock INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sales_history (date TEXT, customer_name TEXT, customer_phone TEXT, product TEXT, qty INTEGER, mode TEXT, payment_mode TEXT, final_total REAL)''')
    conn.commit()
init_db()

# --- 4. TELEGRAM FUNCTIONS ---
def send_telegram(message):
    try:
        token = st.secrets["TELEGRAM_BOT_TOKEN"]
        chat_id = st.secrets["TELEGRAM_CHAT_ID"]
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
    except: pass

def send_sale_report(customer, date, total, items_list, total_qty, p_mode):
    report_msg = (
        "SALE CONFIRMED - SREE SOLUTIONS\n"
        "-------------------------------\n"
        f"👤 Customer: {customer}\n"
        f"📅 Date: {date}\n"
        f"💰 Total Sale: ₹{total:,.2f}\n"
        f"💳 Payment Mode: {p_mode}\n"
        "📦 Items Sold:\n"
        f"{items_list}"
        f"🔢 Total Items Count: {total_qty}\n"
        "✅ Status: Database Updated\n"
        "-------------------------------"
    )
    send_telegram(report_msg)

def send_inventory_report(action_type, details):
    date = datetime.now().strftime('%d-%m-%Y %H:%M')
    report_msg = (
        f"🛠️ STOCK UPDATE - SREE SOLUTIONS\n"
        "-------------------------------\n"
        f"📝 Action: {action_type}\n"
        f"📅 Date: {date}\n"
        "📦 Details:\n"
        f"{details}"
        "✅ Status: Inventory Updated\n"
        "-------------------------------"
    )
    send_telegram(report_msg)

# --- 5. SIDEBAR ---
with st.sidebar:
    if os.path.exists("logo.png"): st.image("logo.png", use_container_width=True)
    st.markdown("<h2 style='text-align: center;'>SREE SOLUTIONS</h2>", unsafe_allow_html=True)
    st.write("---")
    page = st.radio("SELECT PAGE:", ["🏠 Billing", "⚙️ Inventory", "📊 History"])

# --- 6. BILLING ---
if page == "🏠 Billing":
    st.markdown("<h1>🧾 NEW SALE</h1>", unsafe_allow_html=True)
    if 'k' not in st.session_state: st.session_state.k = 0
    col1, col2, col3 = st.columns([1, 1, 0.8])
    with col1: cust_name = st.text_input("👤 Customer Name")
    with col2: cust_phone = st.text_input("📞 Phone Number")
    with col3: pay_mode = st.selectbox("💰 Payment Mode", ["Cash", "PhonePe", "GPay", "Credit"])
    
    search_query = st.text_input("🔍 Search Product", "").lower()
    conn = get_connection()
    df_stock = pd.read_sql("SELECT * FROM master_stock", conn)
    
    if not df_stock.empty:
        df_filtered = df_stock[df_stock['product'].str.lower().str.contains(search_query, na=False)]
        df_display = df_filtered.copy()
        df_display['Qty'] = 0
        df_display['Price_Mode'] = "MRP"
        
        edited = st.data_editor(
            df_display, key=f"ed_{st.session_state.k}", use_container_width=True, hide_index=True,
            column_config={"Price_Mode": st.column_config.SelectboxColumn("Price_Mode", options=["MRP", "AP", "SAP"], required=True)},
            disabled=["product", "mrp", "ap_price", "sap_price", "stock"]
        )
        
        if not edited.empty:
            def calc_p(row):
                if row['Price_Mode'] == "AP": return row['ap_price']
                if row['Price_Mode'] == "SAP": return row['sap_price']
                return row['mrp']
            
            edited['Total'] = edited.apply(lambda r: calc_p(r) * r['Qty'], axis=1)
            sold = edited[edited['Qty'] > 0]
            if not sold.empty:
                g_total = sold['Total'].sum()
                st.metric("Total Bill Amount", f"₹ {g_total:,.2f}")
                if st.button("🚀 SAVE SALE & SEND REPORT"):
                    if not cust_name: st.error("Enter Name!")
                    else:
                        d_now = datetime.now().strftime('%d-%m-%Y %H:%M')
                        items_text = ""; total_items_count = 0
                        for _, r in sold.iterrows():
                            # Price Mode ni ikkada report text lo add chesthunna
                            items_text += f"• {r['product']} (Qty: {int(r['Qty'])}) [{r['Price_Mode']}]\n"
                            total_items_count += int(r['Qty'])
                            conn.execute("UPDATE master_stock SET stock = stock - ? WHERE product = ?", (r['Qty'], r['product']))
                            conn.execute("INSERT INTO sales_history VALUES (?,?,?,?,?,?,?,?)", (d_now, cust_name, cust_phone, r['product'], r['Qty'], r['Price_Mode'], pay_mode, r['Total']))
                        conn.commit()
                        send_sale_report(cust_name, d_now, g_total, items_text, total_items_count, pay_mode)
                        st.success("Sale Recorded!"); st.session_state.k += 1; time.sleep(1); st.rerun()

# --- 7. INVENTORY ---
elif page == "⚙️ Inventory":
    st.markdown("<h1>⚙️ STOCK MANAGEMENT</h1>", unsafe_allow_html=True)
    t1, t2 = st.tabs(["📝 ADD/EDIT PRODUCTS", "🔄 MONTHLY RESET"])
    with t1:
        st.write("Format: `Name MRP AP SAP Stock`")
        data = st.text_area("Paste Data:", key="inv_1")
        if st.button("➕ SAVE STOCK"):
            if data:
                conn = get_connection(); c = conn.cursor()
                update_details = ""
                for line in data.split('\n'):
                    p = line.replace(',', ' ').split()
                    if len(p) >= 5:
                        pname = " ".join(p[:-4]); m, a, s, q = p[-4], p[-3], p[-2], p[-1]
                        c.execute("INSERT OR REPLACE INTO master_stock VALUES (?,?,?,?,?)", (pname, m, a, s, q))
                        update_details += f"• {pname} (New Stock: {q})\n"
                conn.commit()
                send_inventory_report("Manual Stock Update/Add", update_details)
                st.success("Inventory Updated & Report Sent!")

    with t2:
        res = st.text_area("Paste Reset List:", key="inv_2")
        if st.button("🔄 RESET STOCK"):
            if res:
                conn = get_connection(); c = conn.cursor()
                reset_details = ""
                for line in res.split('\n'):
                    parts = line.strip().rsplit(' ', 1)
                    if len(parts) == 2:
                        c.execute("UPDATE master_stock SET stock = ? WHERE product = ?", (parts[1], parts[0]))
                        reset_details += f"• {parts[0]} (Reset to: {parts[1]})\n"
                conn.commit()
                send_inventory_report("Monthly Stock Reset", reset_details)
                st.success("Monthly Reset Done & Report Sent!")

# --- 8. HISTORY ---
else:
    st.markdown("<h1>📊 SALES HISTORY</h1>", unsafe_allow_html=True)
    conn = get_connection()
    df_h = pd.read_sql("SELECT * FROM sales_history ORDER BY rowid DESC", conn)
    if not df_h.empty:
        st.metric("Total Revenue", f"₹ {df_h['final_total'].sum():,.2f}")
        st.dataframe(df_h, use_container_width=True)