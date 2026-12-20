"""Beranda City15 (PIC: Anggota 3). Desain mengikuti mockup 1_Beranda; angka diambil dari GeoPackage."""
import base64
import pathlib

import streamlit as st

from citydata import db, ui

ui.setup("Beranda")
ASET = pathlib.Path(__file__).parent / "assets"

st.markdown(
    """
<style>
.c15-hero {background:linear-gradient(135deg,#143F31 0%,#205B47 60%,#2E7A60 100%); border-radius:30px;
  padding:2.6rem 2.6rem 2.2rem 2.6rem; color:#fff; position:relative; overflow:hidden;}
.c15-hero:after {content:""; position:absolute; left:-60px; bottom:-90px; width:260px; height:260px;
  border-radius:50%; background:rgba(255,255,255,.04);}
.c15-pill {display:inline-block; background:#fff; color:#205B47; font-weight:700; font-size:.8rem;
  border-radius:999px; padding:.35rem 1rem;}
.c15-judul {color:#fff; font-size:2.65rem; line-height:1.15; font-weight:800; margin:.9rem 0 1rem 0; letter-spacing:-.01em;}
.c15-judul span {color:#C9E3B5;}
.c15-hero p {color:#E6F0E2; font-size:1.08rem; line-height:1.6; max-width:34rem;}
.c15-btns {display:flex; gap:1rem; margin:1.6rem 0 1.4rem 0; flex-wrap:wrap;}
.c15-btn {display:inline-block; padding:.85rem 2.4rem; border-radius:999px; font-weight:700;
  text-decoration:none !important;}
.c15-btn.putih {background:#fff; color:#205B47 !important;}
.c15-btn.garis {border:1.5px solid rgba(255,255,255,.55); color:#fff !important; background:rgba(255,255,255,.06);}
.c15-cek {display:flex; gap:.5rem 1.2rem; flex-wrap:wrap; font-size:.84rem; font-weight:600; color:#E6F0E2;}
.c15-cek span:before {content:"✓"; display:inline-flex; width:18px; height:18px; border-radius:50%;
  background:rgba(255,255,255,.16); align-items:center; justify-content:center; font-size:.7rem; margin-right:.45rem;}
.c15-note {color:#BFD6C3; font-size:.8rem; margin-top:1.4rem;}
.c15-ilus img {width:100%; height:auto; display:block;}
.c15-ilus small {display:block; color:#BFD6C3; font-size:.72rem; text-align:right; margin-top:.3rem;}
.c15-stats {display:grid; grid-template-columns:repeat(4,1fr); background:#fff; border:1px solid #E1E9DD;
  border-radius:24px; margin:1.6rem 0 2.4rem 0; padding:1.3rem 0;}
.c15-stats div {text-align:center; border-right:1px solid #E1E9DD;}
.c15-stats div:last-child {border-right:none;}
.c15-stats b {display:block; font-size:2rem; color:#205B47; font-weight:800;}
.c15-stats span {color:#5E6F66; font-size:.9rem;}
.c15-fitur {background:#fff; border:1px solid #E1E9DD; border-radius:24px; padding:1.6rem; height:100%;}
.c15-fitur .bx {width:64px; height:64px; border-radius:18px; background:#E3EDDB; display:flex;
  align-items:center; justify-content:center; margin-bottom:1.3rem;}
.c15-fitur h4 {margin:0 0 .6rem 0; font-size:1.15rem;}
.c15-fitur p {color:#5E6F66; margin:0; line-height:1.55;}
.c15-step {text-align:center;}
.c15-step .no {width:62px; height:62px; border-radius:50%; background:#205B47; color:#fff; font-weight:800;
  font-size:1.5rem; display:flex; align-items:center; justify-content:center; margin:0 auto .9rem auto;}
.c15-step b {display:block; font-size:1.05rem; color:#1B2B24;}
.c15-step span {color:#5E6F66; font-size:.9rem;}
.c15-cta {background:linear-gradient(135deg,#143F31,#2E7A60); border-radius:28px; padding:2rem 2.6rem;
  display:flex; justify-content:space-between; align-items:center; gap:1rem; flex-wrap:wrap; margin-top:2.4rem;}
.c15-cta h3 {color:#fff; margin:0; font-size:1.7rem;}
.c15-cta p {color:#D6E6D5; margin:.3rem 0 0 0;}
@media (max-width: 800px) {.c15-stats {grid-template-columns:repeat(2,1fr);} .c15-judul {font-size:2.2rem;}}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(ttl=3600, show_spinner=False)
def contoh_nyata():
    """Skor dan apotek terdekat yang benar-benar dihitung dari database untuk satu titik di Gubeng."""
    batas = db.get_boundaries()
    baris = batas[batas["nama"].str.lower() == "gubeng"]
    if baris.empty:
        baris = batas.head(1)
    kec = str(baris["nama"].iloc[0])
    titik = baris.geometry.iloc[0].representative_point()
    hasil = db.radius(titik.x, titik.y, 1000, list(db.KATEGORI))
    tersedia = int(hasil["kategori"].nunique()) if len(hasil) else 0
    skor = round(100 * tersedia / 6)
    dekat = db.nearest(titik.x, titik.y, ["kesehatan"], 30)
    apotek = dekat[dekat["jenis"] == "pharmacy"] if len(dekat) else dekat
    if len(apotek):
        judul, jarak = "Apotek terdekat", float(apotek["jarak_m"].iloc[0])
    elif len(dekat):
        judul, jarak = "Fasilitas kesehatan terdekat", float(dekat["jarak_m"].iloc[0])
    else:
        judul, jarak = "Fasilitas kesehatan terdekat", None
    return {"kec": kec, "skor": skor, "tersedia": tersedia, "judul": judul, "jarak": jarak,
            "n_kec": int(len(batas))}


def label_skor(skor):
    return "Sangat lengkap" if skor >= 83 else "Cukup lengkap" if skor >= 50 else "Kurang lengkap" if skor > 0 else "Belum ada"


try:
    c = contoh_nyata()
except Exception as e:  # noqa: BLE001
    st.error(f"Database belum terhubung atau belum diisi: {e}")
    st.stop()

svg = (ASET / "hero_map.svg").read_text(encoding="utf-8")
isi = {
    "{{SKOR}}": str(c["skor"]),
    "{{LABEL}}": label_skor(c["skor"]),
    "{{KAT}}": f"{c['tersedia']} dari 6 kategori",
    "{{LOKASI}}": f"Radius 1000 m di {c['kec']}",
    "{{DEKAT_JUDUL}}": c["judul"],
    "{{DEKAT}}": f"{c['jarak']:.0f} m dari titikmu" if c["jarak"] is not None else "tidak ditemukan",
    "{{DASH}}": f"{226.2 * c['skor'] / 100:.1f}",
    "{{RADIUS}}": "1000",
}
for k, v in isi.items():
    svg = svg.replace(k, ui.esc(v))
gambar = base64.b64encode(svg.encode("utf-8")).decode()

kiri_hero = (
    '<span class="c15-pill">Mini geoportal Kota Surabaya</span>'
    '<div class="c15-judul">Semua yang kamu<br><span>butuhkan, lebih dekat.</span></div>'
    "<p>Cek kelengkapan fasilitas di sekitar tempat tinggalmu, bandingkan dua lokasi, "
    "dan temukan usaha lokal yang lebih dekat.</p>"
    '<div class="c15-btns"><a class="c15-btn putih" href="City15_Analysis" target="_self">Cek lokasiku</a>'
    '<a class="c15-btn garis" href="Explore" target="_self">Jelajahi peta</a></div>'
    '<div class="c15-cek"><span>Data OpenStreetMap</span><span>Tanpa login</span>'
    "<span>Unduh CSV dan GeoJSON</span></div>"
    '<div class="c15-note">Radius memakai jarak lurus, bukan waktu tempuh aktual.</div>'
)
kanan_hero = (
    f'<div class="c15-ilus"><img alt="Ilustrasi radius City15" src="data:image/svg+xml;base64,{gambar}">'
    f"<small>Ilustrasi. Skor dan jarak dihitung dari data asli untuk satu titik di {ui.esc(c['kec'])}.</small></div>"
)
st.markdown(
    f'<div class="c15-hero"><div style="display:grid;grid-template-columns:1.05fr 1fr;gap:1.6rem;'
    f'align-items:center;">{"<div>" + kiri_hero + "</div>"}{kanan_hero}</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="c15-stats"><div><b>{c["n_kec"]}</b><span>kecamatan</span></div>'
    '<div><b>6</b><span>kategori kebutuhan</span></div>'
    '<div><b>500–2000 m</b><span>pilihan radius</span></div>'
    '<div><b>0–100</b><span>skor kelengkapan</span></div></div>',
    unsafe_allow_html=True,
)

st.markdown('<div class="c15-sec">Kenapa City15?</div><div class="c15-sub">Kedekatan fasilitas membuat jalan kaki '
            "jadi pilihan yang masuk akal.</div>", unsafe_allow_html=True)
fitur = [
    ("rekreasi", "Kota yang nyaman dijalani", "Lihat apa saja yang bisa dicapai dalam radius dekat dari rumahmu."),
    ("kuliner", "Dukung usaha lokal", "Temukan warung, apotek, dan toko di sekitarmu sebelum yang jauh."),
    ("pendidikan", "Data terbuka", "Unduh CSV dan GeoJSON, lalu buka di QGIS."),
]
for col, (k, judul, teks) in zip(st.columns(3), fitur):
    col.markdown(f'<div class="c15-fitur"><div class="bx">{ui.icon(k, 34)}</div><h4>{judul}</h4><p>{teks}</p></div>',
                 unsafe_allow_html=True)

st.markdown('<br><div class="c15-sec">Cara pakai</div><div class="c15-sub">Tiga langkah, tidak perlu daftar.</div>',
            unsafe_allow_html=True)
langkah = [
    ("Klik satu titik di peta", "Pilih lokasimu di wilayah Surabaya."),
    ("Atur radius pencarian", "Mulai 1000 m, ubah sesuai kebutuhan."),
    ("Baca skor dan bandingkan", "Adu dua lokasi dengan radius yang sama."),
]
for i, (col, (judul, teks)) in enumerate(zip(st.columns(3), langkah), start=1):
    col.markdown(f'<div class="c15-step"><div class="no">{i}</div><b>{judul}</b><span>{teks}</span></div>',
                 unsafe_allow_html=True)

st.markdown(
    '<div class="c15-cta"><div><h3>Mulai cek lokasimu sekarang</h3><p>Gratis, langsung dari browser.</p></div>'
    '<a class="c15-btn putih" href="City15_Analysis" target="_self">Cek lokasiku</a></div>',
    unsafe_allow_html=True,
)
st.markdown('<div style="height:1.4rem"></div>', unsafe_allow_html=True)
st.info("**Cara baca skor:** City15 Score = kategori tersedia ÷ 6 × 100 dalam radius lurus. Skor ini buatan "
        "kelompok dan tidak mengukur keamanan, harga, kualitas, atau waktu jalan aktual.")
ui.footer()
