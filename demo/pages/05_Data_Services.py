"""Data & Services (PIC: Anggota 3, endpoint oleh Anggota 5). Desain mengikuti mockup 4_Data_Services."""
import datetime
import json
import os

import pandas as pd
import requests
import streamlit as st

from citydata import db, ui

ui.setup("Data & Services")
ui.page_header("Data dan Layanan", "Unduh data untuk dibuka di QGIS.")

st.markdown(
    """
<style>
.c15-tab {width:100%; border-collapse:collapse;}
.c15-tab th {text-align:left; color:#205B47; font-size:.85rem; padding:.9rem .6rem; background:#EEF4EA;}
.c15-tab th:first-child {border-radius:14px 0 0 14px; padding-left:1.2rem;}
.c15-tab th:last-child {border-radius:0 14px 14px 0;}
.c15-tab td {padding:.85rem .6rem; border-bottom:1px solid #EEF2EC; color:#5E6F66; font-size:.92rem;}
.c15-tab td:first-child {padding-left:1.2rem;}
.c15-tab tr:last-child td {border-bottom:none;}
.c15-ds {display:flex; align-items:center; gap:.8rem;}
.c15-ds b {display:block; color:#1B2B24; font-size:1rem;}
.c15-ds span {font-size:.8rem;}
.c15-num {font-weight:700; color:#1B2B24 !important;}
.c15-bdg {display:inline-block; border-radius:999px; padding:.18rem .7rem; font-size:.75rem; font-weight:700;
  margin-right:.3rem;}
.c15-bdg.on {background:#E3EDDB; color:#205B47;}
.c15-bdg.off {background:#F1F1EE; color:#8A938E;}
.c15-langkah {display:flex; gap:.8rem; align-items:center; margin:.65rem 0; font-weight:700; color:#1B2B24;}
.c15-langkah i {font-style:normal; width:28px; height:28px; border-radius:50%; background:#205B47; color:#fff;
  display:inline-flex; align-items:center; justify-content:center; font-size:.85rem; flex:none;}
.c15-status {border-radius:18px; padding:1rem 1.2rem; margin-top:.8rem;}
.c15-status b:before {content:"●"; margin-right:.5rem;}
.c15-status.on {background:#EEF4EA;} .c15-status.on b {color:#205B47;} .c15-status.on b:before {color:#4C8C5E;}
.c15-status.off {background:#F6F4EE;} .c15-status.off b {color:#7A6A3A;} .c15-status.off b:before {color:#D9A93A;}
.c15-status p {margin:.3rem 0 0 0; color:#5E6F66; font-size:.86rem;}
.c15-tab th, .c15-tab td {border-left:none !important; border-right:none !important; border-top:none !important;}
.c15-tab tr {border:none !important;}
[class*="st-key-c15unduh"] [data-baseweb="tag"] {background:#205B47 !important; border-radius:999px !important;}
[class*="st-key-c15unduh"] [data-baseweb="tag"] span {color:#fff !important;}
[class*="st-key-c15unduh"] [data-baseweb="tag"] svg {fill:#CBD8C6 !important;}
.c15-hero {background:linear-gradient(135deg,#143F31 0%,#205B47 60%,#2E7A60 100%); border-radius:28px;
  padding:1.8rem 2rem; margin-top:1.4rem; color:#E3EDDB; position:relative; overflow:hidden;}
.c15-hero .top {display:flex; justify-content:space-between; align-items:center;}
.c15-hero .pill {background:#2E7A60; color:#fff; border-radius:999px; padding:.25rem .9rem; font-size:.78rem; font-weight:600;}
.c15-hero .yr {font-weight:600; font-size:.85rem;}
.c15-hero h2 {color:#fff !important; font-size:2.2rem; font-weight:700; margin:.9rem 0 .5rem 0; padding:0;}
.c15-hero p {margin:.1rem 0; color:#E3EDDB; font-size:.9rem;}
.c15-hero .ik {display:flex; gap:.5rem; justify-content:flex-end; margin-top:-1.4rem;}
.st-key-dl_csv button {background:#205B47 !important; color:#fff !important; border:none !important; font-weight:700;}
.st-key-dl_geo button {background:#fff !important; color:#205B47 !important; border:1.5px solid #205B47 !important; font-weight:700;}
</style>
""",
    unsafe_allow_html=True,
)

BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
URUT = list(db.KATEGORI) + ["batas_kecamatan"]


def bulan_tahun(teks):
    t = str(teks or "").strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            d = datetime.datetime.strptime(t[:19], fmt)
            return f"{BULAN[d.month - 1]} {d.year}"
        except ValueError:
            continue
    return t or "-"


@st.cache_data(ttl=600, show_spinner=False)
def ambil_meta():
    return db.metadata()


@st.cache_data(ttl=60, show_spinner=False)
def cek_layanan(url):
    try:
        return requests.get(url, timeout=3).ok
    except Exception:  # noqa: BLE001
        return False


try:
    meta = ambil_meta()
except Exception as e:  # noqa: BLE001
    st.error(f"Koneksi database gagal: {e}")
    st.stop()

meta = meta.set_index("dataset").reindex([d for d in URUT if d in set(meta["dataset"])]).reset_index()
kiri, kanan = st.columns([2.05, 1], gap="large")

# ---------------- Katalog ----------------
with kiri:
    baris = []
    for r in meta.itertuples():
        poligon = r.dataset == "batas_kecamatan"
        ikon = ui.icon("batas", 40, bg="#A3BC91") if poligon else ui.icon(r.dataset, 40)
        nama = "Batas kecamatan" if poligon else ui.LABEL.get(r.dataset, r.dataset)
        fitur = getattr(r, "jumlah_fitur", None)
        tgl = getattr(r, "tanggal_ekstraksi", None) or getattr(r, "tahun_data", "")
        bdg = "GeoPackage"
        lis = str(getattr(r, "lisensi", "") or "-").replace(" 1.0", "")
        baris.append(
            f'<tr><td><div class="c15-ds">{ikon}<div><b>{ui.esc(nama)}</b>'
            f'<span>{"Poligon" if poligon else "Titik"}</span></div></div></td>'
            f'<td class="c15-num">{ui.angka(fitur) if str(fitur).isdigit() else ui.esc(fitur or "-")}</td>'
            f"<td>{ui.esc(bulan_tahun(tgl))}</td><td>{ui.esc(lis)}</td><td>{bdg}</td></tr>"
        )
    st.markdown(
        '<div class="c15-card" style="padding:.8rem"><table class="c15-tab"><tr><th>Dataset</th><th>Fitur</th>'
        f'<th>Diperbarui</th><th>Lisensi</th><th>Layanan</th></tr>{"".join(baris)}</table></div>',
        unsafe_allow_html=True,
    )
    st.caption("Versi publik menggunakan data GeoPackage tanpa koneksi WMS atau WFS.")
    with st.expander(f"Detail metadata ({len(meta)} dataset, {meta.shape[1]} elemen)"):
        st.dataframe(meta, hide_index=True, width="stretch")
    st.markdown(
        '<div class="c15-card" style="margin-top:1rem"><h4 style="margin:0 0 .4rem 0;color:#205B47">Atribusi dan lisensi</h4>'
        '<p class="c15-muted" style="margin:0">Data © OpenStreetMap contributors, tersedia di bawah lisensi ODbL 1.0 '
        '(<a href="https://www.openstreetmap.org/copyright" target="_blank">openstreetmap.org/copyright</a>).<br>'
        "Data turunan wajib mencantumkan atribusi yang sama.</p></div>",
        unsafe_allow_html=True,
    )

# ---------------- Unduh dan QGIS ----------------
with kanan:
    with st.container(border=True, key="c15unduh"):
        st.markdown("#### Unduh hasil filter")
        cats = st.multiselect("Kategori", list(db.KATEGORI), default=list(db.KATEGORI), format_func=ui.LABEL.get)
        kec_list = ["Semua kecamatan"] + sorted(db.get_boundaries()["nama"].tolist())
        kec = st.selectbox("Kecamatan", kec_list)
        g = db.list_facilities(cats, None if kec == "Semua kecamatan" else kec) if cats else None
        n = 0 if g is None else len(g)
        st.markdown(f'<p class="c15-muted">{ui.angka(n)} fasilitas sesuai filter.</p>', unsafe_allow_html=True)
        if n:
            flat = pd.DataFrame(g.drop(columns="geometry")).assign(
                lon=g.geometry.x.round(6), lat=g.geometry.y.round(6),
                atribusi="© OpenStreetMap contributors, ODbL 1.0")
            geo = json.loads(g.to_json())
            geo["attribution"] = "© OpenStreetMap contributors"
            geo["license"] = "https://opendatacommons.org/licenses/odbl/1-0/"
            st.download_button("Unduh CSV", flat.to_csv(index=False).encode("utf-8"), "city15_fasilitas.csv",
                               "text/csv", width="stretch", key="dl_csv")
            st.download_button("Unduh GeoJSON", json.dumps(geo, ensure_ascii=False).encode("utf-8"),
                               "city15_fasilitas.geojson", "application/geo+json", width="stretch",
                               key="dl_geo")
        st.markdown('<p class="c15-muted">Koordinat dalam EPSG:4326.</p>', unsafe_allow_html=True)

    st.download_button("Unduh GeoPackage lengkap", (db.ROOT / "city15.gpkg").read_bytes(), "city15.gpkg")
ikon_hero = "".join(ui.icon(k, 34) for k in db.KATEGORI)
st.markdown(
    '<div class="c15-hero"><div class="top"><span class="pill">Mini Geoportal city15</span>'
    f'<span class="yr">{datetime.date.today().year}</span></div>'
    "<h2>Kelompok 1</h2><p>Mata Kuliah Infrastruktur Informasi Geospasial</p>"
    f'<p>Departemen Teknik Geomatika, ITS Surabaya</p><div class="ik">{ikon_hero}</div></div>',
    unsafe_allow_html=True,
)

st.caption(ui.ATTR)
ui.footer()
