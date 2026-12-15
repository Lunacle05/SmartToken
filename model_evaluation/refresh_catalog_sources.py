"""Explicit network refresh of public scores; reviewed offline snapshots are default."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
from model_evaluation.src.model_catalog.lmspeed import CATEGORIES, extract

ROOT = Path(__file__).parent
SLUGS = ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5',
         'claude-haiku-4-5', 'claude-sonnet-4-5', 'deepseek-v4-1-flash-1017', 'deepseek-v4-pro-0813']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of', required=True, help='retrieval date YYYY-MM-DD')
    args = parser.parse_args()
    def fetch(pair):
        dim, suffix = pair
        url = 'https://lmspeed.net/zh/leaderboard/best-model-for-' + suffix
        response = requests.get(url, timeout=30, headers={'User-Agent': 'SmartToken-catalog-research/1.0'})
        response.raise_for_status()
        return extract(response.text, dim, SLUGS, args.as_of)
    # Independent public read-only requests. Save only after all eight succeed.
    with ThreadPoolExecutor(max_workers=4) as pool:
        snapshots = list(pool.map(fetch, CATEGORIES.items()))
    target = ROOT / 'data' / 'catalog' / 'lmspeed.snapshot.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshots, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({s['dimension']: s['records'] for s in snapshots}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
