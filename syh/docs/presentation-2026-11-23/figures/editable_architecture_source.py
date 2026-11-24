"""Convert the diagram's vector primitives to editable presentation source data."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont('DiagramBold', 'C:/Windows/Fonts/arialbd.ttf'))
root = ET.parse(sys.argv[1]).getroot()
elements = []
for element in root:
    kind = element.tag.rsplit('}', 1)[-1]
    data = dict(element.attrib)
    if kind == 'text':
        data['text'] = element.text or ''
        if not data['text']:
            continue
        data['textWidth'] = pdfmetrics.stringWidth(data['text'], 'DiagramBold', float(data['font-size']))
    elif kind == 'rect' and data.get('x') == '0' and data.get('y') == '0':
        continue
    data['kind'] = kind
    elements.append(data)
Path(sys.argv[2]).write_text(json.dumps(elements), encoding='utf-8')
