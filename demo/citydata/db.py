"""Read-only public snapshot. All metric calculations use EPSG:32749."""
from pathlib import Path
from functools import lru_cache
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from pyproj import Transformer
ROOT = Path(__file__).resolve().parents[1]
KATEGORI = ('kuliner','belanja','kesehatan','pendidikan','rekreasi','transportasi')
project = Transformer.from_crs(4326,32749,always_xy=True)

@lru_cache(None)
def layer(name):
    return gpd.read_file(ROOT/'city15.gpkg',layer=name).to_crs(32749)

@lru_cache(1)
def points():
    data = pd.concat([layer(k).assign(kategori=k,uid=k+':'+layer(k).id.astype(str))
                      for k in KATEGORI],ignore_index=True)
    data['nama'] = data.nama.fillna('')
    return data[['uid','nama','jenis','kategori','sumber','geometry']]

def get_boundaries():
    return layer('batas_kecamatan').to_crs(4326)

def list_facilities(categories,kecamatan=None,search=''):
    f = points()
    f = f[f.kategori.isin(categories)]
    if kecamatan:
        b = layer('batas_kecamatan')
        f = f[f.intersects(b[b.nama==kecamatan].geometry.union_all())]
    if search:
        f = f[f.nama.str.contains(search,case=False,regex=False)]
    return f.to_crs(4326)

def distances(lon,lat,categories):
    f = points()
    f = f[f.kategori.isin(categories)]
    return f.assign(jarak_m=f.distance(Point(*project.transform(lon,lat)))).sort_values(['jarak_m','uid'])

def result(f):
    return f.assign(jarak_m=f.jarak_m.round(1)).to_crs(4326)

def radius(lon,lat,r_m,categories):
    f = distances(lon,lat,categories)
    return result(f[f.jarak_m<=r_m])

def nearest(lon,lat,categories,limit=5):
    return result(distances(lon,lat,categories).head(limit))

def is_in_study_area(lon,lat):
    return bool(layer('batas_kecamatan').intersects(Point(*project.transform(lon,lat))).any())

def area_profile():
    b = layer('batas_kecamatan')[['nama','geometry']].rename(columns={'nama':'kecamatan'})
    ix = pd.MultiIndex.from_product([b.kecamatan,KATEGORI],names=['kecamatan','kategori'])
    return points().sjoin(b).groupby(['kecamatan','kategori']).size().reindex(ix,fill_value=0).reset_index(name='jumlah')

def metadata():
    return pd.read_csv(ROOT/'metadata.csv',keep_default_na=False)
