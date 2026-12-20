"""Prepare the seven OSM GeoJSON files for City15. Run from any directory.
Usage: python data/prepare_data.py --tanggal YYYY-MM-DD
Input: local_data/raw/*.geojson; output: local_data/clean/.
Only for the OSM source specified in the accompanying queries.
"""
import argparse, csv, json, re, sys, tempfile, shutil
from datetime import date
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely import make_valid, force_2d
from shapely.geometry import shape, MultiPolygon
from shapely.ops import unary_union

ROOT=Path(__file__).resolve().parent.parent
NAMES=['batas_kecamatan','kuliner','belanja','kesehatan','pendidikan','rekreasi','transportasi']
# Official 31 kecamatan names; normalize spelling differences commonly used in OSM.
EXPECTED=set('asemrowo benowo bubutan bulak dukuhpakis gayungan genteng gubeng gununganyar jambangan karangpilang kenjeran krembangan lakarsantri mulyorejo pabeancantian pakal rungkut sambikerep sawahan semampir simokerto sukolilo sukomanunggal tambaksari tandes tegalsari tenggilismejoyo wiyung wonocolo wonokromo'.split())
TAGS={'kuliner':['amenity'],'belanja':['shop'],'kesehatan':['amenity'],'pendidikan':['amenity'],'rekreasi':['leisure'],'transportasi':['highway','amenity','public_transport']}

def norm(s):
    s=re.sub(r'^kecamatan\s+','',str(s).strip(),flags=re.I)
    return re.sub(r'[^a-z]','',s.lower())

def clean_name(s):
    s=str(s or '').strip()
    return re.sub(r'^kecamatan\s+','',s,flags=re.I).strip()

def poly_parts(g):
    if g.geom_type=='Polygon': return [g]
    if hasattr(g,'geoms'): return [p for child in g.geoms for p in poly_parts(child)]
    return []

def get_id(f,p):
    for v in (p.get('@id'),f.get('id'),p.get('id')):
        if isinstance(v,str) and re.fullmatch(r'(node|way|relation)/\d+',v): return v
    raise ValueError('OSM ID node/way/relation tidak ditemukan. Gunakan GeoJSON asli Export Overpass Turbo.')

def read_layer(name):
    path=ROOT/'local_data'/'raw'/f'{name}.geojson'
    obj=json.loads(path.read_text(encoding='utf-8-sig'))
    if obj.get('type')!='FeatureCollection': raise ValueError(f'{path.name}: bukan GeoJSON FeatureCollection')
    rows=[]; audit=dict(dataset=name,jumlah_awal=len(obj['features']),geometri_kosong=0,invalid_awal=0,diperbaiki=0,geometri_dibuang=0,duplikat_osm_id=0,luar_batas=0,nama_kosong=0,duplikat_dekat_kandidat=0,jumlah_akhir=0,invalid_akhir=0,catatan='')
    seen=set()
    for f in obj['features']:
        p=f.get('properties') or {}; oid=get_id(f,p)
        if not f.get('geometry'):
            audit['geometri_kosong']+=1; continue
        g=force_2d(shape(f['geometry']))
        if g.is_empty: audit['geometri_kosong']+=1; continue
        if not g.is_valid:
            audit['invalid_awal']+=1; g=make_valid(g)
            if g.is_valid and not g.is_empty: audit['diperbaiki']+=1
        if g.is_empty or not g.is_valid: audit['geometri_dibuang']+=1; continue
        if oid in seen: audit['duplikat_osm_id']+=1; continue
        seen.add(oid)
        if name=='batas_kecamatan':
            pp=poly_parts(g)
            if not pp: audit['geometri_dibuang']+=1; continue
            g=unary_union(pp)
            if g.geom_type=='Polygon': g=MultiPolygon([g])
            if g.geom_type!='MultiPolygon' or not g.is_valid: raise ValueError(f'Batas bermasalah: {oid}')
            label=clean_name(p.get('name')); row=dict(osm_id=oid,nama=label,sumber='OpenStreetMap')
        else:
            kind=next((str(p[k]) for k in TAGS[name] if p.get(k)), 'tidak_diketahui')
            label=str(p.get('name') or '').strip()
            if not label: audit['nama_kosong']+=1; label=f'Tanpa nama – {kind}'
            row=dict(osm_id=oid,nama=label,jenis=kind,sumber='OpenStreetMap')
        row['geometry']=g; rows.append(row)
    if not rows: raise ValueError(f'{name}: tidak ada fitur valid. Periksa query/ekspor.')
    gdf=gpd.GeoDataFrame(rows,geometry='geometry',crs=4326).to_crs(32749)
    if name!='batas_kecamatan': gdf.geometry=gdf.geometry.representative_point()
    return gdf,audit

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--tanggal',required=True,help='Tanggal pengambilan data OSM aktual YYYY-MM-DD');args=ap.parse_args();d=date.fromisoformat(args.tanggal)
    for n in NAMES:
        if not (ROOT/'local_data'/'raw'/f'{n}.geojson').is_file(): raise FileNotFoundError(f'File belum ada: {n}.geojson')
    bounds,a=read_layer(NAMES[0]); actual=set(bounds.nama.map(norm))
    if len(bounds)!=31 or actual!=EXPECTED or bounds.nama.duplicated().any():
        raise ValueError(f'Batas belum cocok dengan 31 kecamatan. Jumlah={len(bounds)}; kurang={sorted(EXPECTED-actual)}; tambahan={sorted(actual-EXPECTED)}. Periksa nama/geometri dan sumber, jangan memaksa lanjut.')
    if any(a[k] for k in ('geometri_kosong','geometri_dibuang')): raise ValueError('Ada batas kosong/dibuang. Periksa raw.')
    union=bounds.geometry.union_all(); all_layers=[]; audits=[]; metas=[]
    for n in NAMES:
        g,qa=(bounds,a) if n==NAMES[0] else read_layer(n)
        if n!=NAMES[0]:
            mask=g.geometry.intersects(union); qa['luar_batas']=int((~mask).sum()); g=g.loc[mask].copy()
            # Count candidate pairs of distinct OSM IDs with same nonempty name within 20 m; do not delete.
            count=0
            for _, grp in g.loc[~g.nama.str.startswith('Tanpa nama –')].groupby(g.nama.str.casefold()):
                if len(grp)>1:
                    ii,jj=grp.sindex.query(grp.geometry,predicate='dwithin',distance=20)
                    count+=int((ii<jj).sum())
            qa['duplikat_dekat_kandidat']=count
        if g.empty: raise ValueError(f'{n}: kosong setelah seleksi batas')
        g=g.reset_index(drop=True);g.insert(0,'id',range(1,len(g)+1));qa['jumlah_akhir']=len(g);qa['invalid_akhir']=int((~g.geometry.is_valid | g.geometry.is_empty | g.geometry.isna()).sum())
        if qa['invalid_akhir'] or g.osm_id.duplicated().any(): raise ValueError(f'{n}: QA akhir gagal')
        qa['catatan']='OSM; kandidat duplikat dekat tidak dihapus otomatis; fasilitas tanpa nama dipertahankan; geometri fasilitas menjadi titik representatif.' if n!=NAMES[0] else '31 kecamatan; cek visual batas dan tumpang tindih di QGIS.'
        all_layers.append((n,g));audits.append(qa)
        metas.append(dict(dataset=n,judul=n.replace('_',' ').title()+' Kota Surabaya',abstrak='Ekstraksi data OpenStreetMap untuk City15.',kata_kunci=f'City15, Surabaya, {n}',produsen='OpenStreetMap contributors',kontak='https://www.openstreetmap.org/',tahun_data=f'{d.year} (tahun snapshot, bukan tahun survei)',tanggal_rilis='Tidak diketahui; tanggal ekstraksi '+d.isoformat(),crs_epsg=32749,skala_resolusi='Vektor; skala dan ketelitian posisi tidak dinyatakan',kualitas_catatan=f"{len(g)} fitur; invalid akhir {qa['invalid_akhir']}; kandidat pasangan duplikat dekat {qa['duplikat_dekat_kandidat']}",lisensi='ODbL 1.0',atribusi='© OpenStreetMap contributors — https://www.openstreetmap.org/copyright',batasan='Kelengkapan dan kemutakhiran OSM bervariasi; tidak divalidasi lapangan; titik representatif bukan akses masuk; data di luar batas tidak dihitung.',layanan_wms='',layanan_wfs=''))
    out=ROOT/'local_data'/'clean';out.mkdir(parents=True,exist_ok=True)
    # stage outputs, so errors do not overwrite earlier successful version
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        t=Path(tmp); gp=t/'city15.gpkg'
        for n,g in all_layers: g.to_file(gp,layer=n,driver='GPKG',engine='pyogrio',index=False,geometry_type='MultiPolygon' if n=='batas_kecamatan' else 'Point')
        pd.DataFrame(metas).to_csv(t/'metadata.csv',index=False,encoding='utf-8')
        pd.DataFrame(audits).to_csv(t/'audit.csv',index=False,encoding='utf-8')
        for f in t.iterdir(): shutil.copy2(f,out/f.name)
    print(pd.DataFrame(audits)[['dataset','jumlah_awal','jumlah_akhir','invalid_akhir','duplikat_dekat_kandidat']].to_string(index=False));print('SELESAI:',out,'\nPeriksa visual di QGIS sebelum serah terima.')

if __name__=='__main__':
    try: main()
    except Exception as exc: sys.exit(f'GAGAL: {exc}')
