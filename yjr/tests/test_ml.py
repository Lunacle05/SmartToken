import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from yjr.src.task_decomposer.ml_baselines import Classifier, LABELS, validate_dataset, evaluate


class MLTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path('yjr/fixtures/task_labels.synthetic.json').read_text(encoding='utf-8'))

    def test_training_inference_reload(self):
        splits = validate_dataset(self.rows)
        model = Classifier(size=256).fit(splits['train'], epochs=10)
        text = '编写Python代码调试函数'
        self.assertEqual(set(model.predict(text)[1]), set(LABELS))
        self.assertEqual(model.weights, Classifier(size=256).fit(splits['train'], epochs=10).weights)
        with tempfile.TemporaryDirectory(dir='yjr') as folder:
            path = Path(folder) / 'model.json'
            model.save(path)
            self.assertEqual(model.predict(text), Classifier.load(path).predict(text))
        metric = evaluate(model, splits['test'])
        self.assertTrue(0 <= metric['macro_f1'] <= 1)
        self.assertEqual(metric['n'], 16)

    def test_leakage_and_invalid_samples(self):
        for key in ('group_id', 'id', 'text'):
            rows = deepcopy(self.rows)
            rows[-1][key] = rows[0][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_dataset(rows)
        rows = deepcopy(self.rows)
        rows[-1]['text'] = '  ' + rows[0]['text'].upper() + '\n'
        with self.assertRaises(ValueError):
            validate_dataset(rows)
        for bad in ([], ['bogus'], ['math', 'math']):
            rows = deepcopy(self.rows)
            rows[0]['labels'] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_dataset(rows)
        for rows in ([], self.rows[:40], [dict(self.rows[0], text=' ')], [dict(self.rows[0], split='other')]):
            with self.assertRaises(ValueError):
                validate_dataset(rows)
        rows = deepcopy(self.rows)
        rows[-1]['group_id'] = ' ' + rows[0]['group_id']
        with self.assertRaises(ValueError):
            validate_dataset(rows)

    def test_missing_training_class(self):
        rows = deepcopy(self.rows)
        for row in rows:
            row['labels'] = ['math']
        with self.assertRaises(ValueError):
            validate_dataset(rows)

    def test_f1_against_hand_calculation_and_empty_prediction(self):
        class Fixed:
            def predict(self, text):
                return (['math', 'coding'] if text == 'one' else []), {}
        report = evaluate(Fixed(), [dict(text='one', labels=['math']), dict(text='two', labels=['math'])])
        self.assertAlmostEqual(report['micro_f1'], 0.5)  # TP=1 FP=1 FN=1
        self.assertAlmostEqual(report['macro_f1'], (2/3)/8)
        self.assertEqual(report['empty_predictions'], 1)
        with self.assertRaises(ValueError):
            evaluate(Fixed(), [])
        with self.assertRaises(ValueError):
            Classifier().predict(' ')
        with self.assertRaises(ValueError):
            Classifier(thresholds={'math': float('nan')})
