import unittest
from syh.src.mocks import load
from syh.src.contracts import ContractError
from yjr.app.components.dag_view import dot_source


class DAGTests(unittest.TestCase):
    def test_valid(self):
        self.assertIn('T1 -> T2', dot_source(load('02_')))

    def test_errors(self):
        for kind in ('cycle', 'missing', 'self', 'refs', 'duplicate', 'labels', 'confidence', 'empty'):
            plan = load('02_')
            a, b = plan['subtasks']
            if kind == 'cycle':
                a['depends_on'] = ['T2']
            elif kind == 'missing':
                b['depends_on'] = ['T99']
            elif kind == 'self':
                a['depends_on'] = ['T1']
            elif kind == 'refs':
                a['input_refs'] = ['T2.output']
            elif kind == 'duplicate':
                b['subtask_id'] = 'T1'
            elif kind == 'labels':
                a['dimensions'] = ['bogus']
            elif kind == 'confidence':
                a['dimension_confidence']['coding'] = 1.1
            else:
                a['instruction'] = ''
            with self.subTest(kind=kind), self.assertRaises(ContractError):
                dot_source(plan)
