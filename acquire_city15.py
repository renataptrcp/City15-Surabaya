import argparse
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import osm2geojson
import osmium
from shapely import make_valid
from shapely.geometry import box, mapping, shape

ROOT = Path(__file__).resolve().parent.parent
WIB = timezone(timedelta(hours=7), 'WIB')
CITY_ID = 8225862
OFFICIAL = ('Asem Rowo|Benowo|Bubutan|Bulak|Dukuh Pakis|Gayungan|Genteng|Gubeng|Gunung Anyar|'
            'Jambangan|Karang Pilang|Kenjeran|Krembangan|Lakarsantri|Mulyorejo|Pabean Cantian|'
            'Pakal|Rungkut|Sambikerep|Sawahan|Semampir|Simokerto|Sukolilo|Sukomanunggal|'
            'Tambaksari|Tandes|Tegalsari|Tenggilis Mejoyo|Wiyung|Wonocolo|Wonokromo').split('|')
RULES = {
    'kuliner': {'amenity': 'restaurant fast_food cafe food_court', 'shop': 'deli'},
    'belanja': {'shop': 'convenience supermarket', 'amenity': 'marketplace'},
    'kesehatan': {'amenity': 'hospital clinic pharmacy doctors dentist',
                  'healthcare': 'hospital clinic pharmacy doctor doctors dentist laboratory physiotherapist midwife health_centre birthing_centre optometrist'},
    'pendidikan': {'amenity': 'school university college kindergarten language_school music_school training childcare'},
    'rekreasi': {'leisure': 'park playground sports_centre pitch swimming_pool fitness_centre recreation_ground garden stadium water_park',
                 'tourism': 'zoo theme_park aquarium museum'},
    'transportasi': {'highway': 'bus_stop', 'amenity': 'bus_station ferry_terminal',
                     'public_transport': 'platform station stop_position', 'railway': 'station halt tram_stop'},
}
for rules in RULES.values():
    for key, values in rules.items():
        rules[key] = frozenset(values.split())


def normalize(name):
    key = re.sub(r'[^a-z]', '', re.sub(r'^kecamatan\s+', '', name.strip(), flags=re.I).lower())
    return {'pabeancantikan': 'pabeancantian'}.get(key, key)


OFFICIAL_BY_KEY = {normalize(name): name for name in OFFICIAL}


def matches(tags):
    return {name: tags[key] for name, rules in RULES.items()
            for key in rules if tags.get(key) in rules[key]}


def write_json(path, value):
    with path.open('x', encoding='utf-8') as file:
        json.dump(value, file, ensure_ascii=False, separators=(',', ':'))


def collection(features):
    return {'type': 'FeatureCollection', 'features': features}


def feature(element, geometry):
    object_id = f"{element['type']}/{element['id']}"
    return {'type': 'Feature', 'id': object_id, 'geometry': geometry,
            'properties': {**element.get('tags', {}), '@id': object_id}}


def statement(root):
    folder = root / 'data/queries/overpass_api'
    for name, filters in RULES.items():
        clauses = '\n'.join(f'nwr["{key}"~"^({"|".join(sorted(values))})$"](area.a);'
                            for key, values in filters.items())
        query = f'[out:json][timeout:90];\nrel({CITY_ID})->.kota;\n.kota map_to_area -> .a;\n(\n{clauses}\n);\nout geom;\n'
        path = folder / f'{name}.txt'
        if not path.exists():
            path.write_text(query, encoding='utf-8')


def convert(element, source_elements):
    if element['type'] == 'node':
        return {'type': 'Point', 'coordinates': [element['lon'], element['lat']]}
    result = osm2geojson.json2geojson({'elements': source_elements}, log_level='CRITICAL')
    return next((item['geometry'] for item in result['features']
                 if item['properties']['id'] == element['id']
                 and item['properties']['type'] == element['type']), None)


def extract(pbf, root, source):
    print('SUMBER', source, '\nSNAPSHOT PBF', pbf.name, flush=True)
    with osmium.io.Reader(str(pbf)) as reader:
        header = reader.header()
        snapshot = header.get('osmosis_replication_timestamp') or header.get('timestamp')
    keys = sorted({key for values in RULES.values() for key in values})
    relations, relation_way_ids, relation_node_ids = {}, set(), set()
    for relation in osmium.FileProcessor(pbf, osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter('admin_level', *keys)):
        tags = dict(relation.tags)
        district = tags.get('admin_level') == '6' and tags.get('boundary') == 'administrative' and normalize(tags.get('name', '')) in OFFICIAL_BY_KEY
        if not (relation.id == CITY_ID or district or matches(tags)):
            continue
        members = [{'type': {'w': 'way', 'n': 'node', 'r': 'relation'}[m.type],
                    'ref': m.ref, 'role': m.role} for m in relation.members]
        relations[relation.id] = {'type': 'relation', 'id': relation.id, 'tags': tags, 'members': members}
        relation_way_ids.update(m['ref'] for m in members if m['type'] == 'way')
        relation_node_ids.update(m['ref'] for m in members if m['type'] == 'node')
    if CITY_ID not in relations:
        raise ValueError(f'Relation {CITY_ID} missing from the PBF')
    print('RELATIONS indexed', len(relations), 'member ways', len(relation_way_ids), flush=True)

    ways, node_ids = {}, set(relation_node_ids)
    way_count = 0
    for way in osmium.FileProcessor(pbf, osmium.osm.WAY):
        if way.id in relation_way_ids:
            tags = dict(way.tags)
        else:
            tags = {key: way.tags[key] for key in keys if key in way.tags}
            if not matches(tags):
                continue
            tags = dict(way.tags)
        refs = [node.ref for node in way.nodes]
        ways[way.id] = {'type': 'way', 'id': way.id, 'tags': tags, 'nodes': refs}
        node_ids.update(refs)
        way_count += 1
    print('WAYS indexed', way_count, 'required nodes', len(node_ids), flush=True)

    nodes = {}
    for node in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(node_ids)):
        if node.location.valid():
            nodes[node.id] = {'lat': node.location.lat, 'lon': node.location.lon}
    del node_ids
    print('NODES with coordinates', len(nodes), flush=True)

    def way_element(way):
        if not way or any(i not in nodes for i in way['nodes']):
            return None
        return {**way, 'geometry': [nodes[i] for i in way['nodes']]}

    def rel_sources(relation):
        elements = []
        members = []
        for member in relation['members']:
            entry = dict(member)
            if member['type'] == 'way':
                way = way_element(ways.get(member['ref']))
                if way:
                    entry['geometry'] = way['geometry']
                    elements.append(way)
            elif member['type'] == 'node' and member['ref'] in nodes:
                entry.update(nodes[member['ref']])
            members.append(entry)
        return [{**relation, 'members': members}, *elements]

    city = relations[CITY_ID]
    if city['tags'].get('wikidata') != 'Q11462' or city['tags'].get('admin_level') != '5':
        raise ValueError('City relation tags do not identify Kota Surabaya')
    city_geometry = convert(city, rel_sources(city))
    if not city_geometry:
        raise ValueError('The city relation has no recoverable geometry')
    city_shape = make_valid(shape(city_geometry))
    window = box(*city_shape.buffer(0.006).bounds)
    west, south, east, north = window.bounds
    print('KOTA SURABAYA', CITY_ID, city_shape.geom_type, city_shape.bounds, flush=True)
    output = defaultdict(list)
    rejects = Counter()
    selected_districts = {}

    def in_window(lon, lat):
        return west <= lon <= east and south <= lat <= north

    def nearby_coords(coords):
        return any(in_window(p['lon'], p['lat']) for p in coords)

    for relation in relations.values():
        if relation['id'] == CITY_ID:
            continue
        sources = rel_sources(relation)
        members = sources[0]['members']
        if not any(nearby_coords(m.get('geometry', [])) or ('lon' in m and in_window(m['lon'], m['lat'])) for m in members):
            continue
        geometry = convert(relation, sources)
        tags = relation['tags']
        key = normalize(tags.get('name', ''))
        if key in OFFICIAL_BY_KEY and tags.get('admin_level') == '6' and tags.get('boundary') == 'administrative' and geometry:
            area = make_valid(shape(geometry))
            if area.area and area.intersection(city_shape).area / area.area > .5:
                if key in selected_districts:
                    raise ValueError(f'Duplicate district candidate {key}')
                selected_districts[key] = feature(relation, geometry)
        for category in matches(tags):
            if geometry is None and tags.get('type') != 'multipolygon':
                member_geometries = [convert(way, [way]) for way in sources[1:]]
                member_geometries.extend({'type': 'Point', 'coordinates': [m['lon'], m['lat']]}
                                         for m in members if 'lon' in m)
                member_geometries = [g for g in member_geometries if g]
                if member_geometries:
                    geometry = {'type': 'GeometryCollection', 'geometries': member_geometries}
            output[category].append(feature(relation, geometry))
            rejects[category] += geometry is None

    missing = OFFICIAL_BY_KEY.keys() - selected_districts.keys()
    if missing:
        raise ValueError(f'Missing {len(missing)} official district names: {sorted(missing)}; accepted: {sorted(selected_districts)}')
    output['batas_kecamatan'] = [selected_districts[name] for name in sorted(selected_districts)]
    for way in ways.values():
        categories = matches(way['tags'])
        if not categories:
            continue
        if not nearby_coords(nodes[i] for i in way['nodes'] if i in nodes):
            continue
        element = way_element(way)
        geometry = convert(element, [element]) if element else None
        for category in categories:
            output[category].append(feature(way, geometry))
            rejects[category] += geometry is None

    tag_pairs = [(key, value) for rules in RULES.values() for key, values in rules.items() for value in values]
    for node in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.TagFilter(*tag_pairs)):
        loc = node.location
        if not loc.valid() or not in_window(loc.lon, loc.lat):
            continue
        element = {'type': 'node', 'id': node.id, 'tags': dict(node.tags), 'lon': loc.lon, 'lat': loc.lat}
        geometry = convert(element, [])
        for category in matches(element['tags']):
            output[category].append(feature(element, geometry))

    timestamp = datetime.now(WIB).isoformat(timespec='seconds')
    manifest = {'source': source, 'snapshot_pbf': snapshot, 'extracted_at_wib': timestamp,
                'city_relation': CITY_ID, 'bbox': list(window.bounds), 'filter': {
                    name: {key: sorted(values) for key, values in rules.items()} for name, rules in RULES.items()},
                'datasets': {}}
    city_file = root / 'logs/batas_kota_referensi.geojson'
    manifest_file = root / 'logs/akuisisi_osm.json'
    names = ('batas_kecamatan', *RULES)
    planned = [city_file, manifest_file, *(root / f'local_data/raw/{name}.geojson' for name in names)]
    for path in planned:
        if path.exists():
            raise FileExistsError(f'Preserving existing file: {path}')
    write_json(city_file, collection([feature(city, city_geometry)]))
    for name, path in zip(names, planned[2:]):
        features = sorted(output[name], key=lambda f: f['id'])
        if not features:
            raise ValueError(f'{name} has no raw features')
        write_json(path, collection(features))
        manifest['datasets'][name] = {'count': len(features), 'null_geometry': rejects[name],
                                      'raw': path.relative_to(root).as_posix(), 'status': 'RAW_OK'}
        print('RAW', name, len(features), 'fitur,', rejects[name], 'tanpa geometri', flush=True)
    write_json(manifest_file, manifest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pbf', type=Path)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--source', required=True)
    args = parser.parse_args()
    statement(args.root)
    extract(args.pbf, args.root, args.source)
