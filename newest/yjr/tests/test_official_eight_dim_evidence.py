"""Official research evidence must be complete as a schema, NOT fabricated as scores."""
import json
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy
from yjr.src.model_catalog.official_evidence import DIMENSIONS, load_official_eight_dimension_evidence
from syh.src.reference_model_pool import load_reference_model_pool
from yjr.src.model_catalog.planning_catalog import assess_planning_candidate

ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=ROOT/'yjr/data/catalog/official_eight_dimension_evidence.json'
CONFIG=ROOT/'yjr/configs/models.json'

class OfficialEvidenceTests(unittest.TestCase):
    def test_every_configured_model_has_eight_evidence_slots(self):
        ids=[m['model_id'] for m in json.loads(CONFIG.read_text(encoding='utf-8'))]
        data=load_official_eight_dimension_evidence(EVIDENCE,model_ids=ids)
        self.assertEqual(set(data),set(ids))
        for item in data.values():
            self.assertEqual(set(item['dimensions']),set(DIMENSIONS))
            for v in item['dimensions'].values():
                for b in v['benchmarks']:
                    self.assertFalse(b['eligible_as_yjr_0_100_score'])

    def test_official_raw_measurements_do_not_mutate_yjr_historical_scores(self):
        historical=json.loads(CONFIG.read_text(encoding='utf-8'))
        pool={m['model_id']:m for m in load_reference_model_pool(CONFIG)}
        for before in historical:
            model=pool[before['model_id']]
            self.assertEqual(model['quality_scores'],before['quality_scores'])
            self.assertEqual(set(model['official_dimension_evidence']),set(DIMENSIONS))
            self.assertTrue(model['official_raw_benchmarks_not_routing_scores'])

    def test_flash_with_official_reasoning_score_is_still_provisional(self):
        pool={m['model_id']:m for m in load_reference_model_pool(CONFIG)}
        model=pool['deepseek-flash']
        result=assess_planning_candidate({'dimensions':['reasoning','instruction_following']},
                                         model,200,300,512)
        self.assertEqual(result['status'],'provisional')
        self.assertIn('reasoning',result['missing_dimensions'])
        self.assertIn('reasoning',result['official_raw_evidence_by_dimension'])
        self.assertGreater(result['official_raw_benchmark_coverage'],0)
        self.assertIsNone(result['quality_score'])

    def test_bad_evidence_cannot_be_laundered_as_score(self):
        data=json.loads(EVIDENCE.read_text(encoding='utf-8'))
        ids=list(data['models'])
        first=data['models'][ids[0]]['dimensions']['coding']['benchmarks'][0]
        first['eligible_as_yjr_0_100_score']=True
        with tempfile.TemporaryDirectory() as folder:
            bad=Path(folder)/'bad.json'
            bad.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaises(ValueError):
                load_official_eight_dimension_evidence(bad,model_ids=ids)

if __name__=='__main__':unittest.main()
