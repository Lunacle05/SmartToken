import io
import json
import unittest

from llm.adapter import OllamaAdapter, build_messages


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        assert kwargs == dict(tokenize=True, add_generation_prompt=True, enable_thinking=False, return_dict=False)
        return [1] * 49


class AdapterTests(unittest.TestCase):
    def adapter(self, document=None, failure=None):
        def transport(req, timeout):
            self.payload = json.loads(req.data)
            if failure:
                raise failure
            return io.BytesIO(json.dumps(document).encode())
        return OllamaAdapter('http://127.0.0.1:11434', 'qwen3:8b', Tokenizer(), transport=transport)

    def call(self, adapter):
        return adapter.call_llm(model_id='qwen3-8b', messages=[dict(role='user', content='hello')],
                               generation=dict(temperature=.2, max_output_tokens=16),
                               request_id='adapter-test', subtask_id='DIRECT')

    def test_known_usage_and_generation_cap(self):
        adapter = self.adapter(dict(model='qwen3:8b', message={'content':'4'}, done=True,
                                    done_reason='stop', prompt_eval_count=10, eval_count=1))
        receipt = self.call(adapter)
        self.assertEqual(receipt['status'], 'succeeded')
        self.assertEqual((receipt['input_tokens'], receipt['output_tokens']), (10, 1))
        self.assertEqual(self.payload['options']['num_predict'], 16)
        self.assertFalse(self.payload['think'])
        self.assertEqual(adapter.count_input_tokens('qwen3-8b', []), 49)

    def test_truncation_preserves_billed_usage(self):
        receipt = self.call(self.adapter(dict(model='qwen3:8b', message={'content':'partial'},
                          done=True, done_reason='length', prompt_eval_count=10, eval_count=16)))
        self.assertEqual(receipt['error']['code'], 'OUTPUT_TRUNCATED')
        self.assertEqual(receipt['output_tokens'], 16)
        self.assertEqual(receipt['usage_source'], 'provider')

    def test_transport_or_missing_usage_is_unknown(self):
        for adapter in (self.adapter(failure=TimeoutError()), self.adapter(dict(model='qwen3:8b',
                         done=True, done_reason='stop', message={'content':'4'}))):
            receipt = self.call(adapter)
            self.assertEqual(receipt['usage_source'], 'unavailable')
            self.assertIsNone(receipt['input_tokens'])
            self.assertIsNone(receipt['output_tokens'])

    def test_wrong_model_and_nonlocal_origin_are_rejected(self):
        with self.assertRaises(ValueError):
            OllamaAdapter('https://example.com', 'qwen3:8b', Tokenizer())
        with self.assertRaises(ValueError):
            self.adapter().count_input_tokens('other', [])
        receipt = self.call(self.adapter(dict(model='wrong-model', message={'content':'4'},
                         done=True, prompt_eval_count=10, eval_count=1)))
        self.assertEqual(receipt['usage_source'], 'unavailable')

    def test_context_uses_actual_parent_text(self):
        task = dict(instruction='Explain {{T1.output}}', input_refs=['original_prompt', 'T1.output'])
        messages = build_messages(task, {'original_prompt':'Calculate then explain', 'T1.output':'20%'})
        self.assertIn('20%', messages[1]['content'])
        self.assertNotIn('{{', messages[1]['content'])
        self.assertEqual(messages[0]['role'], 'system')
        with self.assertRaises(ValueError):
            build_messages(task, {'original_prompt':'Calculate then explain'})
