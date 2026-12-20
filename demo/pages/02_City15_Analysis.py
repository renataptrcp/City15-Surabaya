"""
pages/02_City15_Analysis.py
Pemilik: Anggota 4 (Fitur analisis)

Klik titik di peta, pilih radius, lihat jumlah fasilitas per kategori,
fasilitas terdekat, City15 Score, dan bandingkan dua lokasi (A/B).
Semua data dibaca lewat citydata/db.py (kontrak Anggota 2).
"""
from __future__ import annotations

import html
import json

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from citydata import db, ui

# ------------------------------------------------------------------
# Konstanta
# ------------------------------------------------------------------
KATEGORI = ["kuliner", "belanja", "kesehatan", "pendidikan", "rekreasi", "transportasi"]
LABEL = ui.LABEL  # label dan warna kategori ikut tema bersama (citydata/ui.py)
WARNA = ui.COL
WARNA_TITIK = {"A": "#205B47", "B": "#B5651D"}
PILIHAN_RADIUS = [500, 1000, 1500, 2000]
PUSAT_SURABAYA = [-7.2756, 112.7426]
MAKS_MARKER = 600  # batas tampilan marker per titik agar peta tetap ringan

ATRIBUSI = "Data © OpenStreetMap contributors, lisensi ODbL 1.0"

# ------------------------------------------------------------------
# Tampilan
# ------------------------------------------------------------------
ui.setup("City15 Analysis")

st.markdown(
    """
    <style>
        .c15-kartu {background:#F6F8F4; border:1px solid #A3BC91; border-radius:14px;
                padding:14px 18px; margin-bottom:10px;}
    .c15-skor {font-size:2.4rem; font-weight:700; color:#205B47; line-height:1.1;}
    .c15-label {font-size:0.85rem; color:#4A5D52;}
    .c15-badge {display:inline-block; padding:2px 10px; border-radius:999px;
                background:#205B47; color:white; font-size:0.8rem;}
    .c15-catatan {font-size:0.82rem; color:#5B6B61;}
    </style>
    """,
    unsafe_allow_html=True,
)

ui.page_header(
    "City15 Analysis",
    "Klik titik di peta untuk melihat fasilitas sehari-hari di sekitarnya dan bandingkan dua lokasi.",
)

# ------------------------------------------------------------------
# State
# ------------------------------------------------------------------
ss = st.session_state
ss.setdefault("c15_titik", {"A": None, "B": None})  # {"A": (lon, lat)}
ss.setdefault("c15_aktif", "A")  # dipakai sebagai key radio A/B
ss.setdefault("c15_aktif_berikut", None)  # perubahan yang menunggu run berikutnya
ss.setdefault("c15_klik_terakhir", None)
ss.setdefault("c15_pesan", None)

# Terapkan perubahan titik aktif sebelum widget radio dibuat
if ss.c15_aktif_berikut:
    ss.c15_aktif = ss.c15_aktif_berikut
    ss.c15_aktif_berikut = None


# ------------------------------------------------------------------
# Cache data (hasil query sama untuk input sama)
# ------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner=False)
def ambil_batas_geojson() -> str:
    return db.get_boundaries().to_json()


@st.cache_data(ttl=600, show_spinner=False)
def ambil_radius(lon: float, lat: float, r: int):
    return db.radius(lon, lat, r, KATEGORI)


@st.cache_data(ttl=600, show_spinner=False)
def ambil_terdekat(lon: float, lat: float, cats: tuple, limit: int):
    return db.nearest(lon, lat, list(cats), limit)


@st.cache_data(ttl=600, show_spinner=False)
def cek_wilayah(lon: float, lat: float) -> bool:
    return db.is_in_study_area(lon, lat)


def hitung_skor(gdf) -> tuple[float, int]:
    """City15 Score = 100 x kategori unik tersedia / 6. Penyebut selalu 6."""
    tersedia = int(gdf["kategori"].nunique()) if len(gdf) else 0
    return round(100 * tersedia / 6, 1), tersedia


def label_skor(skor: float) -> str:
    if skor >= 83:
        return "Sangat lengkap"
    if skor >= 50:
        return "Cukup lengkap"
    if skor > 0:
        return "Kurang lengkap"
    return "Belum ada fasilitas"


def ringkasan_kategori(gdf) -> pd.DataFrame:
    """Jumlah per kategori, kategori kosong tetap tampil dengan nilai 0."""
    jumlah = gdf.groupby("kategori").size() if len(gdf) else pd.Series(dtype=int)
    return pd.DataFrame(
        {
            "Kategori": [LABEL[k] for k in KATEGORI],
            "Jumlah": [int(jumlah.get(k, 0)) for k in KATEGORI],
            "Tersedia": ["Ya" if jumlah.get(k, 0) > 0 else "Tidak" for k in KATEGORI],
        }
    )


def fmt_koord(t) -> str:
    return f"{t[1]:.5f}, {t[0]:.5f}"


# ------------------------------------------------------------------
# Kontrol
# ------------------------------------------------------------------
try:
    batas_json = ambil_batas_geojson()
except Exception as e:  # koneksi DB gagal
    st.error(
        "Tidak bisa terhubung ke database. Cek file .env dan pastikan "
        "PostgreSQL berjalan, lalu muat ulang halaman."
    )
    st.caption(f"Detail teknis: {type(e).__name__}")
    st.stop()

k1, k2, k3, k4 = st.columns([1.2, 1.6, 1.2, 1])
with k1:
    r_m = st.selectbox(
        "Radius",
        PILIHAN_RADIUS,
        index=PILIHAN_RADIUS.index(1000),
        format_func=lambda v: f"{v} m",
        key="c15_radius",
    )
def _saat_banding_berubah():
    # Begitu mode banding dinyalakan dan A sudah ada, klik berikutnya mengisi B
    if ss.c15_banding and ss.c15_titik["A"] is not None:
        ss.c15_aktif = "B"
    if not ss.c15_banding:
        ss.c15_titik["B"] = None
        ss.c15_aktif = "A"


with k2:
    mode_banding = st.toggle(
        "Bandingkan dua lokasi (A/B)", key="c15_banding", on_change=_saat_banding_berubah
    )
with k3:
    if mode_banding:
        st.radio(
            "Klik peta untuk mengatur",
            ["A", "B"],
            horizontal=True,
            key="c15_aktif",
            format_func=lambda v: f"Titik {v}",
        )
    else:
        st.markdown("&nbsp;", unsafe_allow_html=True)
with k4:
    st.markdown("&nbsp;", unsafe_allow_html=True)
    if st.button("Hapus titik", width="stretch"):
        ss.c15_titik = {"A": None, "B": None}
        ss.c15_pesan = None
        ss.c15_aktif_berikut = "A"
        st.rerun()

aktif = ss.c15_aktif if mode_banding else "A"

titik_aktif = {k: v for k, v in ss.c15_titik.items() if v is not None}

# Hasil query untuk tiap titik yang sudah diatur
hasil = {}
for nama_titik, (lon, lat) in titik_aktif.items():
    hasil[nama_titik] = ambil_radius(lon, lat, int(r_m))

# ------------------------------------------------------------------
# Peta
# ------------------------------------------------------------------
# Peta berpusat di titik yang dipilih, zoom menyesuaikan radius
if titik_aktif:
    lons = [t[0] for t in titik_aktif.values()]
    lats = [t[1] for t in titik_aktif.values()]
    pusat = [sum(lats) / len(lats), sum(lons) / len(lons)]
    if len(titik_aktif) == 2:
        zoom = 12
    else:
        zoom = {500: 15, 1000: 14, 1500: 14, 2000: 13}.get(int(r_m), 14)
else:
    pusat, zoom = PUSAT_SURABAYA, 12
m = folium.Map(location=pusat, zoom_start=zoom, tiles=None, control_scale=True)
folium.TileLayer(
    "OpenStreetMap",
    name="Peta dasar",
    attr="© OpenStreetMap contributors",
    opacity=0.75,
).add_to(m)

folium.GeoJson(
    json.loads(batas_json),
    name="Batas kecamatan",
    style_function=lambda _: {"color": "#205B47", "weight": 1.2, "fillOpacity": 0.03},
    tooltip=folium.GeoJsonTooltip(fields=["nama"], aliases=["Kecamatan"]),
).add_to(m)

for nama_titik, (lon, lat) in titik_aktif.items():
    warna = WARNA_TITIK[nama_titik]
    folium.Circle(
        [lat, lon],
        radius=int(r_m),
        color=warna,
        weight=2,
        fill=True,
        fill_opacity=0.08,
    ).add_to(m)
    folium.Marker(
        [lat, lon],
        tooltip=f"Titik {nama_titik}",
        icon=folium.DivIcon(
            html=(
                f'<div style="background:{warna};color:white;border-radius:50%;'
                f"width:26px;height:26px;line-height:26px;text-align:center;"
                f'font-weight:700;border:2px solid white;">{nama_titik}</div>'
            ),
            icon_size=(26, 26),
            icon_anchor=(13, 13),
        ),
    ).add_to(m)

    gdf = hasil[nama_titik]
    grup = folium.FeatureGroup(name=f"Fasilitas titik {nama_titik}")
    for _, row in gdf.head(MAKS_MARKER).iterrows():
        popup = (
            f"<b>{html.escape(str(row['nama']))}</b><br>"
            f"{html.escape(LABEL.get(row['kategori'], row['kategori']))} · "
            f"{html.escape(ui.jenis_id(row['jenis']))}<br>"
            f"Jarak lurus: {row['jarak_m']:.0f} m<br>"
            f"<span style='color:#777'>Sumber: {html.escape(str(row['sumber']))}</span>"
        )
        folium.CircleMarker(
            [row.geometry.y, row.geometry.x],
            radius=4,
            color=WARNA.get(row["kategori"], "#333"),
            fill=True,
            fill_opacity=0.9,
            weight=1,
            popup=folium.Popup(popup, max_width=260),
        ).add_to(grup)
    grup.add_to(m)

legenda = "".join(
    f'<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
    f'background:{WARNA[k]};margin-right:6px;"></span>{LABEL[k]}</div>'
    for k in KATEGORI
)
m.get_root().html.add_child(
    folium.Element(
        '<div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:white;'
        "padding:8px 12px;border-radius:10px;border:1px solid #A3BC91;font-size:12px;"
        f'font-family:sans-serif;">{legenda}</div>'
    )
)
folium.LayerControl(collapsed=True).add_to(m)

if not titik_aktif:
    st.info("Klik satu titik di dalam batas Kota Surabaya untuk memulai analisis.")
elif mode_banding and len(titik_aktif) < 2:
    st.info(f"Sekarang klik peta untuk mengatur Titik {aktif}.")

out = st_folium(
    m,
    key="c15_peta_analisis",
    height=540,
    use_container_width=True,
    returned_objects=["last_clicked"],
)

# Tangani klik baru (cek dulu agar tidak terjadi rerun berulang)
klik = (out or {}).get("last_clicked")
if klik:
    tanda = (round(klik["lng"], 6), round(klik["lat"], 6))
    if tanda != ss.c15_klik_terakhir:
        ss.c15_klik_terakhir = tanda
        lon, lat = tanda
        if cek_wilayah(lon, lat):
            ss.c15_titik[aktif] = (lon, lat)
            ss.c15_pesan = None
            if mode_banding and aktif == "A" and ss.c15_titik["B"] is None:
                ss.c15_aktif_berikut = "B"
        else:
            ss.c15_pesan = (
                "Titik berada di luar wilayah studi (Kota Surabaya). "
                "Pilih titik di dalam batas kecamatan."
            )
        st.rerun()

if ss.c15_pesan:
    st.warning(ss.c15_pesan)

if titik_aktif:
    if any(len(hasil[k]) > MAKS_MARKER for k in hasil):
        st.caption(
            f"Peta menampilkan maksimal {MAKS_MARKER} titik per lokasi agar tetap ringan. "
            "Angka di bawah tetap dihitung dari seluruh hasil query."
        )

# ------------------------------------------------------------------
# Hasil per titik
# ------------------------------------------------------------------
def panel_hasil(nama_titik: str):
    lon, lat = ss.c15_titik[nama_titik]
    gdf = hasil[nama_titik]
    skor, tersedia = hitung_skor(gdf)

    st.markdown(
        f'<div class="c15-kartu"><span class="c15-badge">Titik {nama_titik}</span>'
        f'<div class="c15-skor">{skor:.1f}<span style="font-size:1rem;">/100</span></div>'
        f'<div class="c15-label">City15 Score · {label_skor(skor)} · '
        f"{tersedia} dari 6 kategori dalam radius {r_m} m</div>"
        f'<div class="c15-label">Koordinat: {fmt_koord((lon, lat))} · '
        f"Total fasilitas: {len(gdf)}</div></div>",
        unsafe_allow_html=True,
    )

    st.markdown("**Jumlah per kategori**")
    st.dataframe(ringkasan_kategori(gdf), hide_index=True, width="stretch")

    st.markdown("**Fasilitas terdekat**")
    pilih = st.multiselect(
        "Kategori",
        KATEGORI,
        default=KATEGORI,
        format_func=lambda k: LABEL[k],
        key=f"c15_terdekat_kat_{nama_titik}",
    )
    if pilih:
        dekat = ambil_terdekat(lon, lat, tuple(pilih), 5)
        if len(dekat):
            tabel = pd.DataFrame(
                {
                    "Nama": dekat["nama"],
                    "Kategori": dekat["kategori"].map(LABEL),
                    "Jenis": dekat["jenis"].map(ui.jenis_id),
                    "Jarak (m)": dekat["jarak_m"].round(0).astype(int),
                }
            )
            st.dataframe(tabel, hide_index=True, width="stretch")
        else:
            st.caption("Tidak ada fasilitas untuk kategori yang dipilih.")
    else:
        st.caption("Pilih minimal satu kategori.")


if titik_aktif:
    st.divider()
    if mode_banding and len(titik_aktif) == 2:
        kiri, kanan = st.columns(2)
        with kiri:
            panel_hasil("A")
        with kanan:
            panel_hasil("B")

        # Tabel perbandingan
        st.markdown("#### Perbandingan A dan B")
        ra = ringkasan_kategori(hasil["A"])
        rb = ringkasan_kategori(hasil["B"])
        skor_a, _ = hitung_skor(hasil["A"])
        skor_b, _ = hitung_skor(hasil["B"])
        baris = [
            [k, str(a), str(b), f"{a - b:+d}"]
            for k, a, b in zip(ra["Kategori"], ra["Jumlah"], rb["Jumlah"])
        ]
        baris.append(
            ["City15 Score", f"{skor_a:.1f}", f"{skor_b:.1f}", f"{skor_a - skor_b:+.1f}"]
        )
        banding = pd.DataFrame(
            baris, columns=["Kategori", "Titik A", "Titik B", "Selisih (A - B)"]
        )
        st.dataframe(banding, hide_index=True, width="stretch")
        st.caption(
            f"Kedua titik memakai radius {r_m} m dan enam kategori yang sama. "
            "Perbandingan ini hanya soal ketersediaan fasilitas, bukan kualitas "
            "lokasi, harga, atau keamanan."
        )
    else:
        nama = "A" if "A" in titik_aktif else list(titik_aktif)[0]
        panel_hasil(nama)

    # ------------------------------------------------------------------
    # Unduhan hasil aktual
    # ------------------------------------------------------------------
    st.markdown("#### Unduh hasil")
    gabung = []
    for nama_titik, gdf in hasil.items():
        g = gdf.copy()
        g.insert(0, "lokasi", nama_titik)
        g["radius_m"] = int(r_m)
        g["jarak_m"] = g["jarak_m"].round(1)
        gabung.append(g)
    unduh = pd.concat(gabung, ignore_index=True) if gabung else None

    if unduh is not None and len(unduh):
        csv_df = pd.DataFrame(unduh.drop(columns="geometry"))
        csv_df["lon"] = unduh.geometry.x.round(6)
        csv_df["lat"] = unduh.geometry.y.round(6)
        csv_teks = f"# {ATRIBUSI}\n" + csv_df.to_csv(index=False)

        geo = json.loads(unduh.to_json())
        geo["attribution"] = ATRIBUSI
        geo["license"] = "https://opendatacommons.org/licenses/odbl/1-0/"

        u1, u2 = st.columns(2)
        with u1:
            st.download_button(
                "Unduh CSV",
                csv_teks.encode("utf-8"),
                file_name=f"city15_analisis_{int(r_m)}m.csv",
                mime="text/csv",
                width="stretch",
            )
        with u2:
            st.download_button(
                "Unduh GeoJSON",
                json.dumps(geo, ensure_ascii=False).encode("utf-8"),
                file_name=f"city15_analisis_{int(r_m)}m.geojson",
                mime="application/geo+json",
                width="stretch",
            )
        st.caption(
            f"Berisi {len(unduh)} baris fasilitas (EPSG:4326). Kolom 'lokasi' "
            "menandai titik A atau B."
        )
    else:
        st.caption("Belum ada fasilitas dalam radius ini, jadi tidak ada file untuk diunduh.")

# ------------------------------------------------------------------
# Catatan metode
# ------------------------------------------------------------------
with st.expander("Cara membaca hasil dan keterbatasan"):
    st.markdown(
        f"""
- **City15 Score** = 100 × jumlah kategori yang tersedia ÷ 6. Contoh: 4 dari 6
  kategori ada, skornya 66,7. Penyebut selalu 6.
- **Radius adalah jarak lurus**, bukan waktu tempuh atau jarak jalan kaki
  sebenarnya.
- **Efek batas:** fasilitas di luar Kota Surabaya belum ikut dihitung, jadi skor
  titik di dekat batas kota bisa lebih rendah dari kenyataan.
- **Kelengkapan data** mengikuti kondisi pemetaan OpenStreetMap saat snapshot.
  Fasilitas yang belum dipetakan tidak muncul.
- Skor ini buatan kelompok dan tidak mengukur keamanan, harga, atau kualitas
  fasilitas.
"""
    )
st.markdown(f'<p class="c15-catatan">{ATRIBUSI}</p>', unsafe_allow_html=True)
