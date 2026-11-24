"""Route topology cannot override evidence, feasibility or price."""
from copy import deepcopy
import unittest
from pathlib import Path
from syh.src.reference_model_pool import load_reference_model_pool
from syh.src.planning_allocator import build_planning_routes
from syh.tests.test_planning_only_routing import request, plan, predictions
ROOT = Path(__file__).resolve().parents[2]

class RouteObjectiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_reference_model_pool(ROOT / 'yjr/configs/models.json')

    def _routes(self, p, model_pool=None):
        return build_planning_routes(request(), p, predictions(), model_pool or self.models,
                                     baseline_model_id='qwen3-8b')

    def test_same_unverified_evidence_direct_cheaper_no_forced_split(self):
        p = plan()
        for task in [p['direct_task'], *p['subtasks']]:
            task['dimensions'] = ['knowledge']
        result = self._routes(p)
        self.assertTrue(all(row['route']['plan_type'] == 'direct' for row in result['recommendations']))
        self.assertTrue(all(row['route']['quality_evidence_status'] == 'incomplete' for row in result['recommendations']))

    def test_direct_infeasible_split_remains_available(self):
        p = plan()
        p['direct_task']['dimensions'] = ['multimodal']
        p['subtasks'][0]['dimensions'] = ['reasoning']
        p['subtasks'][1]['dimensions'] = ['knowledge']
        text_only = deepcopy(self.models)
        for model in text_only:
            model['input_modalities'] = ['text']
        result = self._routes(p, text_only)
        self.assertTrue(all(row['route']['plan_type'] == 'split' for row in result['recommendations']))
        self.assertTrue(all(row['route']['model_quality_claim'] == 'research_planning_only_quality_not_certified'
                            for row in result['recommendations']))
