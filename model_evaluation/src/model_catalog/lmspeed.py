"""Public HTML table extraction only. No credentials or inference calls.

Use classification V3 cells, never raw benchmark bars or aggregate indices.
"""
import hashlib
from html.parser import HTMLParser
import re

CATEGORIES = dict(agents='agent', coding='coding', reasoning='reasoning', knowledge='knowledge',
                  math='math', multilingual='multilingual', multimodal='multimodal',
                  instruction_following='instruction-following')


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell, self.links = [], None, None, []

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row, self.links = [], []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []
        elif tag == 'a' and self.row is not None:
            self.links.append(dict(attrs).get('href', ''))

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.row is not None and self.cell is not None:
            self.row.append(' '.join(' '.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append((self.row, self.links))
            self.row, self.cell = None, None


def extract(html, dimension, slugs, retrieved_on):
    if dimension not in CATEGORIES:
        raise ValueError('unknown dimension')
    parser = Tables()
    parser.feed(html)
    # Fail rather than accepting a changed table or treating missing scraping as 0.
    if '分类分数 V3' not in html or not any(any('LMSpeed 分类分' in c for c in row) for row, _ in parser.rows):
        raise ValueError('LMSpeed V3 classification table missing or changed')
    records = {}
    for cells, links in parser.rows:
        targets = [slug for slug in slugs if any(link.rstrip('/').endswith('/model/' + slug) for link in links)]
        if not targets:
            continue
        if len(cells) < 6:
            raise ValueError('incomplete model row')
        # Classification score is column 3; ignore every other numeric benchmark.
        match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*±\s*(\d+(?:\.\d+)?)', cells[2])
        rating = next((c for c in cells if c in ('正式评级', '估算', '暂定')), None)
        date_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', cells[-1])
        if rating is None or date_match is None:
            raise ValueError('classification rating/date missing')
        date = '-'.join([date_match[1], date_match[2].zfill(2), date_match[3].zfill(2)])
        for slug in targets:
            if slug in records:
                raise ValueError('duplicate classification row')
            records[slug] = dict(score=float(match[1]) if match else None,
                                 uncertainty_80=float(match[2]) if match else None,
                                 rating=rating, run_date=date)
    return dict(dimension=dimension, source_url='https://lmspeed.net/zh/leaderboard/best-model-for-' + CATEGORIES[dimension],
                retrieved_on=retrieved_on, html_sha256=hashlib.sha256(html.encode()).hexdigest(),
                method='LMSpeed classification V3', scale='0..100; relative cohort score, not success probability',
                records=records)
