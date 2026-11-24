import unittest
from fastapi.testclient import TestClient
from syh.app.api import create_app


class BodyLimitTests(unittest.TestCase):
    def test_large_declared_body_is_rejected_before_endpoint(self):
        client=TestClient(create_app(execution_enabled=False))
        result=client.post('/api/v1/recommendations',content=b'{}',
                           headers={'Content-Length':str(13*1024*1024)})
        self.assertEqual(result.status_code,413)
        self.assertEqual(result.json()['error']['code'],'REQUEST_TOO_LARGE')

    def test_streamed_body_is_bounded_without_content_length(self):
        client=TestClient(create_app(execution_enabled=False))
        result=client.post('/api/v1/recommendations',content=iter([b' '*1024*1024]*13),
                           headers={'Content-Type':'application/json'})
        self.assertEqual(result.status_code,413)


if __name__=='__main__':unittest.main()
