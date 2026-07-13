import streamlit as st
import pandas as pd
from datetime import date, timedelta
import calendar as cal
from streamlit_gsheets import GSheetsConnection

# ----------------------------------------------------------------------
# CONFIG
# ----------------------------------------------------------------------
st.set_page_config(page_title="🏠 Dorm Bills Splitter", page_icon="🏠", layout="wide")

DEFAULT_MEMBERS = ["Member 1", "Member 2", "Member 3", "Member 4"]
DEFAULT_CATEGORIES = ["⛽ Gas", "⚡ Listrik", "💧 Air", "📶 WiFi", "🍚 Makanan", "🧹 Kebersihan"]

# Worksheet (tab) names inside the Google Sheet used as the database
WS_EXPENSES = "expenses"
WS_AWAY = "away"
WS_CATEGORIES = "categories"
WS_MEMBERS = "members"

# ----------------------------------------------------------------------
# CUTE STYLING
# ----------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700&display=swap');

html, body, [class*="css"]  {
    font-family: 'Poppins', sans-serif;
}

.stApp {
    background: linear-gradient(160deg, #FFF6F0 0%, #FDEBF3 45%, #EAF6FF 100%);
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #FFE3EC 0%, #FFF6F0 100%);
}

h1, h2, h3 {
    color: #6B4C5B;
}

.cute-card {
    background: #FFFFFF;
    border-radius: 20px;
    padding: 1.2rem 1.4rem;
    box-shadow: 0 4px 14px rgba(180, 130, 160, 0.18);
    margin-bottom: 1rem;
    border: 1px solid #FBE1EC;
}

.member-card {
    background: linear-gradient(135deg, #FFFFFF 0%, #FFF0F5 100%);
    border-radius: 18px;
    padding: 1rem 1.2rem;
    text-align: center;
    box-shadow: 0 4px 12px rgba(180, 130, 160, 0.15);
    border: 1px solid #FBE1EC;
}

.member-name {
    font-weight: 700;
    font-size: 1.05rem;
    color: #6B4C5B;
}

.member-amount {
    font-size: 1.6rem;
    font-weight: 700;
    color: #E8739B;
    margin-top: 0.2rem;
}

.small-note {
    color: #9A8494;
    font-size: 0.82rem;
}

div.stButton > button {
    border-radius: 14px;
    border: none;
    background: #F5A9C0;
    color: white;
    font-weight: 600;
    padding: 0.5rem 1.2rem;
}
div.stButton > button:hover {
    background: #E8739B;
    color: white;
}
</style>
""", unsafe_allow_html=True)


# ----------------------------------------------------------------------
# GOOGLE SHEETS CONNECTION (persistent storage — survives app sleep/reboot)
# ----------------------------------------------------------------------
conn = st.connection("gsheets", type=GSheetsConnection)


def _safe_read(worksheet, columns, ttl=30):
    """Read a worksheet as a DataFrame with the given columns. Cached for `ttl`
    seconds by the connection itself so repeated calls within that window
    don't hit the Google Sheets API again (avoids quota errors)."""
    try:
        df = conn.read(worksheet=worksheet, ttl=ttl)
        df = df.dropna(how="all")
        for c in columns:
            if c not in df.columns:
                df[c] = None
        df = df[columns].reset_index(drop=True)
    except Exception as e:
        st.error(
            f"⚠️ Gagal membaca worksheet '{worksheet}' dari Google Sheets. "
            f"Cek apakah secrets.toml sudah diisi dan sheet-nya sudah dishare ke service account. "
            f"Detail error: {e}"
        )
        df = pd.DataFrame(columns=columns)
    return df


def _safe_write(worksheet, df):
    try:
        conn.update(worksheet=worksheet, data=df)
        return True
    except Exception as e:
        st.error(f"⚠️ Gagal menyimpan ke worksheet '{worksheet}': {e}")
        return False


def _load_list_from_sheet(worksheet, col_name, default):
    df = _safe_read(worksheet, [col_name])
    values = df[col_name].dropna().tolist()
    if not values:
        _safe_write(worksheet, pd.DataFrame({col_name: default}))
        return default.copy()
    return values


def _load_expenses_from_sheet():
    return _safe_read(WS_EXPENSES, ["Month", "Category", "Amount", "Note"])


def _load_away_from_sheet():
    df = _safe_read(WS_AWAY, ["Member", "Start", "End", "Reason"])
    if not df.empty:
        df["Start"] = pd.to_datetime(df["Start"], errors="coerce")
        df["End"] = pd.to_datetime(df["End"], errors="coerce")
    return df


# ------------------------------------------------------------------
# SESSION-STATE CACHE
#
# Streamlit re-runs this whole script on every click / keystroke. If we
# called conn.read() at the top level every time, that's 4 Google Sheets
# API reads PER INTERACTION — easily blowing past the free 60-reads/minute
# quota. Instead we read each worksheet from Google Sheets only ONCE per
# browser session (cached in st.session_state), and every save() below
# updates that same in-memory copy directly instead of re-reading from
# Sheets. A manual "🔄 Sync ulang" button in the sidebar lets you pull in
# changes made by other dorm members from their own session.
# ------------------------------------------------------------------
if "members_data" not in st.session_state:
    st.session_state["members_data"] = _load_list_from_sheet(WS_MEMBERS, "Member", DEFAULT_MEMBERS)
if "categories_data" not in st.session_state:
    st.session_state["categories_data"] = _load_list_from_sheet(WS_CATEGORIES, "Category", DEFAULT_CATEGORIES)
if "expenses_data" not in st.session_state:
    st.session_state["expenses_data"] = _load_expenses_from_sheet()
if "away_data" not in st.session_state:
    st.session_state["away_data"] = _load_away_from_sheet()


def load_expenses():
    return st.session_state["expenses_data"]


def save_expenses(df):
    st.session_state["expenses_data"] = df.reset_index(drop=True)
    _safe_write(WS_EXPENSES, df)


def load_away():
    return st.session_state["away_data"]


def save_away(df):
    out = df.copy()
    if not out.empty:
        out["Start"] = pd.to_datetime(out["Start"])
        out["End"] = pd.to_datetime(out["End"])
    st.session_state["away_data"] = out.reset_index(drop=True)
    to_write = out.copy()
    if not to_write.empty:
        to_write["Start"] = to_write["Start"].dt.strftime("%Y-%m-%d")
        to_write["End"] = to_write["End"].dt.strftime("%Y-%m-%d")
    _safe_write(WS_AWAY, to_write)


def load_list(worksheet, col_name, default):
    key = "members_data" if worksheet == WS_MEMBERS else "categories_data"
    return st.session_state[key]


def save_list(worksheet, col_name, values):
    key = "members_data" if worksheet == WS_MEMBERS else "categories_data"
    st.session_state[key] = values
    _safe_write(worksheet, pd.DataFrame({col_name: values}))


def sync_from_sheets():
    st.session_state["members_data"] = _load_list_from_sheet(WS_MEMBERS, "Member", DEFAULT_MEMBERS)
    st.session_state["categories_data"] = _load_list_from_sheet(WS_CATEGORIES, "Category", DEFAULT_CATEGORIES)
    st.session_state["expenses_data"] = _load_expenses_from_sheet()
    st.session_state["away_data"] = _load_away_from_sheet()


def month_options(n_back=12, n_fwd=6):
    today = date.today()
    months = []
    y, m = today.year, today.month
    idx = y * 12 + (m - 1)
    for offset in range(-n_back, n_fwd + 1):
        total = idx + offset
        yy = total // 12
        mm = total % 12 + 1
        months.append(f"{yy}-{mm:02d}")
    return months


def days_in_month(month_str):
    y, m = map(int, month_str.split("-"))
    return cal.monthrange(y, m)[1]


def month_bounds(month_str):
    y, m = map(int, month_str.split("-"))
    start = date(y, m, 1)
    end = date(y, m, cal.monthrange(y, m)[1])
    return start, end


def overlap_days(a_start, a_end, b_start, b_end):
    latest_start = max(a_start, b_start)
    earliest_end = min(a_end, b_end)
    delta = (earliest_end - latest_start).days + 1
    return max(0, delta)


# ----------------------------------------------------------------------
# LOAD STATE
# ----------------------------------------------------------------------
members = load_list(WS_MEMBERS, "Member", DEFAULT_MEMBERS)
categories = load_list(WS_CATEGORIES, "Category", DEFAULT_CATEGORIES)
expenses_df = load_expenses()
away_df = load_away()

# ----------------------------------------------------------------------
# SIDEBAR: manage members & categories
# ----------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🧸 Pengaturan")

    st.markdown("#### 👩‍🤝‍👩 Nama Anggota")
    new_members = []
    for i, m in enumerate(members):
        new_members.append(st.text_input(f"Anggota {i+1}", value=m, key=f"member_{i}"))
    if new_members != members:
        members = new_members
        save_list(WS_MEMBERS, "Member", members)

    st.markdown("---")
    st.markdown("#### 🏷️ Kategori Pengeluaran")
    st.caption("Tambah / hapus kategori sesuka hati~")

    cats_to_keep = []
    for i, c in enumerate(categories):
        col1, col2 = st.columns([4, 1])
        with col1:
            val = st.text_input(f"cat_{i}", value=c, key=f"cat_input_{i}", label_visibility="collapsed")
        with col2:
            keep = not st.button("🗑️", key=f"del_cat_{i}")
        if keep:
            cats_to_keep.append(val)

    new_cat = st.text_input("➕ Kategori baru", key="new_cat_input", placeholder="misal: 🛒 Belanja Dapur")
    if st.button("Tambah kategori"):
        if new_cat.strip() and new_cat.strip() not in cats_to_keep:
            cats_to_keep.append(new_cat.strip())

    if cats_to_keep != categories:
        categories = cats_to_keep
        save_list(WS_CATEGORIES, "Category", categories)
    else:
        categories = cats_to_keep

    st.markdown("---")
    st.caption("💾 Data tersimpan permanen di Google Sheets kamu — aman walau app sleep/reboot.")
    if st.button("🔄 Sync ulang dari Google Sheets"):
        sync_from_sheets()
        st.success("Ditarik data terbaru dari Google Sheets!")
        st.rerun()
    st.caption("Klik ini kalau anggota lain habis nambah data dari sesi/HP mereka sendiri.")


# ----------------------------------------------------------------------
# HEADER
# ----------------------------------------------------------------------
st.markdown("# 🏠 Dorm Bills Splitter")
st.markdown(
    "<span class='small-note'>Patungan bayar gas, listrik, air, wifi, dan lain-lain jadi lebih fair — "
    "yang lagi dinas/liburan otomatis bayar lebih sedikit 🧡</span>",
    unsafe_allow_html=True,
)
st.write("")

tab1, tab2, tab3 = st.tabs(["🧾 Pengeluaran Bulanan", "📅 Hari Absen dari Dorm", "📊 Ringkasan & Pembagian"])

# ----------------------------------------------------------------------
# TAB 1 — MONTHLY EXPENSES
# ----------------------------------------------------------------------
with tab1:
    st.markdown("### 🧾 Catat Pengeluaran")

    months = month_options()
    current_month_default = date.today().strftime("%Y-%m")
    sel_month = st.selectbox(
        "Pilih bulan",
        months,
        index=months.index(current_month_default) if current_month_default in months else 0,
        key="expense_month_select",
    )

    if "expense_form_nonce" not in st.session_state:
        st.session_state["expense_form_nonce"] = 0
    nonce = st.session_state["expense_form_nonce"]
    form_key = f"add_expense_form_{sel_month}_{nonce}"

    with st.form(form_key, clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 1, 2])
        with c1:
            cat_choice = st.selectbox(
                "Kategori", categories if categories else ["(belum ada kategori)"],
                key=f"cat_choice_{sel_month}_{nonce}",
            )
        with c2:
            amount = st.number_input(
                "Jumlah (₩)", min_value=0.0, step=1000.0, format="%.0f",
                key=f"amount_input_{sel_month}_{nonce}",
            )
        with c3:
            note = st.text_input(
                "Catatan (opsional)", placeholder="misal: tagihan bulan ini agak naik",
                key=f"note_input_{sel_month}_{nonce}",
            )
        submitted = st.form_submit_button("➕ Tambah Pengeluaran")
        if submitted:
            if not categories:
                st.warning("Belum ada kategori. Tambahkan kategori dulu di sidebar ya.")
            elif amount <= 0:
                st.warning("Jumlahnya masih ₩ 0 — isi dulu nominalnya sebelum ditambahkan.")
            else:
                new_row = pd.DataFrame([{
                    "Month": sel_month, "Category": cat_choice, "Amount": amount, "Note": note
                }])
                expenses_df = pd.concat([expenses_df, new_row], ignore_index=True)
                save_expenses(expenses_df)
                st.session_state["expense_form_nonce"] += 1
                st.success(f"Ditambahkan: {cat_choice} — ₩ {amount:,.0f}")
                st.rerun()

    st.markdown(f"#### Daftar pengeluaran bulan **{sel_month}**")
    month_expenses = expenses_df[expenses_df["Month"] == sel_month].reset_index(drop=True)

    if month_expenses.empty:
        st.info("Belum ada pengeluaran tercatat untuk bulan ini.")
    else:
        edited = st.data_editor(
            month_expenses,
            num_rows="dynamic",
            use_container_width=True,
            key="expense_editor",
            column_config={
                "Amount": st.column_config.NumberColumn("Amount (₩)", format="₩ %,d"),
            },
        )
        if st.button("💾 Simpan perubahan", key="save_expenses_btn"):
            other_months = expenses_df[expenses_df["Month"] != sel_month]
            expenses_df = pd.concat([other_months, edited], ignore_index=True)
            save_expenses(expenses_df)
            st.success("Tersimpan!")

        total = month_expenses["Amount"].sum()
        st.markdown(
            f"<div class='cute-card'>💰 <b>Total pengeluaran bulan {sel_month}: "
            f"₩ {total:,.0f}</b></div>",
            unsafe_allow_html=True,
        )

# ----------------------------------------------------------------------
# TAB 2 — AWAY DAYS CALENDAR
# ----------------------------------------------------------------------
with tab2:
    st.markdown("### 📅 Tandai Hari Absen dari Dorm")
    st.caption("Pilih anggota, klik tanggal mulai & selesai di kalender, lalu isi alasannya (dinas, liburan, dll).")

    if "away_form_nonce" not in st.session_state:
        st.session_state["away_form_nonce"] = 0
    away_nonce = st.session_state["away_form_nonce"]

    with st.form(f"add_away_form_{away_nonce}", clear_on_submit=True):
        c1, c2 = st.columns([1, 2])
        with c1:
            away_member = st.selectbox("Siapa yang pergi?", members, key=f"away_member_{away_nonce}")
        with c2:
            away_reason = st.text_input(
                "Alasan", placeholder="misal: dinas kantor / liburan keluarga",
                key=f"away_reason_{away_nonce}",
            )

        date_range = st.date_input(
            "Pilih tanggal pergi (klik tanggal mulai lalu tanggal selesai di kalender)",
            value=(date.today(), date.today()),
            key=f"away_dates_{away_nonce}",
        )

        add_away = st.form_submit_button("➕ Tambah Catatan Absen")
        if add_away:
            if isinstance(date_range, tuple) and len(date_range) == 2:
                start_d, end_d = date_range
            else:
                start_d = end_d = date_range
            new_row = pd.DataFrame([{
                "Member": away_member, "Start": pd.Timestamp(start_d),
                "End": pd.Timestamp(end_d), "Reason": away_reason
            }])
            away_df = pd.concat([away_df, new_row], ignore_index=True)
            save_away(away_df)
            st.session_state["away_form_nonce"] += 1
            st.success(f"{away_member} tercatat absen {start_d} → {end_d} ({away_reason})")
            st.rerun()

    st.markdown("#### 🗂️ Riwayat Hari Absen")
    if away_df.empty:
        st.info("Belum ada catatan absen.")
    else:
        display_df = away_df.copy()
        display_df["Start"] = pd.to_datetime(display_df["Start"]).dt.date
        display_df["End"] = pd.to_datetime(display_df["End"]).dt.date
        edited_away = st.data_editor(
            display_df,
            num_rows="dynamic",
            use_container_width=True,
            key="away_editor",
        )
        if st.button("💾 Simpan perubahan absen", key="save_away_btn"):
            fixed = edited_away.copy()
            fixed["Start"] = pd.to_datetime(fixed["Start"])
            fixed["End"] = pd.to_datetime(fixed["End"])
            save_away(fixed)
            away_df = fixed
            st.success("Tersimpan!")

# ----------------------------------------------------------------------
# TAB 3 — SUMMARY & SPLIT
# ----------------------------------------------------------------------
with tab3:
    st.markdown("### 📊 Ringkasan & Pembagian Biaya")

    months2 = month_options()
    sel_month2 = st.selectbox(
        "Pilih bulan untuk dihitung",
        months2,
        index=months2.index(current_month_default) if current_month_default in months2 else 0,
        key="summary_month_select",
    )

    m_expenses = expenses_df[expenses_df["Month"] == sel_month2]
    total_expense = m_expenses["Amount"].sum() if not m_expenses.empty else 0.0
    m_start, m_end = month_bounds(sel_month2)
    total_days = days_in_month(sel_month2)

    st.markdown("#### 💵 Total pengeluaran per kategori")
    if m_expenses.empty:
        st.info("Belum ada pengeluaran bulan ini.")
    else:
        cat_summary = m_expenses.groupby("Category")["Amount"].sum().reset_index()
        st.dataframe(
            cat_summary,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Amount": st.column_config.NumberColumn("Amount (₩)", format="₩ %,d"),
            },
        )

    st.markdown(
        f"<div class='cute-card'>💰 <b>Total semua pengeluaran bulan {sel_month2}: "
        f"₩ {total_expense:,.0f}</b></div>",
        unsafe_allow_html=True,
    )

    # Compute away days per member for this month
    away_days_map = {m: 0 for m in members}
    if not away_df.empty:
        for _, row in away_df.iterrows():
            mem = row["Member"]
            if mem not in away_days_map:
                continue
            a_start = pd.to_datetime(row["Start"]).date()
            a_end = pd.to_datetime(row["End"]).date()
            days = overlap_days(a_start, a_end, m_start, m_end)
            away_days_map[mem] += days

    # clamp away days to total days in month
    for m in away_days_map:
        away_days_map[m] = min(away_days_map[m], total_days)

    presence = {m: total_days - away_days_map[m] for m in members}
    total_presence = sum(presence.values())

    if total_presence == 0:
        shares = {m: total_expense / len(members) for m in members}
    else:
        shares = {m: total_expense * presence[m] / total_presence for m in members}

    st.markdown("#### 🧍 Hari absen & pembagian per anggota")
    cols = st.columns(len(members)) if members else []
    for col, m in zip(cols, members):
        with col:
            st.markdown(
                f"""<div class='member-card'>
                        <div class='member-name'>{m}</div>
                        <div class='small-note'>🧳 absen {away_days_map[m]} hari / hadir {presence[m]} hari</div>
                        <div class='member-amount'>₩ {shares[m]:,.0f}</div>
                    </div>""",
                unsafe_allow_html=True,
            )

    st.markdown("")
    with st.expander("ℹ️ Bagaimana cara hitungnya?"):
        st.markdown(
            f"""
- Bulan **{sel_month2}** punya **{total_days} hari**.
- Setiap anggota dihitung "hari hadir" = total hari − hari absen di bulan itu.
- Total biaya dibagi proporsional sesuai hari hadir masing-masing, jadi yang absen lebih lama otomatis bayar lebih kecil, dan sisanya rata terbagi ke yang lain — total yang terkumpul tetap pas sama total pengeluaran.
            """
        )

    detail_df = pd.DataFrame({
        "Anggota": members,
        "Hari Absen": [away_days_map[m] for m in members],
        "Hari Hadir": [presence[m] for m in members],
        "Harus Bayar (₩)": [round(shares[m]) for m in members],
    })
    st.markdown("#### 📋 Tabel detail")
    st.dataframe(
        detail_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Harus Bayar (₩)": st.column_config.NumberColumn("Harus Bayar (₩)", format="₩ %,d"),
        },
    )
