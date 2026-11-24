import json
from pathlib import Path
import tempfile
import unittest
from copy import deepcopy
from yjr.src.task_decomposer.evaluate_baselines import run_experiment, tune_thresholds
from yjr.src.task_decomposer.ml_baselines import Classifier, LABELS


class EvaluationTests(unittest.TestCase):
    def test_thresholds_use_validation_only(self):
        class Fixed:
            def predict(self, text):
                return [], dict.fromkeys(LABELS, 0.4 if text == 'positive' else 0.2)
        val = [dict(text='positive', labels=['math'], split='val'), dict(text='negative', labels=['coding'], split='val')]
        thresholds, _ = tune_thresholds(Fixed(), val, grid=(0.25, 0.5))
        self.assertEqual(thresholds['math'], 0.25)
        self.assertEqual(thresholds['agents'], 0.5)
        with self.assertRaises(ValueError):
            tune_thresholds(Fixed(), [dict(val[0], split='test')])

    def test_test_labels_cannot_change_selection(self):
        rows = json.loads(Path('yjr/fixtures/task_labels.synthetic.json').read_text(encoding='utf-8'))
        changed = deepcopy(rows)
        for row in changed:
            if row['split'] == 'test':
                row['labels'] = ['math']
        config = [dict(epochs=3, learning_rate=0.3, balanced=False), dict(epochs=3, learning_rate=0.3, balanced=True)]
        with tempfile.TemporaryDirectory(dir='yjr') as folder:
            a = run_experiment(rows, Path(folder)/'a', synthetic=True, configs=config)
            b = run_experiment(changed, Path(folder)/'b', synthetic=True, configs=config)
            self.assertEqual(a['selected_trial'], b['selected_trial'])
            self.assertEqual(a['trials'], b['trials'])
            self.assertEqual((Path(folder)/'a/classifier.json').read_bytes(), (Path(folder)/'b/classifier.json').read_bytes())
            self.assertNotEqual(a['test'], b['test'])

    def test_balanced_weights_change_imbalanced_training(self):
        rows = [dict(text=f'example {i}', labels=[d]) for i, d in enumerate(LABELS)]
        rows += [dict(text='extra math', labels=['math'])]
        a = Classifier(size=32).fit(rows, epochs=2)
        b = Classifier(size=32).fit(rows, epochs=2, balanced=True)
        self.assertNotEqual(a.weights, b.weights)
