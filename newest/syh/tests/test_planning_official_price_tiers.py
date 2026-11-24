"""Prompt-length price tiers remain provider-sourced and auditable in planning."""
import unittest
from decimal import Decimal
from pathlib import Path
from syh.src.planning_allocator import _rates, _usd, build_planning_routes
from syh.src.reference_model_pool import load_reference_model_pool
from syh.tests.test_planning_only_routing import request, plan, predictions

ROOT=Path(__file__).resolve().parents[2]


class OfficialPriceTierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool=load_reference_model_pool(ROOT/'yjr/configs/models.json')
        cls.model=next(m for m in cls.pool if m['model_id']=='claude-haiku-5-5')

    def test_haiku_55_small_prompt_uses_published_low_rate(self):
        self.assertEqual(_rates(self.model, prompt_tokens=100000),(0.1,0.5))
        self.assertEqual(_usd(200,100,self.model),Decimal('0.00007'))
        self.assertEqual(_rates(self.model,prompt_tokens=100001),(0.5,2.5))

    def test_candidate_audit_shows_effective_rates(self):
        out=build_planning_routes(request(),plan(),predictions(),self.pool,
                                  baseline_model_id='qwen3-8b')
        audit=out['candidate_model_evidence_by_plan_type']['direct']['DIRECT']
        row=next(c for c in audit if c['model_id']=='claude-haiku-5-5')
        self.assertEqual(row['input_usd_per_1m'],0.1)
        self.assertEqual(row['output_usd_per_1m'],0.5)
        self.assertAlmostEqual(row['estimated_cost_usd'],0.00007)
        self.assertTrue(row['price_tier_applied'])
        self.assertIn('reasoning',row['official_raw_evidence_by_dimension'])


if __name__=='__main__':unittest.main()
