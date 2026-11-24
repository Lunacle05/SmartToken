"""Remove exporter grouping locks and create native editable module groups."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
NS = {'p': P, 'a': A}
SCALE = 9525


def bounds(shape):
    transform = shape.find('p:spPr/a:xfrm', NS)
    if transform is None:
        return None
    offset, extent = transform.find('a:off', NS), transform.find('a:ext', NS)
    if offset is None or extent is None:
        return None
    return tuple(int(value) / SCALE for value in (offset.get('x'), offset.get('y'), extent.get('cx'), extent.get('cy')))


def group(tree, label, region, next_id):
    x, y, w, h = region
    chosen = []
    for shape in tree:
        box = bounds(shape)
        if box is None:
            continue
        sx, sy, sw, sh = box
        if sx >= x - 8 and sy >= y - 8 and sx + sw <= x + w + 8 and sy + sh <= y + h + 8:
            chosen.append(shape)
    if len(chosen) < 2:
        raise ValueError(f'Insufficient shapes for {label}: {len(chosen)}')
    boxes = [bounds(shape) for shape in chosen]
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, bottom = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    native_group = ET.Element(f'{{{P}}}grpSp')
    nonvisual = ET.SubElement(native_group, f'{{{P}}}nvGrpSpPr')
    ET.SubElement(nonvisual, f'{{{P}}}cNvPr', id=str(next_id), name=label)
    ET.SubElement(nonvisual, f'{{{P}}}cNvGrpSpPr')
    ET.SubElement(nonvisual, f'{{{P}}}nvPr')
    properties = ET.SubElement(native_group, f'{{{P}}}grpSpPr')
    transform = ET.SubElement(properties, f'{{{A}}}xfrm')
    for tag, values in [('off', {'x': left, 'y': top}), ('ext', {'cx': right-left, 'cy': bottom-top}),
                        ('chOff', {'x': left, 'y': top}), ('chExt', {'cx': right-left, 'cy': bottom-top})]:
        ET.SubElement(transform, f'{{{A}}}{tag}', **{key: str(round(value*SCALE)) for key, value in values.items()})
    index = min(tree.index(shape) for shape in chosen)
    for shape in chosen:
        native_group.append(shape)
    tree.insert(index, native_group)
    return len(chosen)


architecture_regions = []
for x, label in [(80, 'Task Planning'), (550, 'Resource Estimates'), (1020, 'Route Optimization'), (1490, 'Workflow Delivery')]:
    architecture_regions.append((label, (x, 390, 350, 220)))
for x, label in [(80, 'Task Dependencies'), (550, 'Model References'), (1020, 'Plan Snapshots'), (1490, 'Model Adapter')]:
    architecture_regions.append((label, (x, 800, 350, 100)))
for x, label in [(285, 'COST'), (825, 'BALANCED'), (1365, 'QUALITY')]:
    architecture_regions.append((label, (x, 646, 450, 69)))

dfd_regions = [('User input', (50, 265, 230, 135)), ('User selection', (50, 675, 230, 135)),
               ('D1 Model Catalog', (850, 65, 730, 85)), ('D2 Saved Plan', (1620, 465, 270, 100)),
               ('E2 Model Service', (1690, 660, 210, 145))]
for x, y, label in [(420,245,'1.0 Plan Tasks'), (850,245,'2.0 Estimate Resources'),
                     (1280,245,'3.0 Optimize Routes'), (1280,650,'4.0 Deliver Route'), (850,650,'5.0 Compile Results')]:
    dfd_regions.append((label, (x,y,300,175)))

source, output = map(Path, sys.argv[1:3])
visual_regions=[('USER workflow',(50,68,1830,140))]
for x,label in [(50,'Task Planning'),(520,'Resource Estimates'),(990,'Route Optimization'),(1460,'Workflow Delivery')]:
    visual_regions.append((label,(x,365,420,535)))
for x,label in [(50,'Task Dependencies'),(520,'Model References'),(990,'Plan Snapshots'),(1460,'Model Adapter')]:
    visual_regions.append((label,(x,967,420,76)))
with ZipFile(source) as archive, ZipFile(output, 'w', ZIP_DEFLATED) as result:
    for item in archive.infolist():
        data = archive.read(item.filename)
        if item.filename.startswith('ppt/slides/slide') and item.filename.endswith('.xml'):
            root = ET.fromstring(data)
            for element in root.iter():
                element.attrib.pop('noGrp', None)
                element.attrib.pop('noUngrp', None)
            tree = root.find('p:cSld/p:spTree', NS)
            ids = [int(e.get('id')) for e in root.findall('.//p:cNvPr', NS)]
            research_regions=[('Input',(30,65,230,870)),('ML',(310,65,450,870)),('DL',(810,65,640,870)),('Optimization',(1500,65,390,900))]
            technical_regions=[('Input',(25,70,185,884)),('ML planning',(250,70,400,884)),('DL estimates',(700,70,455,884)),('Optimization',(1205,70,420,884)),('Delivery',(1675,70,215,884))]
            if '--refined' in sys.argv:
                technical_regions=[('Input',(25,70,185,898)),('ML planning',(240,70,420,898)),('DL estimates',(700,70,455,898)),('Optimization',(1195,70,455,898)),('Delivery',(1675,70,215,898))]
            regions = technical_regions if '--technical' in sys.argv else research_regions if '--research' in sys.argv else visual_regions if '--visual' in sys.argv else architecture_regions if item.filename.endswith('slide1.xml') else dfd_regions
            next_id = max(ids) + 1
            for label, region in regions:
                group(tree, label, region, next_id)
                next_id += 1
            data = ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
        result.writestr(item, data)
print(output)
