"""Tema bersama City15 mengikuti mockup Anggota 3 (Lia): menu atas, warna, ikon, kartu.

Semua halaman cukup memanggil ui.setup("<Nama menu>") di baris awal.
"""
import html
import pathlib

import streamlit as st

ASET = pathlib.Path(__file__).resolve().parent.parent / "assets"

LABEL = {
    "kuliner": "Kuliner",
    "belanja": "Belanja",
    "kesehatan": "Kesehatan",
    "pendidikan": "Pendidikan",
    "rekreasi": "Rekreasi",
    "transportasi": "Transportasi",
}
# Warna kategori persis dari mockup UI City15
COL = {
    "kuliner": "#E0803A",
    "belanja": "#D9A93A",
    "kesehatan": "#D95B5B",
    "pendidikan": "#4F73B5",
    "rekreasi": "#4C8C5E",
    "transportasi": "#8A63B0",
}
# Path ikon garis (24x24) dari mockup
ICON_PATH = {
    "kuliner": "M8 4v6M6 4v4a2 2 0 004 0V4M8 10v10M16 4c-2 2-2 6 0 8v8",
    "belanja": "M6 8h12l-1 12H7zM9 8a3 3 0 016 0",
    "kesehatan": "M12 6v12M6 12h12",
    "pendidikan": "M3 9l9-4 9 4-9 4zM7 11v4c3 2 7 2 10 0v-4",
    "rekreasi": "M12 20v-6M12 3a6 6 0 100 11 6 6 0 000-11",
    "transportasi": "M6 5h12a1 1 0 011 1v10H5V6a1 1 0 011-1zM5 11h14M8 19v-3M16 19v-3",
    "batas": "M12 4l8 15H4z",
    "pin": "M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11zM12 12a2 2 0 100-4 2 2 0 000 4z",
    "chart": "M6 18V10M12 18V6M18 18v-5",
}
# Nama jenis OSM dalam bahasa Indonesia (sisanya dirapikan otomatis)
JENIS = {
    "restaurant": "Restoran", "cafe": "Kafe", "fast_food": "Makanan cepat saji",
    "food_court": "Pujasera", "deli": "Toko makanan", "convenience": "Minimarket",
    "supermarket": "Supermarket", "marketplace": "Pasar", "hospital": "Rumah sakit",
    "clinic": "Klinik", "pharmacy": "Apotek", "doctors": "Praktik dokter",
    "laboratory": "Laboratorium", "school": "Sekolah", "university": "Universitas",
    "college": "Perguruan tinggi", "kindergarten": "TK", "park": "Taman",
    "playground": "Taman bermain", "garden": "Taman", "stadium": "Stadion", "swimming_pool": "Kolam renang",
    "fitness_centre": "Pusat kebugaran", "dentist": "Dokter gigi", "bakery": "Toko roti", "sports_centre": "Pusat olahraga", "pitch": "Lapangan",
    "museum": "Museum", "bus_stop": "Halte bus", "bus_station": "Terminal bus",
    "platform": "Peron", "station": "Stasiun", "stop_position": "Titik henti",
}
ATTR = "Data © OpenStreetMap contributors (ODbL). Radius = jarak lurus, bukan waktu tempuh. OSM bisa tidak lengkap."

MENU = [
    ("Beranda", "app.py"),
    ("Explore Map", "pages/01_Explore.py"),
    ("City15 Analysis", "pages/02_City15_Analysis.py"),
    ("Area Profile", "pages/03_Area_Profile.py"),
    ("Add Your Business", "pages/04_Add_Business.py"),
    ("Data & Services", "pages/05_Data_Services.py"),
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap');
html, body, .stApp,
.stApp :is(div, span, p, b, strong, em, small, a, label, li, h1, h2, h3, h4, h5, input, button, textarea, th, td)
  :not([data-testid="stIconMaterial"]):not(pre, pre *, code, code *) {
  font-family: 'Poppins', 'Segoe UI', Arial, sans-serif !important;
}
/* sembunyikan sidebar bawaan, navigasi pindah ke atas */
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"], [data-testid="stSidebarNav"], [data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"] {display:none !important;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 1.2rem; max-width: 1280px;}
h1, h2, h3, h4 {color:#1B2B24; letter-spacing:-.01em;}

/* menu atas */
.st-key-c15nav {background:#fff; border-radius:18px; padding:.55rem 1rem;
  box-shadow:0 6px 18px rgba(32,91,71,.08); margin-bottom:1.2rem;}
.st-key-c15nav [data-testid="stHorizontalBlock"] {align-items:center;}
.st-key-c15nav [data-testid="stMarkdownContainer"] {margin-bottom:0 !important;}
.st-key-c15nav [data-testid="stPageLink"] a {justify-content:center; border-radius:999px;
  padding:.42rem .6rem;}
.st-key-c15nav [data-testid="stPageLink"] a p {font-weight:600; color:#1B2B24; font-size:.92rem; white-space:nowrap;}
.st-key-c15nav [data-testid="stPageLink"] a:hover {background:#EEF4EA;}
.c15-logo {display:flex; align-items:center; gap:.6rem;}
.c15-logo b {font-size:1.4rem; color:#205B47; font-weight:700; line-height:1.05; letter-spacing:-.01em;}
.c15-logo small {display:block; font-size:.7rem; color:#5E6F66;}
.c15-nav-on {background:#205B47; color:#fff; border-radius:999px; text-align:center;
  padding:.48rem .6rem; font-weight:700; font-size:.92rem; white-space:nowrap;}
.c15-kota {background:#EEF4EA; color:#205B47; border-radius:999px; padding:.42rem .9rem;
  font-weight:700; font-size:.85rem; text-align:center; white-space:nowrap;}
.c15-kota:before {content:"●"; color:#4C8C5E; margin-right:.45rem; font-size:.7rem;}

/* kartu dan elemen umum */
.c15-card {background:#fff; border:1px solid #E1E9DD; border-radius:20px; padding:1.2rem 1.4rem;
  box-shadow:0 6px 18px rgba(32,91,71,.06); height:100%;}
.c15-h1 {font-size:2.3rem; font-weight:800; color:#1B2B24; margin:.2rem 0 .1rem 0; line-height:1.15;}
.c15-sub {color:#5E6F66; font-size:1.02rem; margin:0 0 1rem 0;}
.c15-sec {font-size:2rem; font-weight:800; color:#1B2B24; margin:0; line-height:1.2;}
.c15-ic {display:inline-flex; align-items:center; justify-content:center; border-radius:50%;
  flex:none;}
.c15-muted {color:#5E6F66; font-size:.88rem;}
.c15-footer {display:flex; justify-content:space-between; color:#5E6F66; font-size:.82rem;
  margin-top:2.2rem; padding-top:1rem; border-top:1px solid #E1E9DD; flex-wrap:wrap; gap:.5rem;}
div[data-testid="stDownloadButton"] button, div[data-testid="stButton"] button {border-radius:999px;}
/* layar laptop sempit: menu lebih ringkas */
@media (max-width: 1360px) {
  .st-key-c15nav [data-testid="stPageLink"] a p, .c15-nav-on {font-size:.8rem;}
  .st-key-c15nav [data-testid="stPageLink"] a, .c15-nav-on {padding:.42rem .35rem;}
  .c15-logo small {display:none;}
  .c15-logo b {font-size:1.25rem;}
  .c15-kota {font-size:.74rem; padding:.38rem .6rem;}
}
@media (max-width: 1100px) { .c15-kota {display:none;} }
</style>
"""


def icon(kind: str, size: int = 36, bg: str | None = None, fg: str = "#fff") -> str:
    """Lingkaran berwarna dengan ikon garis putih (HTML)."""
    warna = bg or COL.get(kind, "#205B47")
    path = ICON_PATH.get(kind, ICON_PATH["pin"])
    s = int(size * 0.55)
    return (
        f'<span class="c15-ic" style="width:{size}px;height:{size}px;background:{warna};">'
        f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{fg}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg></span>'
    )


def angka(n) -> str:
    """Format angka Indonesia: 5754 -> 5.754"""
    return f"{int(n):,}".replace(",", ".")


def jenis_id(jenis) -> str:
    j = str(jenis or "")
    return JENIS.get(j, j.replace("_", " ").capitalize() or "-")


def esc(teks) -> str:
    return html.escape(str(teks))


def _navbar(aktif: str):
    with st.container(key="c15nav"):
        cols = st.columns([2.1, 1, 1.25, 1.45, 1.25, 1.9, 1.45, 1.4], vertical_alignment="center", gap="small")
        cols[0].markdown(
            '<div class="c15-logo">'
            '<svg width="44" height="44" viewBox="0 0 64 64" role="img" aria-label="Logo City15">'
            '<circle cx="32" cy="32" r="25" fill="none" stroke="#205B47" stroke-width="6"/>'
            '<path d="M32 32L32 14A18 18 0 0 1 50 32Z" fill="#A3BC91"/>'
            '<circle cx="32" cy="32" r="5" fill="#205B47"/></svg>'
            '<div><b>city15</b><small>Everything closer to you</small></div></div>',
            unsafe_allow_html=True,
        )
        for col, (nama, path) in zip(cols[1:7], MENU):
            with col:
                if nama == aktif:
                    st.markdown(f'<div class="c15-nav-on">{esc(nama)}</div>', unsafe_allow_html=True)
                else:
                    st.page_link(path, label=nama)
        cols[7].markdown('<div class="c15-kota">Kota Surabaya</div>', unsafe_allow_html=True)


def setup(title: str):
    """Panggil sekali di baris awal setiap halaman. title = nama menu yang aktif."""
    ikon = ASET / "favicon.png"
    st.set_page_config(page_title=f"City15 | {title}", page_icon=str(ikon) if ikon.exists() else "📍", layout="wide",
                       initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    _navbar(title)


def page_header(judul: str, sub: str = ""):
    st.markdown(
        f'<div class="c15-h1">{esc(judul)}</div>' + (f'<div class="c15-sub">{esc(sub)}</div>' if sub else ""),
        unsafe_allow_html=True,
    )


def footer():
    st.markdown(
        '<div class="c15-footer"><span>© OpenStreetMap contributors, lisensi ODbL.</span>'
        "<span>Mini Geoportal City15, Teknik Geomatika ITS</span></div>",
        unsafe_allow_html=True,
    )
