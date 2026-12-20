"""Area Profile (PIC: Anggota 3). Desain mengikuti revisi area_profile_revisi; data dari area_profile()."""
import csv
import datetime
import math
from pathlib import Path

import requests
import streamlit as st

from citydata import db, ui

ui.setup("Area Profile")

FILE_PENGAJUAN = Path(__file__).resolve().parent.parent / "data" / "pengajuan_usaha.csv"
PUSAT = (-7.2575, 112.7521)  # pusat Kota Surabaya

st.markdown(
    """
<style>
.c15-met {display:flex; align-items:center; gap:1rem;}
.c15-met small {display:block; color:#5E6F66; font-weight:600; font-size:.88rem;}
.c15-met b {display:block; color:#205B47; font-size:2rem; font-weight:800; line-height:1.15;}
.c15-head {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; flex-wrap:wrap;}
.c15-lg2 {display:flex; gap:.9rem; flex-wrap:wrap; font-size:.72rem; font-weight:500; color:#5E6F66; padding-bottom:.4rem;}
.c15-lg2 span {display:inline-flex; align-items:center; gap:.35rem;}
.c15-lg2 i {width:9px; height:9px; border-radius:50%; display:inline-block;}
.c15-bar {margin:.9rem 0;}
.c15-bar .nm {font-weight:700; color:#1B2B24; font-size:.88rem; margin-bottom:.25rem;}
.c15-bar .trk {display:flex; align-items:center; gap:.6rem;}
.c15-bar .seg {display:flex; height:20px; min-width:6px; border-radius:10px; overflow:hidden;}
.c15-bar .seg div {height:100%;}
.c15-bar .tt {font-weight:700; color:#1B2B24; font-size:.9rem;}
.c15-bar.on .nm {color:#205B47; text-decoration:underline;}
.c15-leg {display:grid; grid-template-columns:1fr auto auto; gap:.55rem 1rem; align-items:center; margin-top:1rem;}
.c15-leg .k {display:flex; align-items:center; gap:.55rem; font-weight:700; color:#1B2B24;}
.c15-leg .d {width:11px; height:11px; border-radius:50%; display:inline-block;}
.c15-leg .v {color:#5E6F66; text-align:right;}
.c15-leg .p {font-weight:700; color:#1B2B24; text-align:right;}
.c15-note {background:#F6F0E0; border:1px solid #E8DDB8; color:#7A6232; border-radius:14px; padding:.8rem 1rem;
  font-size:.85rem; font-weight:500; margin-top:.6rem;}
.st-key-c15form [role="radiogroup"] {background:#EEF4EA; border-radius:999px; padding:4px; gap:.2rem; width:100%;}
.st-key-c15form [role="radiogroup"] label {flex:1; justify-content:center; border-radius:999px; padding:.35rem .8rem;}
.st-key-c15form [role="radiogroup"] label:has(input:checked) {background:#205B47;}
.st-key-c15form [role="radiogroup"] label:has(input:checked) * {color:#fff !important;}
.st-key-c15form [role="radiogroup"] label > div:first-child {display:none;}
.st-key-aj_kirim button {background:#205B47 !important; color:#fff !important; border:none !important;
  border-radius:999px !important; font-weight:700; min-height:3rem;}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(ttl=600, show_spinner=False)
def ambil_profil():
    return db.area_profile()


@st.cache_data(ttl=3600, show_spinner=False)
def cari_alamat(teks):
    """Geocoding sederhana lewat Nominatim (OSM). Mengembalikan (lat, lon) atau None."""
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{teks}, Surabaya", "format": "json", "limit": 1, "countrycodes": "id"},
            headers={"User-Agent": "city15-geoportal/1.0 (Teknik Geomatika ITS)"},
            timeout=5,
        )
        hasil = r.json()
        if hasil:
            return float(hasil[0]["lat"]), float(hasil[0]["lon"])
    except Exception:  # noqa: BLE001
        pass
    return None


def di_surabaya(lat, lon):
    return -7.40 <= lat <= -7.12 and 112.55 <= lon <= 112.88


def simpan_pengajuan(rec):
    """Pakai db.simpan_pengajuan(**rec) kalau sudah dibuat; kalau belum, simpan ke CSV."""
    if hasattr(db, "simpan_pengajuan"):
        db.simpan_pengajuan(**rec)
        return
    FILE_PENGAJUAN.parent.mkdir(parents=True, exist_ok=True)
    baru = not FILE_PENGAJUAN.exists()
    with FILE_PENGAJUAN.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rec))
        if baru:
            w.writeheader()
        w.writerow(rec)


try:
    prof = ambil_profil()
except Exception as e:  # noqa: BLE001
    st.error(f"Koneksi database gagal: {e}")
    st.stop()

n_kec = prof["kecamatan"].nunique()
ui.page_header("Profil Wilayah", f"Sebaran fasilitas di {n_kec} kecamatan Kota Surabaya, per kategori.")

f1, f2, f3 = st.columns([1, 1, 2], vertical_alignment="center")
kec_pilih = f1.selectbox("Kecamatan", ["Semua kecamatan"] + sorted(prof["kecamatan"].unique()),
                         label_visibility="collapsed")
kat_pilih = f2.selectbox("Kategori", ["Semua kategori"] + list(db.KATEGORI), label_visibility="collapsed",
                         format_func=lambda k: ui.LABEL.get(k, k))
semua31 = f3.toggle("Tampilkan semua kecamatan di grafik", value=False)
cats = list(db.KATEGORI) if kat_pilih == "Semua kategori" else [kat_pilih]
kec = None if kec_pilih == "Semua kecamatan" else kec_pilih

data = prof[prof["kategori"].isin(cats)]
fokus = data[data["kecamatan"] == kec] if kec else data
total = int(fokus["jumlah"].sum())

per_kec = data.groupby("kecamatan")["jumlah"].sum().sort_values(ascending=False)
lengkap = (
    prof[prof["jumlah"] > 0].groupby("kecamatan")["kategori"].nunique().rename("n_kat").to_frame()
    .join(prof.groupby("kecamatan")["jumlah"].sum().rename("tot"))
    .sort_values(["n_kat", "tot"], ascending=False)
)
per_kat = fokus.groupby("kategori")["jumlah"].sum().reindex(list(db.KATEGORI), fill_value=0)

# Kartu ringkasan
c1, c2, c3 = st.columns(3)
c1.markdown(
    f'<div class="c15-card c15-met">{ui.icon("chart", 58, bg="#E3EDDB", fg="#205B47")}<div>'
    f'<small>Total fasilitas{" di " + ui.esc(kec) if kec else ""}</small><b>{ui.angka(total)}</b></div></div>',
    unsafe_allow_html=True,
)
if kec:
    urut = list(per_kec.index).index(kec) + 1
    c2.markdown(
        f'<div class="c15-card c15-met">{ui.icon("rekreasi", 58, bg="#E3EDDB", fg="#205B47")}<div>'
        f"<small>Peringkat jumlah fasilitas</small><b>#{urut} dari {n_kec}</b></div></div>",
        unsafe_allow_html=True,
    )
else:
    c2.markdown(
        f'<div class="c15-card c15-met">{ui.icon("rekreasi", 58, bg="#E3EDDB", fg="#205B47")}<div>'
        f'<small>Kecamatan terlengkap</small><b>{ui.esc(lengkap.index[0])}</b></div></div>',
        unsafe_allow_html=True,
    )
kat_top = per_kat.idxmax() if per_kat.sum() else None
c3.markdown(
    f'<div class="c15-card c15-met">{ui.icon(kat_top or "kuliner", 58)}<div>'
    f'<small>Kategori terbanyak</small><b>{ui.LABEL.get(kat_top, "-")}</b></div></div>',
    unsafe_allow_html=True,
)
st.markdown('<div style="height:1.2rem"></div>', unsafe_allow_html=True)

kiri, kanan = st.columns([1.9, 1], gap="medium")

# Grafik batang bertumpuk (nama di atas batang, legenda warna di header kartu)
with kiri:
    pilih = list(per_kec.index if semua31 else per_kec.index[:7])
    if kec and kec not in pilih:
        pilih.append(kec)
    maks = max(per_kec.max(), 1)
    baris = []
    for nm in pilih:
        seg = data[data["kecamatan"] == nm].set_index("kategori")["jumlah"].reindex(cats, fill_value=0)
        tot = int(seg.sum())
        lebar_total = 86 * tot / maks
        sg = "".join(
            f'<div title="{ui.LABEL[k]}: {int(v)}" style="background:{ui.COL[k]};width:{100 * v / tot:.2f}%"></div>'
            for k, v in seg.items() if v > 0
        )
        baris.append(
            f'<div class="c15-bar{" on" if nm == kec else ""}"><div class="nm">{ui.esc(nm)}</div>'
            f'<div class="trk"><div class="seg" style="width:{lebar_total:.2f}%">{sg}</div>'
            f'<span class="tt">{ui.angka(tot)}</span></div></div>'
        )
    judul_sub = "Semua kecamatan" if semua31 else "Tujuh kecamatan teratas"
    if kat_pilih != "Semua kategori":
        judul_sub += f", kategori {ui.LABEL[kat_pilih]}"
    leg_bar = "".join(f'<span><i style="background:{ui.COL[k]}"></i>{ui.LABEL[k]}</span>' for k in cats)
    st.markdown(
        f'<div class="c15-card"><div class="c15-head"><div><h4 style="margin:0">Fasilitas per kecamatan</h4>'
        f'<p class="c15-muted" style="margin:.1rem 0 .4rem 0">{judul_sub}</p></div>'
        f'<div class="c15-lg2">{leg_bar}</div></div>{"".join(baris)}</div>',
        unsafe_allow_html=True,
    )

# Donut komposisi kategori
with kanan:
    r, cx, cy, tebal = 80, 110, 110, 34
    keliling = 2 * math.pi * r
    busur, mulai = [], 0.0
    jumlah_kat = per_kat if kat_pilih == "Semua kategori" else per_kat[per_kat > 0]
    for k, v in jumlah_kat.items():
        if v <= 0 or total == 0:
            continue
        panjang = keliling * v / total
        busur.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ui.COL[k]}" stroke-width="{tebal}" '
            f'stroke-dasharray="{max(panjang - 3, 0.5):.2f} {keliling:.2f}" stroke-dashoffset="{-mulai:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>'
        )
        mulai += panjang
    donut = (
        f'<svg viewBox="0 0 220 220" width="220" height="220" style="display:block;margin:0 auto">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#EEF4EA" stroke-width="{tebal}"/>{"".join(busur)}'
        f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-size="28" font-weight="800" fill="#205B47" '
        f'font-family="Poppins,Segoe UI,sans-serif">{ui.angka(total)}</text>'
        f'<text x="{cx}" y="{cy + 28}" text-anchor="middle" font-size="12" fill="#5E6F66" '
        f'font-family="Poppins,Segoe UI,sans-serif">fasilitas</text></svg>'
    )
    leg = "".join(
        f'<div class="k"><span class="d" style="background:{ui.COL[k]}"></span>{ui.LABEL[k]}</div>'
        f'<div class="v">{ui.angka(v)}</div>'
        f'<div class="p">{f"{(100 * v / total if total else 0):.1f}".replace(".", ",")}%</div>'
        for k, v in jumlah_kat.items()
    )
    st.markdown(
        f'<div class="c15-card"><h4 style="margin:0">Komposisi kategori</h4>'
        f'<p class="c15-muted" style="margin:.1rem 0 .6rem 0">{ui.esc(kec) if kec else "Seluruh Kota Surabaya"}</p>'
        f'{donut}<div class="c15-leg">{leg}</div></div>',
        unsafe_allow_html=True,
    )

with st.expander("Tabel lengkap per kecamatan dan kategori"):
    tabel = prof.pivot(index="kecamatan", columns="kategori", values="jumlah").reindex(columns=list(db.KATEGORI))
    tabel.columns = [ui.LABEL[c] for c in tabel.columns]
    tabel["Total"] = tabel.sum(axis=1)
    st.dataframe(tabel.sort_values("Total", ascending=False), width="stretch")
    st.caption("Fasilitas dihitung per kecamatan berdasarkan perpotongan spasial. Titik tepat di garis batas bisa terhitung "
               "di dua kecamatan.")

st.caption(ui.ATTR)

# ---------------- Formulir pengajuan (baru di revisi) ----------------
st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
with st.container(border=True, key="c15form"):
    st.markdown("#### Formulir pengajuan")
    st.markdown('<p class="c15-muted" style="margin:-.4rem 0 .8rem 0">Usahamu belum ada di peta? '
                "Ajukan lokasinya secara gratis.</p>", unsafe_allow_html=True)
    kol_data, kol_lokasi = st.columns(2, gap="large")

    with kol_data:
        nama = st.text_input("Nama usaha", placeholder="Contoh: Warung Bu Ani", key="aj_nama")
        kat_aj = st.selectbox("Kategori", list(db.KATEGORI), format_func=lambda k: ui.LABEL.get(k, k), key="aj_kat")
        jam = st.text_input("Jam operasional (opsional)", placeholder="Contoh: 08.00 - 21.00", key="aj_jam")
        desk = st.text_input("Deskripsi singkat (opsional)", placeholder="Contoh: makanan rumahan", key="aj_desk")
        st.markdown('<div class="c15-note">Pengajuan akan diperiksa sebelum ditampilkan pada peta.</div>',
                    unsafe_allow_html=True)

    with kol_lokasi:
        st.markdown("**Lokasi usaha**")
        mode = st.radio("Cara memilih lokasi", ["Pilih di peta", "Alamat", "Koordinat"], horizontal=True,
                        label_visibility="collapsed", key="aj_mode")
        if mode == "Pilih di peta":
            try:
                import folium
                from streamlit_folium import st_folium
            except ImportError:
                st.info("Peta interaktif butuh paket tambahan: pip install folium streamlit-folium. "
                        "Sementara, pakai pilihan Alamat atau Koordinat.")
            else:
                titik_now = st.session_state.get("aj_titik")
                m = folium.Map(location=list(titik_now or PUSAT), zoom_start=16 if titik_now else 12,
                               tiles="OpenStreetMap")
                if titik_now:
                    folium.Marker(list(titik_now), icon=folium.Icon(color="red")).add_to(m)
                out = st_folium(m, height=300, use_container_width=True, returned_objects=["last_clicked"],
                                key="aj_peta")
                klik = (out or {}).get("last_clicked")
                if klik:
                    baru = (round(klik["lat"], 6), round(klik["lng"], 6))
                    if baru != st.session_state.get("aj_titik"):
                        st.session_state["aj_titik"] = baru
                        st.rerun()
                st.caption("Klik peta untuk menandai lokasi.")
        elif mode == "Alamat":
            alamat = st.text_input("Alamat", placeholder="Contoh: Jl. Raya ITS, Sukolilo", key="aj_alamat")
            if st.button("Cari alamat", key="aj_cari") and alamat.strip():
                hit = cari_alamat(alamat.strip())
                if hit:
                    st.session_state["aj_titik"] = hit
                else:
                    st.warning("Alamat tidak ditemukan. Coba lebih spesifik atau pakai pilihan Koordinat.")
        else:
            ka, kb = st.columns(2)
            lat_in = ka.number_input("Lintang (lat)", value=PUSAT[0], format="%.6f")
            lon_in = kb.number_input("Bujur (lon)", value=PUSAT[1], format="%.6f")
            if st.button("Pakai koordinat ini", key="aj_pakai"):
                st.session_state["aj_titik"] = (round(lat_in, 6), round(lon_in, 6))

        titik = st.session_state.get("aj_titik")
        if titik:
            st.markdown(f'<p class="c15-muted" style="margin:.4rem 0">Titik terpilih: '
                        f'{titik[0]:.4f}, {titik[1]:.4f}</p>', unsafe_allow_html=True)
        else:
            st.markdown('<p class="c15-muted" style="margin:.4rem 0">Belum ada titik yang dipilih.</p>',
                        unsafe_allow_html=True)

        if st.button("Ajukan usaha", width="stretch", key="aj_kirim"):
            if not nama.strip():
                st.error("Nama usaha wajib diisi.")
            elif not titik:
                st.error("Pilih lokasi usaha terlebih dahulu.")
            elif not di_surabaya(*titik):
                st.error("Titik berada di luar wilayah Kota Surabaya.")
            else:
                try:
                    simpan_pengajuan({
                        "waktu": datetime.datetime.now().isoformat(timespec="seconds"),
                        "nama": nama.strip(), "kategori": kat_aj, "jam_operasional": jam.strip(),
                        "deskripsi": desk.strip(), "lat": titik[0], "lon": titik[1], "status": "menunggu",
                    })
                    st.success("Terima kasih! Pengajuanmu sudah diterima dan akan diperiksa dulu.")
                except Exception as e:  # noqa: BLE001
                    st.error(f"Pengajuan gagal disimpan: {e}")

ui.footer()
