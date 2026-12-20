"""Process the seven raw CITY15 GeoJSONs into a validated GeoPackage and CSVs."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile

import geopandas as gpd
import pandas as pd
import pyogrio
from shapely import force_2d, make_valid
from shapely.geometry import MultiPolygon, shape
from shapely.ops import unary_union

from acquire_city15 import OFFICIAL_BY_KEY, RULES, normalize

ROOT = Path(__file__).resolve().parent.parent
BOUNDARY = 'batas_kecamatan'
NAMES = (BOUNDARY, *RULES)
CRS = 32749


def polygon_parts(geometry):
    if geometry.geom_type == 'Polygon':
        return [geometry]
    return [part for child in getattr(geometry, 'geoms', ()) for part in polygon_parts(child)]


def read_layer(path, name):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if data.get('type') != 'FeatureCollection':
        raise ValueError(f'{path} bukan FeatureCollection')
    report = Counter({key: 0 for key in ('geometri_kosong', 'invalid_awal', 'diperbaiki', 'geometri_dibuang',
                    'duplikat_osm_id', 'luar_batas', 'nama_kosong', 'duplikat_dekat_kandidat', 'invalid_akhir',
                    'konversi_ke_titik')})
    report['jumlah_awal'] = len(data['features'])
    rows, seen, geometry_types = [], set(), Counter()
    for item in data['features']:
        properties = item['properties']
        osm_id = properties['@id']
        if not item['geometry']:
            report['geometri_kosong'] += 1
            continue
        geometry = force_2d(shape(item['geometry']))
        if geometry.is_empty:
            report['geometri_kosong'] += 1
            continue
        geometry_types[geometry.geom_type] += 1
        if not geometry.is_valid:
            report['invalid_awal'] += 1
            geometry = make_valid(geometry)
            if geometry.is_valid and not geometry.is_empty:
                report['diperbaiki'] += 1
        if name == BOUNDARY and not geometry.is_empty:
            geometry = unary_union(polygon_parts(geometry))
            if geometry.geom_type == 'Polygon':
                geometry = MultiPolygon([geometry])
        if geometry.is_empty or not geometry.is_valid or (name == BOUNDARY and geometry.geom_type != 'MultiPolygon'):
            report['geometri_dibuang'] += 1
            continue
        if osm_id in seen:
            report['duplikat_osm_id'] += 1
            continue
        seen.add(osm_id)
        label = (properties.get('name') or '').strip()
        if not label:
            report['nama_kosong'] += 1
        row = {'osm_id': osm_id, 'nama': label, 'sumber': 'OpenStreetMap', 'geometry': geometry}
        if name == BOUNDARY:
            row['nama'] = OFFICIAL_BY_KEY[normalize(label)]
        else:
            row['jenis'] = next(properties[key] for key, values in RULES[name].items() if properties.get(key) in values)
            if not label:
                row['nama'] = f"Tanpa nama – {row['jenis']}"
        rows.append(row)
    if not rows:
        raise ValueError(f'{name} kosong setelah pemeriksaan awal')
    layer = gpd.GeoDataFrame(rows, geometry='geometry', crs=4326).to_crs(CRS)
    if name != BOUNDARY:
        report['konversi_ke_titik'] = int((layer.geom_type != 'Point').sum())
        layer.geometry = layer.geometry.representative_point()
    print(f'{name}: {dict(geometry_types)} | kosong {report["geometri_kosong"]} | invalid awal '
          f'{report["invalid_awal"]} | diperbaiki {report["diperbaiki"]} | duplikat ID {report["duplikat_osm_id"]} '
          f'| konversi titik {report["konversi_ke_titik"]} | reproyeksi EPSG:{CRS}', flush=True)
    return layer, report


def examine_topology(bounds, city):
    union = bounds.geometry.union_all()
    pairs = []
    left, right = bounds.sindex.query(bounds.geometry, predicate='intersects')
    for i, j in zip(left, right):
        if i < j:
            area = bounds.geometry.iloc[i].intersection(bounds.geometry.iloc[j]).area
            if area > 0.01:
                pairs.append({'kecamatan_1': bounds.nama.iloc[i], 'kecamatan_2': bounds.nama.iloc[j], 'm2': area})
    difference = city.difference(union)
    exterior = union.difference(city)
    holes = [hole for part in polygon_parts(union) for hole in part.interiors]
    return union, {'city_area_m2': city.area, 'union_area_m2': union.area,
                   'city_not_covered_m2': difference.area, 'district_outside_city_m2': exterior.area,
                   'internal_holes': len(holes), 'overlap_pairs_gt_0_01_m2': pairs}


def finalize(layer, report, name, area):
    expected_geom = 'MultiPolygon' if name == BOUNDARY else 'Point'
    if name != BOUNDARY:
        inside = layer.geometry.intersects(area)
        report['luar_batas'] = int((~inside).sum())
        layer = layer.loc[inside].copy()
        named = layer.loc[~layer.nama.str.startswith('Tanpa nama –')]
        for _, group in named.groupby(named.nama.str.casefold()):
            if len(group) > 1:
                left, right = group.sindex.query(group.geometry, predicate='dwithin', distance=20)
                report['duplikat_dekat_kandidat'] += int((left < right).sum())
    layer = layer.sort_values('osm_id').reset_index(drop=True)
    layer.insert(0, 'id', range(1, len(layer) + 1))
    report['jumlah_akhir'] = len(layer)
    report['invalid_akhir'] = int((~layer.geometry.is_valid | layer.geometry.is_empty | layer.geometry.isna()).sum())
    if not len(layer) or report['invalid_akhir'] or layer.osm_id.duplicated().any() or not layer.geom_type.eq(expected_geom).all():
        raise ValueError(f'Validasi akhir gagal untuk {name}')
    columns = ['id', 'osm_id', 'nama', *([] if name == BOUNDARY else ['jenis']), 'sumber', 'geometry']
    print(f'{name}: dalam batas {len(layer)}, di luar {report["luar_batas"]}, pasangan dekat '
          f'{report["duplikat_dekat_kandidat"]}, invalid akhir {report["invalid_akhir"]}', flush=True)
    return layer[columns]


def metadata_row(name, layer, report, manifest, extracted):
    return dict(dataset=name, judul=f'{name.replace("_", " ").title()} Kota Surabaya',
                abstrak='Ekstraksi objek OpenStreetMap untuk analisis fasilitas harian City15.',
                kata_kunci=f'City15, Surabaya, {name}', produsen='OpenStreetMap contributors',
                kontak='https://www.openstreetmap.org/', tahun_data=f'{extracted.year} (tahun ekstraksi)',
                tanggal_rilis='Tanggal publikasi objek tidak seragam; lihat waktu snapshot.', crs_epsg=CRS,
                skala_resolusi='Vektor; ketelitian posisi tidak dinyatakan',
                kualitas_catatan=f'{len(layer)} fitur; {report["invalid_akhir"]} geometri invalid akhir',
                lisensi='ODbL 1.0', atribusi='© OpenStreetMap contributors — https://www.openstreetmap.org/copyright',
                batasan='Cakupan OSM bervariasi, belum diverifikasi lapangan. Titik representatif bukan posisi pintu masuk.',
                layanan_wms='', layanan_wfs='', sumber_url=manifest['source'],
                tanggal_ekstraksi=extracted.isoformat(), waktu_snapshot=manifest.get('snapshot_pbf') or 'Lihat log penyedia',
                tipe_geometri=layer.geom_type.iloc[0], jumlah_fitur=len(layer))


def process(root, extracted):
    logs, raw, clean = (root / 'logs', root / 'local_data/raw', root / 'local_data/clean')
    manifest = json.loads((logs / 'akuisisi_osm.json').read_text(encoding='utf-8'))
    if extracted != date.fromisoformat(manifest['extracted_at_wib'][:10]):
        raise ValueError('Tanggal CLI harus cocok dengan tanggal ekstraksi WIB pada manifest')
    destinations = ['city15.gpkg', 'metadata.csv', 'audit.csv']
    for name in destinations:
        if (clean / name).exists():
            raise FileExistsError(f'Luaran valid yang sudah ada dipertahankan: {name}')
    bounds, boundary_report = read_layer(raw / f'{BOUNDARY}.geojson', BOUNDARY)
    if (len(bounds) != 31 or set(bounds.nama) != set(OFFICIAL_BY_KEY.values())
            or boundary_report['geometri_kosong'] or boundary_report['geometri_dibuang']):
        raise ValueError('Batas tidak memenuhi daftar/validasi 31 kecamatan')
    city = gpd.read_file(logs / 'batas_kota_referensi.geojson').to_crs(CRS).geometry.iloc[0]
    city = make_valid(city)
    union, topology = examine_topology(bounds, city)
    print('Topologi batas (meter persegi):', json.dumps(topology, ensure_ascii=False), flush=True)
    (logs / 'validasi_topologi.json').write_text(json.dumps(topology, indent=2, ensure_ascii=False), encoding='utf-8')
    # Coverage and identification use distinct administrative objects from the same extract.
    if not city.area or topology['city_not_covered_m2'] / city.area > .05 or topology['district_outside_city_m2'] / city.area > .05:
        raise ValueError('Selisih batas kota dan gabungan kecamatan memerlukan pemeriksaan')
    audits, metadata = [], []
    with tempfile.TemporaryDirectory(dir=clean) as staged:
        stage = Path(staged)
        gpkg = stage / 'city15.gpkg'
        for name in NAMES:
            layer, report = (bounds, boundary_report) if name == BOUNDARY else read_layer(raw / f'{name}.geojson', name)
            layer = finalize(layer, report, name, city)
            kind = 'MultiPolygon' if name == BOUNDARY else 'Point'
            layer.to_file(gpkg, layer=name, driver='GPKG', engine='pyogrio', index=False, geometry_type=kind)
            audits.append(dict(dataset=name, **report, crs_akhir=CRS, status_pemeriksaan='LULUS SKEMA DAN GEOMETRI',
                               catatan='Topologi di logs/validasi_topologi.json' if name == BOUNDARY else
                               'Duplikasi berdasarkan ID OSM dihapus; pasangan dekat ditandai, tidak dihapus.'))
            metadata.append(metadata_row(name, layer, report, manifest, extracted))
        with closing(sqlite3.connect(gpkg)) as db:
            for name in NAMES:
                for column in ('id', 'osm_id'):
                    db.execute(f'CREATE UNIQUE INDEX "{name}_{column}_unik" ON "{name}" ("{column}")')
            assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            db.commit()
        for row in metadata:
            info = pyogrio.read_info(gpkg, layer=row['dataset'])
            if (info['features'], info['crs'], info['geometry_type']) != (row['jumlah_fitur'], f'EPSG:{CRS}', row['tipe_geometri']):
                raise ValueError(f"Validasi baca ulang GeoPackage gagal: {row['dataset']}")
        pd.DataFrame(metadata).to_csv(stage / 'metadata.csv', index=False, encoding='utf-8')
        pd.DataFrame(audits).to_csv(stage / 'audit.csv', index=False, encoding='utf-8')
        for name in destinations:
            (stage / name).rename(clean / name)
    print('SELESAI', clean, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tanggal', required=True, type=date.fromisoformat)
    args = parser.parse_args()
    process(ROOT, args.tanggal)
