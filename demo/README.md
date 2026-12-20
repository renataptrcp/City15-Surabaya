# City15 — Add Your Business
Adaptasi proyek kelompok https://github.com/triyadijasmine3-ship-it/city15
Data © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright). Basis data turunan city15.gpkg juga tersedia di bawah ODbL 1.0.

Unggah folder demo ke root repo. Gunakan demo/app.py pada Python 3.12. Pastikan demo/city15.gpkg ada. Tanpa Secrets, SQLite di direktori sementara hanya untuk simulasi. Pengajuan tidak otomatis mengubah peta atau skor.

## Penyimpanan tetap dengan Supabase
1. Buat proyek Supabase. Buka SQL Editor, salin isi demo/setup.sql dan klik Run satu kali pada proyek baru.
2. Di Connect pilih Session pooler, salin URI PostgreSQL, ganti placeholder password dengan sandi database yang sudah di-URL-encode. Sebaiknya gunakan role khusus yang hanya memiliki USAGE pada schema moderasi, INSERT pada kolom input dan SELECT(kode) pada moderasi.usulan.
3. Di Streamlit Community Cloud buka aplikasi, Manage app > Settings > Secrets. Tambahkan baris berikut dengan URI asli. Jangan unggah sandi ke GitHub.
CITY15_DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/postgres"
4. Simpan, reboot aplikasi, ajukan satu usaha uji lalu periksa di Supabase SQL Editor dengan SELECT * FROM moderasi.usulan ORDER BY waktu DESC;
5. Pengelola memeriksa usulan secara manual. Publikasi ke peta memerlukan pembaruan GeoPackage. Untuk penggunaan luas tambahkan proteksi spam. Versi ini tidak menjalankan GeoServer atau PostGIS lokal.
