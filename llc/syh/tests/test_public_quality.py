"""Public evidence is exact-model, benchmark-specific and reference-only."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path
import tempfile
import unittest


def fixture():
    return {
        'schema_version': '1.0',
        'records': [{
            'model_id': 'qwen3-8b', 'source_model_id': 'Qwen/Qwen3-8B',
            'dimension': 'instruction_following', 'benchmark': 'IFEval',
            'metric': 'prompt-level strict accuracy', 'score': 80.0, 'scale_max': 100,
            'source_url': 'https://arxiv.org/html/2505.09388v1',
            'source_revision': 'arxiv:2505.09388v1', 'retrieved_on': '2026-11-21',
            'setting': 'Synthetic test fixture; non-thinking mode.',
            'evidence_status': 'reference_only', 'comparability_group': 'test-ifeval-nonthinking',
            'source_locator': 'synthetic fixture',
            'snapshot_path': 'public_quality_sources/test.html',
            'snapshot_sha256': hashlib.sha256(b'Synthetic test source.').hexdigest(),
        }],
    }


class PublicQualityTests(unittest.TestCase):
    def load(self, registry):
        from syh.src.public_quality import load_public_quality
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'quality.json'
            path.write_text(json.dumps(registry), encoding='utf-8')
            source = Path(directory) / 'public_quality_sources' / 'test.html'
            source.parent.mkdir()
            source.write_bytes(b'Synthetic test source.')
            return load_public_quality(path)

    def test_exact_model_and_dimensions_only_without_alias_fallback(self):
        from syh.src.public_quality import evidence_for
        registry = self.load(fixture())
        self.assertEqual(len(evidence_for(registry, 'qwen3-8b', ['instruction_following'])), 1)
        for model in ('qwen3-14b', 'qwen3-8b-base', 'Qwen3-8B', 'qwen3-8b-awq', 'unknown'):
            with self.subTest(model=model):
                self.assertEqual(evidence_for(registry, model, ['instruction_following']), [])
        self.assertEqual(evidence_for(registry, 'qwen3-8b', ['coding']), [])
        self.assertEqual(evidence_for(registry, 'qwen3-8b', []), [])

    def test_unmatched_source_model_never_attaches_to_a_supported_model(self):
        data = fixture()
        data['records'][0]['source_model_id'] = 'Qwen/Qwen3-14B'
        with self.assertRaises(ValueError):
            self.load(data)
        data['records'][0]['source_model_id'] = 'Qwen/Qwen3-8B'
        data['records'][0]['model_id'] = 'llama-3.1-8b-instruct'
        with self.assertRaises(ValueError):
            self.load(data)

    def test_malformed_scores_and_scales_are_rejected(self):
        cases = [('score', True), ('score', float('nan')), ('score', float('inf')),
                 ('score', -1), ('score', 101), ('score', '80'), ('score', None),
                 ('scale_max', False), ('scale_max', 0), ('scale_max', -100),
                 ('scale_max', float('inf')), ('scale_max', '100'), ('scale_max', 1)]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                data = fixture()
                data['records'][0][field] = value
                with self.assertRaises(ValueError):
                    self.load(data)

    def test_missing_or_invalid_provenance_is_rejected(self):
        for field in ('source_url', 'source_revision', 'retrieved_on', 'setting',
                      'metric', 'comparability_group', 'source_model_id',
                      'source_locator', 'snapshot_sha256', 'snapshot_path'):
            with self.subTest(missing=field):
                data = fixture()
                del data['records'][0][field]
                with self.assertRaises(ValueError):
                    self.load(data)
        cases = [('source_url', 'http://arxiv.org/html/2505.09388v1'),
                 ('source_url', 'https://attacker.example/qwen3'),
                 ('source_url', 'https://arxiv.org@attacker.example/report'),
                 ('source_url', 'https://arxiv.org/html/2505.09388v1\n'),
                 ('source_revision', 'main'), ('retrieved_on', '2026-02-30'),
                 ('source_revision', 'invented-revision'),
                 ('source_revision', 'arxiv:2505.09388v2'),
                 ('retrieved_on', '20261121'), ('snapshot_path', '../secret'),
                 ('snapshot_sha256', 'not-a-digest'), ('setting', ''),
                 ('evidence_status', 'quality_guaranteed'), ('dimension', 'creative_writing')]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                data = fixture()
                data['records'][0][field] = value
                with self.assertRaises(ValueError):
                    self.load(data)

    def test_content_revision_hash_must_match_snapshot_hash(self):
        data = fixture()
        data['records'][0].update(
            model_id='llama-3.1-8b-instruct', source_model_id='meta-llama/Llama-3.1-8B-Instruct',
            source_url='https://raw.githubusercontent.com/meta-llama/llama-models/main/models/llama3_1/MODEL_CARD.md',
            source_revision='sha256:' + 'b' * 64)
        with self.assertRaises(ValueError):
            self.load(data)

    def test_corrupted_or_missing_snapshot_fails_closed(self):
        from syh.src.public_quality import load_public_quality
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'quality.json'
            path.write_text(json.dumps(fixture()), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_public_quality(path)
            source = Path(directory) / 'public_quality_sources' / 'test.html'
            source.parent.mkdir()
            source.write_bytes(b'Corrupted evidence content.')
            with self.assertRaises(ValueError):
                load_public_quality(path)

    def test_distinct_cohorts_remain_separate_without_normalization(self):
        from syh.src.public_quality import evidence_for
        data = fixture()
        other = deepcopy(data['records'][0])
        other.update(score=.72, scale_max=1, setting='Separate test cohort.',
                     comparability_group='other-cohort')
        data['records'].append(other)
        registry = self.load(data)
        result = evidence_for(registry, 'qwen3-8b', ['instruction_following'])
        self.assertEqual([r['score'] for r in result], [80.0, .72])
        self.assertEqual([r['scale_max'] for r in result], [100, 1])
        self.assertTrue(all(r['evidence_status'] == 'reference_only' for r in result))
        result[0]['score'] = 0
        self.assertEqual(registry['records'][0]['score'], 80.0)

    def test_incompatible_records_cannot_share_a_comparability_group(self):
        for change in ({'metric': 'loose accuracy'}, {'scale_max': 1000},
                       {'setting': 'Different decoding.'}, {'benchmark': 'MMLU'}):
            with self.subTest(change=change):
                data = fixture()
                other = deepcopy(data['records'][0])
                other.update(change)
                data['records'].append(other)
                with self.assertRaises(ValueError):
                    self.load(data)

    def test_duplicate_and_malformed_registry_rejected(self):
        data = fixture()
        data['records'].append(deepcopy(data['records'][0]))
        for invalid in (data, [], {'records': []}, {'schema_version': '1.0', 'records': {}},
                        {'schema_version': '1.0', 'records': [None]}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.load(invalid)

    def test_shipped_registry_retains_auditable_exact_model_evidence(self):
        from syh.src.public_quality import DEFAULT_PATH, evidence_for, load_public_quality
        registry = load_public_quality()
        self.assertGreater(len(registry['records']), 0)
        for row in registry['records']:
            with self.subTest(source=row['snapshot_path']):
                source = DEFAULT_PATH.parent / row['snapshot_path']
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row['snapshot_sha256'])
                self.assertEqual(row['evidence_status'], 'reference_only')
        qwen = evidence_for(registry, 'qwen3-8b', ['instruction_following'])
        self.assertEqual({r['score'] for r in qwen}, {83.0, 85.0})
        self.assertEqual(len({r['comparability_group'] for r in qwen}), 2)
        for model in ('deepseek-r1-distill-qwen-7b', 'deephermes-3-llama-3-8b-preview'):
            self.assertEqual(evidence_for(registry, model, ['instruction_following']), [])
        self.assertTrue(all(r['benchmark'] == 'IFEval' for r in qwen))

    def test_empty_registry_and_absent_dimensions_keep_quality_unknown(self):
        from syh.src.public_quality import evidence_for
        registry = self.load({'schema_version': '1.0', 'records': []})
        self.assertEqual(evidence_for(registry, 'qwen3-8b', ['math']), [])
        self.assertEqual(evidence_for(None, 'qwen3-8b', ['instruction_following']), [])


if __name__ == '__main__':
    unittest.main()
