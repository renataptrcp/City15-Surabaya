import streamlit as st
import requests,sqlite3,os,tempfile,uuid,time
from citydata import db,ui
ui.setup("Add Your Business")
ui.page_header("Add Your Business","Ajukan lokasi usaha di Kota Surabaya untuk ditinjau pengelola City15.")
PUSAT=(-7.2575,112.7521)
url=os.getenv("CITY15_DATABASE_URL")
if not url:
    try:
        url=st.secrets.get("CITY15_DATABASE_URL")
    except FileNotFoundError:
        url=None
if not url:
    st.warning("Mode demo. Pengajuan hanya tersimpan sementara di server dan dapat hilang saat aplikasi dimulai ulang. Gunakan data contoh.")
st.caption("Masukkan informasi usaha yang boleh dipublikasikan. Hindari data pribadi.")
@st.cache_resource
def temporary_db():
    return tempfile.mkdtemp(prefix="city15-")+"/usulan.sqlite"
def save(row):
    if url:
        import psycopg
        with psycopg.connect(url,connect_timeout=8,sslmode="require") as c:
            c.execute("INSERT INTO moderasi.usulan (kode,nama,kategori,jam,deskripsi,lat,lon) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (kode) DO NOTHING",row)
    else:
        with sqlite3.connect(temporary_db()) as c:
            c.execute("CREATE TABLE IF NOT EXISTS usulan(kode TEXT PRIMARY KEY,nama TEXT,kategori TEXT,jam TEXT,deskripsi TEXT,lat REAL,lon REAL,status TEXT DEFAULT 'menunggu',waktu TEXT DEFAULT CURRENT_TIMESTAMP)")
            c.execute("INSERT OR IGNORE INTO usulan(kode,nama,kategori,jam,deskripsi,lat,lon) VALUES(?,?,?,?,?,?,?)",row)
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

# ---------------- Formulir pengajuan (baru di revisi) ----------------
st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
with st.container(border=True, key="c15form"):
    st.markdown("#### Formulir pengajuan")
    st.markdown('<p class="c15-muted" style="margin:-.4rem 0 .8rem 0">Usahamu belum ada di peta? '
                "Ajukan lokasinya secara gratis.</p>", unsafe_allow_html=True)
    kol_data, kol_lokasi = st.columns(2, gap="large")

    with kol_data:
        nama = st.text_input("Nama usaha", placeholder="Contoh: Warung Bu Ani", max_chars=150,key="aj_nama")
        kat_aj = st.selectbox("Kategori", list(db.KATEGORI), format_func=lambda k: ui.LABEL.get(k, k), key="aj_kat")
        jam = st.text_input("Jam operasional (opsional)", placeholder="Contoh: 08.00 - 21.00", max_chars=120,key="aj_jam")
        desk = st.text_input("Deskripsi singkat (opsional)", placeholder="Contoh: makanan rumahan", max_chars=800,key="aj_desk")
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
            st.caption("Pencarian mengirim alamat usaha ke OpenStreetMap Nominatim.")
            if st.button("Cari alamat", key="aj_cari") and alamat.strip():
                st.session_state.pop("aj_titik",None)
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
        if mode=="Koordinat":
            titik=(round(lat_in,6),round(lon_in,6)) if st.session_state.get("aj_titik")== (round(lat_in,6),round(lon_in,6)) else None
        elif mode=="Alamat":
            if st.session_state.get("aj_cari"):
                st.session_state["alamat_ok"]=alamat.strip()
            titik=st.session_state.get("aj_titik") if alamat.strip()==st.session_state.get("alamat_ok") else None
        else:
            titik=st.session_state.get("aj_titik")
        if titik:
            st.caption(f"Lokasi terpilih • {titik[0]:.6f}, {titik[1]:.6f}")
        else:
            st.caption("Pilih lokasi sebelum mengajukan usaha.")
    data=(nama.strip(),kat_aj,jam.strip(),desk.strip(),titik)
    if st.session_state.get("previous")!=data:
        st.session_state.update(previous=data,code=uuid.uuid4().hex,sent=False)
    if st.button("Ajukan usaha" if url else "Simpan pengajuan demo",type="primary",key="aj_kirim",width="stretch"):
        if not nama.strip():
            st.error("Nama usaha wajib diisi.")
        elif not titik:
            st.error("Pilih lokasi usaha terlebih dahulu.")
        elif not db.is_in_study_area(titik[1],titik[0]):
            st.error("Lokasi berada di luar Kota Surabaya.")
        elif not st.session_state.sent:
            try:
                save((st.session_state.code,*data[:4],*titik))
            except Exception:
                st.error("Pengajuan belum tersimpan. Silakan coba kembali atau hubungi pengelola.")
            else:
                st.session_state.sent=True
    if st.session_state.sent:
        st.success(("Pengajuan diterima dan menunggu verifikasi." if url else "Contoh tersimpan sementara. Status menunggu verifikasi.")+" Kode "+st.session_state.code[:10])
ui.footer()
