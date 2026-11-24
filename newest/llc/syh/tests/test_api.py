import unittest
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.mocks import load, mock_service


class APITests(unittest.TestCase):
    def test_original_request_schema_and_five_mock_prompts(self):
        service = mock_service()
        client = TestClient(create_app(service))
        for i, prompt in enumerate(['计算销售增长率并解释', '写排序函数并给中文解释', '计算复利并总结', '比较两种算法并翻译', '计算平均值并说明']):
            r = load('01_'); r.update(request_id=f'mock-{i}', original_prompt=prompt)
            # Synthetic plans remain explicitly test doubles, no claim of ML inference.
            original = service.analyze
            def analyze(req, fn=original):
                p = fn(req)
                p['direct_task']['instruction'] = req['original_prompt']
                p['subtasks'][0]['instruction'] = req['original_prompt']
                return p
            service.analyze = analyze
            response = client.post('/api/v1/run', json=r)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['status'], 'completed')
            self.assertEqual(response.json()['request_id'], f'mock-{i}')

    def test_invalid_request_and_unconfigured_real_entrypoint(self):
        client = TestClient(create_app())
        self.assertEqual(client.post('/api/v1/run', json={}).status_code, 422)
        response = client.post('/api/v1/run', json=load('01_'))
        self.assertEqual(response.status_code, 503)


if __name__ == '__main__':
    unittest.main()
