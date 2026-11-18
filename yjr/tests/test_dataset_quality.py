import unittest
import json
from pathlib import Path
from yjr.build_dataset_quality import aggregate, record_key


class DatasetQualityTests(unittest.TestCase):
    def test_published_reference_matches_benchmark_counts(self):
        path=Path(__file__).resolve().parents[1]/'data/catalog/qwen3_dataset_quality.json'
        report=json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(report['matched_scores'],report['qwen_population_records'])
        self.assertEqual(report['omitted_records'],[])
        self.assertTrue(report['predictor_weight_match']['matched'])
        for dimension,row in report['dimensions_by_split']['train'].items():
            parts=[b['normalized_splits']['train'] for b in report['benchmarks']
                   if b['dataset'] in row['datasets'] and b['objective_binary']]
            count=sum(p['records'] for p in parts)
            self.assertEqual(count,row['records'])
            if count:
                correct=sum(round(p['score']*p['records']) for p in parts if p['records'])
                self.assertAlmostEqual(correct/count,report['reference_quality_scores'][dimension])
            else:
                self.assertIsNone(report['reference_quality_scores'][dimension])

    def test_split_isolation_and_binary_scoring(self):
        rows=[dict(split='train',dataset='humaneval',dimensions=['coding'],score=1,objective_binary=True),
              dict(split='train',dataset='mbpp',dimensions=['coding'],score=0,objective_binary=True),
              dict(split='train',dataset='arenahard_coding',dimensions=['coding'],score=.5,objective_binary=False),
              dict(split='test',dataset='humaneval',dimensions=['coding'],score=1,objective_binary=True)]
        result=aggregate(rows)
        self.assertEqual(result['train']['coding']['score'],.5)
        self.assertEqual(result['train']['coding']['records'],2)
        self.assertEqual(result['test']['coding']['score'],1)
        self.assertIsNone(result['train']['math']['score'])
        self.assertIsNone(result['valid']['coding']['score'])

    def test_join_uses_token_counts_and_exact_task_text(self):
        self.assertEqual(record_key('math',' task ',' q ',10,20),('math','task','q',10,20))
        self.assertNotEqual(record_key('math','task','q',10,20),record_key('math','task','q',10,21))
