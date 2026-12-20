"""Explore Map (PIC: Anggota 3). Desain mengikuti mockup 2_Explore_Map; data dari citydata.db."""
import html

import folium
import streamlit as st
from folium.plugins import FastMarkerCluster
from streamlit_folium import st_folium

from citydata import db, ui

ui.setup("Explore Map")

st.markdown(
    """
<style>
[class*="st-key-kr_"] {background:#EEF4EA; border:1px solid #E1E9DD !important; border-radius:16px !important;
  padding:.45rem .8rem .55rem .8rem !important; gap:0 !important;}
[class*="st-key-kr_"] [data-testid="stHorizontalBlock"] {align-items:center;}
[class*="st-key-kr_"] [data-testid="stMarkdownContainer"] {margin-bottom:0 !important;}
[class*="st-key-kr_"] [data-testid="stCheckbox"] label {margin-bottom:0;}
[class*="st-key-kr_"] [data-testid="stCheckbox"] {display:flex; justify-content:flex-end; align-items:center;}
.st-key-c15kat {gap:.5rem !important;}
.c15-katrow {display:flex; align-items:center; gap:.55rem; font-weight:700; color:#1B2B24; font-size:.9rem; white-space:nowrap;}
[data-testid="stColumn"]:first-child .c15-h1 {font-size:1.9rem;}
.c15-katrow .n {margin-left:auto; color:#205B47; font-weight:700;}
.c15-tampil {background:linear-gradient(135deg,#143F31,#2E7A60); color:#fff; border-radius:20px;
  padding:1rem 1.2rem; margin:.6rem 0 .5rem 0;}
.c15-tampil small {color:#CFE2CF; font-weight:600;}
.c15-tampil b {display:block; font-size:1.35rem; font-weight:800; line-height:1.25; white-space:nowrap;}
.c15-hasil {background:#fff; border:1px solid #E1E9DD; border-radius:22px; padding:1.1rem 1.2rem;}
.c15-hasil h4 {margin:0; font-size:1.05rem; line-height:1.3;}
.c15-item {display:flex; gap:.8rem; align-items:center; padding:.7rem 0; border-bottom:1px solid #EEF2EC;}
.c15-item:last-child {border-bottom:none;}
.c15-item b {display:block; color:#1B2B24; font-size:.95rem;}
.c15-item span {color:#5E6F66; font-size:.82rem;}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(ttl=600, show_spinner=False)
def ambil_batas():
    return db.get_boundaries()


@st.cache_data(ttl=300, show_spinner=False)
def ambil_fasilitas(kec, cari):
    return db.list_facilities(list(db.KATEGORI), kec, cari)


try:
    batas = ambil_batas()
except Exception as e:  # noqa: BLE001
    st.error(f"Koneksi database gagal: {e}")
    st.stop()

kiri, kanan = st.columns([1, 2.9], gap="large")

with kiri:
    ui.page_header("Jelajahi peta", "Saring fasilitas sesuai kebutuhanmu.")
    cari = st.text_input("Cari nama tempat", placeholder="Cari nama tempat", label_visibility="collapsed")
    kec_pilih = st.selectbox("Kecamatan", ["Semua kecamatan"] + sorted(batas["nama"].tolist()))
    kec = None if kec_pilih == "Semua kecamatan" else kec_pilih
    semua = ambil_fasilitas(kec, cari.strip())
    jumlah = semua.groupby("kategori").size() if len(semua) else {}

    st.markdown('<p style="font-weight:600;font-size:.9rem;margin:.4rem 0 .3rem 0;">Kategori</p>',
                unsafe_allow_html=True)
    dipilih = []
    with st.container(key="c15kat"):
        for k in list(db.KATEGORI):
            with st.container(border=True, key=f"kr_{k}"):
                a, b = st.columns([6, 1], vertical_alignment="center")
                a.markdown(
                    f'<div class="c15-katrow">{ui.icon(k, 30)}{ui.LABEL[k]}'
                    f'<span class="n">{ui.angka(jumlah.get(k, 0))}</span></div>',
                    unsafe_allow_html=True,
                )
                if b.checkbox(ui.LABEL[k], value=True, key=f"kat_{k}", label_visibility="collapsed"):
                    dipilih.append(k)

    g = semua[semua["kategori"].isin(dipilih)] if len(semua) else semua
    st.markdown(
        f'<div class="c15-tampil"><small>Menampilkan</small><b>{ui.angka(len(g))} dari {ui.angka(len(semua))}</b>'
        "<small>fasilitas</small></div>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="c15-muted">Titik yang berdekatan digabung menjadi lingkaran berangka. '
                "Perbesar peta untuk melihat titik satu per satu.</div>", unsafe_allow_html=True)

with kanan:
    peta, daftar = st.columns([2.1, 1], gap="medium")
    with peta:
        if kec:
            b0 = batas[batas["nama"] == kec].total_bounds
            pusat, zoom = [(b0[1] + b0[3]) / 2, (b0[0] + b0[2]) / 2], 14
        else:
            pusat, zoom = [-7.2756, 112.7426], 12
        m = folium.Map(location=pusat, zoom_start=zoom, tiles=None, control_scale=True)
        folium.TileLayer("OpenStreetMap", attr="© OpenStreetMap contributors", opacity=0.75).add_to(m)
        folium.GeoJson(
            batas.to_json(),
            style_function=lambda f: {
                "color": "#205B47",
                "weight": 2.2 if kec and f["properties"]["nama"] == kec else 1,
                "fillOpacity": 0.06 if kec and f["properties"]["nama"] == kec else 0.02,
            },
            tooltip=folium.GeoJsonTooltip(fields=["nama"], aliases=["Kecamatan"]),
        ).add_to(m)
        titik = [
            [r.geometry.y, r.geometry.x, ui.COL[r.kategori],
             f"<b>{html.escape(str(r.nama))}</b><br>{ui.LABEL.get(r.kategori)} · "
             f"{html.escape(ui.jenis_id(r.jenis))}<br><small>Sumber: {html.escape(str(r.sumber))}</small>"]
            for r in g.itertuples()
        ]
        gambar_titik = """function (row) {
            var m = L.circleMarker(new L.LatLng(row[0], row[1]),
                {radius: 6, color: '#fff', weight: 1.5, fillColor: row[2], fillOpacity: 0.95});
            m.bindPopup(row[3], {maxWidth: 260});
            return m;
        }"""
        if titik:
            FastMarkerCluster(titik, callback=gambar_titik, options={"maxClusterRadius": 45}).add_to(m)
        legenda = "".join(
            f'<span style="display:inline-flex;align-items:center;gap:4px;margin-right:10px;">'
            f'<span style="width:9px;height:9px;border-radius:50%;background:{ui.COL[k]};display:inline-block"></span>'
            f"{ui.LABEL[k]}</span>"
            for k in list(db.KATEGORI)
        )
        m.get_root().html.add_child(folium.Element(
            '<div style="position:absolute;left:12px;bottom:22px;z-index:9999;background:#fff;border-radius:14px;'
            'padding:8px 12px;font:12px Poppins,Segoe UI,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.12);'
            f'max-width:280px;"><b style="color:#205B47">Legenda</b><br>{legenda}</div>'
        ))
        st_folium(m, height=640, use_container_width=True, returned_objects=[], key="peta_explore")

    with daftar:
        wilayah = kec or "Surabaya"
        item = "".join(
            f'<div class="c15-item">{ui.icon(r.kategori, 34)}<div><b>{ui.esc(r.nama)}</b>'
            f"<span>{ui.esc(ui.jenis_id(r.jenis))}</span></div></div>"
            for r in g.head(6).itertuples()
        ) or '<p class="c15-muted">Tidak ada fasilitas yang cocok dengan filter.</p>'
        st.markdown(
            f'<div class="c15-hasil"><h4>Hasil di {ui.esc(wilayah)}</h4>'
            f'<div class="c15-muted" style="margin:.2rem 0 .4rem 0;">6 teratas dari {ui.angka(len(g))} hasil, urut abjad</div>'
            f"{item}</div>",
            unsafe_allow_html=True,
        )

st.caption(ui.ATTR)
ui.footer()
