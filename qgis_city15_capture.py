"""QGIS Desktop startup script for CITY15 projects and unmodified UI captures."""
import csv
import json
from pathlib import Path
import traceback

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtWidgets import QApplication, QDialog, QPlainTextEdit, QVBoxLayout
from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsFillSymbol, QgsLayoutExporter,
    QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemScaleBar,
    QgsLayoutPoint, QgsLayoutSize, QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout,
    QgsProject, QgsRasterLayer, QgsRectangle, QgsReferencedRectangle, QgsTextBufferSettings, QgsTextFormat,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.utils import iface

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / 'logs'
CAPTURES = ROOT / 'screenshot'
FINAL = ROOT / 'qgis/city15.qgz'
RAW = ROOT / 'qgis/city15_raw_review.qgz'
GPKG = ROOT / 'local_data/clean/city15.gpkg'
STYLES = {
    'batas_kecamatan': ('Batas kecamatan', '#718879'),
    'kuliner': ('Kuliner', '#DB8747'), 'belanja': ('Belanja', '#D5B04B'),
    'kesehatan': ('Kesehatan', '#DC6575'), 'pendidikan': ('Pendidikan', '#5284BF'),
    'rekreasi': ('Rekreasi', '#49986B'), 'transportasi': ('Transportasi', '#9478C6'),
}


def log(message):
    with (LOGS / 'qgis_city15.log').open('a', encoding='utf-8') as target:
        print(message, file=target)


def capture(widget, name):
    target = CAPTURES / name
    if not target.exists() and not widget.grab().save(str(target), 'PNG'):
        raise OSError(f'Tangkapan QGIS gagal: {target}')
    log(f'Tangkapan layar QGIS: {target.name}')


def show_log(title, text, target):
    dialog = QDialog(iface.mainWindow())
    dialog.setWindowTitle(title)
    view = QPlainTextEdit(text, dialog)
    view.setReadOnly(True)
    view.setFont(QFont('Consolas', 12))
    box = QVBoxLayout(dialog)
    box.addWidget(view)
    dialog.resize(1120, 690)
    dialog.show()
    QApplication.processEvents()
    capture(dialog, target)
    dialog.close()


def screenshots_for_raw():
    manifest = json.loads((LOGS / 'akuisisi_osm.json').read_text(encoding='utf-8'))
    text = (f"Sumber aktual: {manifest['source']}\n"
            f"Ekstraksi (WIB): {manifest['extracted_at_wib']}\n"
            f"Relasi kota: {manifest['city_relation']}\n"
            f"Jendela awal: {manifest['bbox']}\n\n")
    text += '\n'.join(f"{name:<20} {row['count']:>7}  {row['status']}  {row['raw']}"
                      for name, row in manifest['datasets'].items())
    show_log('CITY15 | Manifest akuisisi OSM', text, '01_pengumpulan_data/05_dataset_mentah_terunduh.png')
    filters = '\n\n'.join(f'{name}\n' + '\n'.join(f'  {key} = {", ".join(values)}'
                               for key, values in rules.items()) for name, rules in manifest['filter'].items())
    show_log('CITY15 | Filter OSM yang dijalankan', f'Relasi kota OSM: {manifest["city_relation"]}\n\n{filters}',
             '01_pengumpulan_data/03_query_fasilitas_osm.png')
    show_log('CITY15 | Log ekstraksi objek OSM', (LOGS / 'ekstraksi_city15.log').read_text(encoding='utf-8-sig'),
             '01_pengumpulan_data/04_hasil_pengambilan_fasilitas.png')


def style(layer, key):
    label, color = STYLES[key]
    if key == 'batas_kecamatan':
        symbol = QgsFillSymbol.createSimple({'style': 'no', 'outline_color': color, 'outline_width': '0.46'})
        labels = QgsPalLayerSettings()
        labels.fieldName = 'nama'
        font = QgsTextFormat()
        font.setFont(QFont('Arial', 8))
        font.setSize(8)
        font.setColor(QColor('#34463f'))
        buffer = QgsTextBufferSettings()
        buffer.setEnabled(True)
        buffer.setSize(.8)
        buffer.setColor(QColor('#ffffff'))
        font.setBuffer(buffer)
        labels.setFormat(font)
        layer.setLabeling(QgsVectorLayerSimpleLabeling(labels))
        layer.setLabelsEnabled(True)
    else:
        symbol = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': color, 'size': '1.45',
                                                'outline_color': '#faf9f6', 'outline_width': '0.10'})
    layer.renderer().setSymbol(symbol)


def layout(project, layers, extent):
    result = QgsPrintLayout(project)
    result.initializeDefaults()
    result.setName('Persebaran Fasilitas City15')
    result.pageCollection().pages()[0].setPageSize('A4', result.pageCollection().pages()[0].Landscape)

    def place(item, x, y, width, height):
        result.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x, y))
        item.attemptResize(QgsLayoutSize(width, height))

    def label(text, x, y, width, height, size, bold=False):
        item = QgsLayoutItemLabel(result)
        item.setText(text)
        font = QFont('Arial', size)
        font.setBold(bold)
        item.setFont(font)
        item.setFontColor(QColor('#263d32'))
        place(item, x, y, width, height)

    label('City15 | Persebaran Fasilitas', 10, 5, 240, 13, 23, True)
    label('Kota Surabaya · 31 kecamatan · Enam kategori fasilitas harian', 10, 17, 250, 8, 11)
    item = QgsLayoutItemMap(result)
    place(item, 10, 28, 218, 162)
    item.setCrs(project.crs())
    item.setLayers(layers)
    item.setKeepLayerSet(True)
    item.zoomToExtent(extent)
    item.setBackgroundColor(QColor('#eef2ec'))
    item.setFrameEnabled(True)
    legend = QgsLayoutItemLegend(result)
    legend.setTitle('Legenda')
    legend.setAutoUpdateModel(False)
    tree = legend.model().rootGroup()
    for node in list(tree.findLayers()):
        if node.layer() not in layers:
            tree.removeChildNode(node)
    legend.setSymbolWidth(5)
    place(legend, 233, 37, 50, 90)
    label('↑ Utara grid', 233, 112, 55, 9, 12, True)
    scale = QgsLayoutItemScaleBar(result)
    scale.setStyle('Single Box')
    scale.setLinkedMap(item)
    scale.applyDefaultSize()
    scale.setUnits(Qgis.DistanceUnit.Kilometers)
    scale.setUnitsPerSegment(2)
    scale.setNumberOfSegments(2)
    scale.setNumberOfSegmentsLeft(0)
    scale.setUnitLabel('km')
    place(scale, 233, 128, 50, 9)
    label('WGS 84 / UTM 49S\nEPSG:32749', 233, 147, 55, 17, 10)
    label('Sumber © OpenStreetMap contributors (ODbL 1.0) · Ekstrak OpenStreetMap France', 10, 193, 270, 8, 10)
    project.layoutManager().addLayout(result)
    return result


def add_layers(project, raw):
    layers = []
    keys = [*reversed(list(STYLES)[1:]), 'batas_kecamatan']
    for key in keys:
        display, color = STYLES[key]
        path = str(ROOT / f'local_data/raw/{key}.geojson') if raw else f'{GPKG}|layername={key}'
        layer = QgsVectorLayer(path, display, 'ogr')
        if not layer.isValid():
            raise ValueError(f'QGIS cannot open {path}')
        if not raw:
            if layer.crs().authid() != 'EPSG:32749':
                raise ValueError(f'QGIS CRS mismatch: {layer.name()}')
            style(layer, key)
        project.addMapLayer(layer, False)
        project.layerTreeRoot().addLayer(layer)
        log(f'{"Raw" if raw else "Final"} | {key} | {layer.featureCount()} | {layer.crs().authid()}')
        layers.append(layer)
    return layers


def open_layers(raw):
    project = QgsProject.instance()
    project.clear()
    path = RAW if raw else FINAL
    project.setFileName(str(path))
    project.setTitle('CITY15 | Data mentah OSM' if raw else 'CITY15 | Fasilitas Kota Surabaya')
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.setCrs(QgsCoordinateReferenceSystem('EPSG:4326' if raw else 'EPSG:32749'))
    layers = add_layers(project, raw)
    extent = QgsRectangle(layers[-1].extent())
    extent.scale(1.07)
    result_layout = None
    if not raw:
        xyz = QgsRasterLayer('type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png', 'OpenStreetMap · © contributors', 'wms')
        if xyz.isValid():
            xyz.setOpacity(.45)
            project.addMapLayer(xyz, False)
            item = project.layerTreeRoot().addLayer(xyz)
            # Optional network backdrop; the portable project opens with offline content visible.
            item.setItemVisibilityChecked(False)
        result_layout = layout(project, layers, extent)
    iface.setActiveLayer(layers[-1])
    iface.mapCanvas().setExtent(extent)
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent, project.crs()))
    iface.mapCanvas().refresh()
    if not path.exists() and not project.write():
        raise OSError(f'QGIS failed to write {path}')
    return layers, result_layout


def raw_observe(layers):
    capture(iface.mainWindow(), '02_data_mentah/06_import_data_mentah_qgis.png')
    dialog = iface.showAttributeTable(layers[-1])
    QApplication.processEvents()
    capture(dialog, '02_data_mentah/08_tabel_atribut_awal.png')
    dialog.close()
    screenshots_for_raw()
    (LOGS / 'qgis_raw_checkpoint.txt').write_text('Tujuh sumber GeoJSON dibuka di QGIS.\n', encoding='utf-8')
    QTimer.singleShot(2500, wait_for_final)


def final_observe(layers, result_layout):
    capture(iface.mainWindow(), '05_hasil_akhir/23_hasil_akhir_project_qgis.png')
    checks = []
    for layer in layers:
        invalid = sum(feature.geometry().isEmpty() or not feature.geometry().isGeosValid() for feature in layer.getFeatures())
        text = f'{layer.name():<19} {layer.crs().authid():<12} {layer.featureCount():>6} fitur   {invalid} kosong/invalid'
        checks.append(text)
        log(text)
        if invalid:
            raise ValueError(f'Geometri QGIS kosong/invalid: {layer.name()}')
    show_log('CITY15 | Validasi GEOS dan CRS melalui QGIS', '\n'.join(checks),
             '04_validasi_data/16_validasi_geometri_akhir.png')
    dialog = iface.showAttributeTable(next(layer for layer in layers if layer.name() == 'Kuliner'))
    QApplication.processEvents()
    capture(dialog, '04_validasi_data/18_tabel_atribut_akhir.png')
    dialog.close()
    process_text = (LOGS / 'pengolahan_city15.log').read_text(encoding='utf-8-sig')
    show_log('CITY15 | Log pengolahan Python', process_text,
             '03_pengolahan_data/09_pemeriksaan_geometri_awal.png')
    topology = (LOGS / 'validasi_topologi.json').read_text(encoding='utf-8')
    show_log('CITY15 | Validasi topologi batas', topology, '04_validasi_data/19_validasi_batas_kecamatan.png')
    for filename, target, fields in (
        ('metadata.csv', '06_metadata_dan_audit/24_metadata_dataset.png',
         ('dataset', 'tipe_geometri', 'crs_epsg', 'jumlah_fitur', 'lisensi', 'tanggal_ekstraksi')),
        ('audit.csv', '06_metadata_dan_audit/25_audit_kualitas_data.png',
         ('dataset', 'jumlah_awal', 'geometri_kosong', 'invalid_awal', 'diperbaiki', 'luar_batas', 'jumlah_akhir', 'invalid_akhir')),
    ):
        with (GPKG.parent / filename).open(encoding='utf-8', newline='') as csv_file:
            rows = list(csv.DictReader(csv_file))
        labels = {'geometri_kosong': 'Kosong', 'invalid_awal': 'Invalid awal', 'invalid_akhir': 'Invalid akhir',
                  'jumlah_awal': 'Awal', 'luar_batas': 'Luar', 'jumlah_akhir': 'Akhir',
                  'tanggal_ekstraksi': 'Ekstraksi', 'tipe_geometri': 'Geometri', 'jumlah_fitur': 'Fitur'}
        display = [[labels.get(key, key) for key in fields], *[[row[key] for key in fields] for row in rows]]
        widths = [max(len(row[index]) for row in display) for index in range(len(fields))]
        table = '\n'.join('  '.join(value.ljust(width) for value, width in zip(row, widths)) for row in display)
        show_log('CITY15 | ' + filename, table, target)
    target = ROOT / 'qgis/peta_persebaran_fasilitas.png'
    if not target.exists():
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = 220
        result = QgsLayoutExporter(result_layout).exportToImage(str(target), settings)
        if result != QgsLayoutExporter.Success:
            raise RuntimeError(f'Layout export returned {result}')
    designer = iface.openLayoutDesigner(result_layout)
    QApplication.processEvents()
    capture(designer.window(), '05_hasil_akhir/22_peta_persebaran_fasilitas.png')
    designer.close()
    (LOGS / 'qgis_final_checkpoint.txt').write_text('GeoPackage final dibuka dan layout diekspor di QGIS.\n', encoding='utf-8')


def report_error():
    log(traceback.format_exc())


def wait_for_final():
    try:
        if not all((GPKG.parent / name).is_file() for name in ('city15.gpkg', 'audit.csv', 'metadata.csv')):
            QTimer.singleShot(2500, wait_for_final)
            return
        layers, result_layout = open_layers(raw=False)
        QTimer.singleShot(2300, lambda: protect(final_observe, layers, result_layout))
    except Exception:
        report_error()


def protect(function, *args):
    try:
        function(*args)
    except Exception:
        report_error()


def start():
    iface.mainWindow().showMaximized()
    layers, _ = open_layers(raw=True)
    QTimer.singleShot(2300, lambda: protect(raw_observe, layers))


QTimer.singleShot(1300, lambda: protect(start))
