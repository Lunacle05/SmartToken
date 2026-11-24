"""Exact-version, locked external evidence: no score laundering or alias guessing."""
import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from copy import deepcopy

from yjr.src.model_catalog.epoch_ai_scorecard import load_epoch_ai_scorecard
from syh.src.reference_model_pool import load_reference_model_pool
from yjr.src.model_catalog.planning_catalog import assess_planning_candidate

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'yjr/configs/models.json'
LEDGER = ROOT / 'yjr/data/catalog/epoch_ai_exact_version_2026_11_23.json'
PIN = ROOT / 'yjr/configs/epoch_ai_evidence_policy.json'

class EpochEvidenceTests(unittest.TestCase):
    def test_six_matched_scorecard_dimensions_and_alias_dated_issue(self):
        ids = [m['model_id'] for m in json.loads(CATALOG.read_text(encoding='utf-8'))]
        source = load_epoch_ai_scorecard(LEDGER, model_ids=ids, pin_file=PIN)
        covered = [(model,dim) for model,record in source.items()
                   for dim,items in record['dimensions'].items() if items]
        self.assertEqual(len(covered), 6)
        self.assertEqual(source['deepseek-flash']['dimensions']['math'][0]['value'], 99)
        self.assertEqual(source['claude-sonnet-4-5-20250929']['dimensions']['knowledge'][0]['value'], 31)
        self.assertEqual(source['claude-haiku-4-5-20251001']['match_status'],'catalog_alias_release_date_conflict')
        self.assertFalse(any(source['claude-haiku-4-5-20251001']['dimensions'].values()))

    def test_bad_source_is_rejected_without_modifying_genuine_lock(self):
        ledger = json.loads(LEDGER.read_text(encoding='utf-8'))
        ledger['models']['deepseek-flash']['dimensions']['math'][0]['eligible_as_yjr_0_100_score'] = True
        with tempfile.TemporaryDirectory() as folder:
            corrupt = Path(folder) / 'corrupt.json'
            pin = Path(folder) / 'pin.json'
            raw = json.dumps(ledger).encode('utf-8')
            corrupt.write_bytes(raw)
            # Even if an attacker regenerates the checksum, metadata validation must fail.
            pin.write_text(json.dumps({'dataset_id':ledger['dataset_id'],'sha256':sha256(raw).hexdigest()}))
            with self.assertRaisesRegex(ValueError,'threshold'):
                load_epoch_ai_scorecard(corrupt,model_ids=list(ledger['models']),pin_file=pin)

    def test_research_score_does_not_qualify_yjr(self):
        pool={m['model_id']:m for m in load_reference_model_pool(CATALOG)}
        result=assess_planning_candidate({'dimensions':['math']},pool['deepseek-flash'],200,100,512)
        self.assertIn(result['status'],('provisional','unscored'))
        self.assertEqual(result['epoch_source_native_evidence_by_dimension']['math'][0]['value'],99)
        self.assertIsNone(result['quality_score'])

    def test_primary_multilingual_ratio_is_not_absolute_accuracy(self):
        pool={m['model_id']:m for m in load_reference_model_pool(CATALOG)}
        values={mid: pool[mid]['official_dimension_evidence']['multilingual']['benchmarks'][0]
                for mid in ('claude-opus-5-5','claude-sonnet-5-5','claude-haiku-5-5')}
        self.assertEqual([v['value'] for v in values.values()],[99.3,98.5,97.7])
        self.assertTrue(all('vs same-model English ratio' in v['benchmark'] for v in values.values()))
        self.assertTrue(all(v['eligible_as_yjr_0_100_score'] is False for v in values.values()))
