CREATE SCHEMA IF NOT EXISTS moderasi;
CREATE TABLE IF NOT EXISTS moderasi.usulan (
 kode text PRIMARY KEY, nama varchar(150) NOT NULL, kategori varchar(32) NOT NULL,
 jam varchar(120), deskripsi varchar(800), lat double precision NOT NULL,
 lon double precision NOT NULL, status text NOT NULL DEFAULT 'menunggu',
 waktu timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON SCHEMA moderasi FROM PUBLIC;
REVOKE ALL ON moderasi.usulan FROM PUBLIC;
