"""Bound recommendation JSON bytes before FastAPI decodes or parses files."""
from fastapi.responses import JSONResponse


class RecommendationBodyLimit:
    def __init__(self,app,max_bytes=12*1024*1024):
        self.app,self.max_bytes=app,max_bytes

    async def __call__(self,scope,receive,send):
        if (scope['type']!='http' or scope.get('method')!='POST'
                or scope.get('path')!='/api/v1/recommendations'):
            return await self.app(scope,receive,send)
        async def reject():
            response=JSONResponse(status_code=413,content=dict(error=dict(
                code='REQUEST_TOO_LARGE',message='Recommendation JSON exceeds the 12 MiB limit')))
            await response(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try:declared=int(headers.get(b'content-length',b'0'))
        except ValueError:declared=0
        if declared>self.max_bytes:return await reject()
        body=bytearray()
        while True:
            message=await receive()
            if message['type']=='http.disconnect':return
            chunk=message.get('body',b'')
            if len(body)+len(chunk)>self.max_bytes:return await reject()
            body.extend(chunk)
            if not message.get('more_body',False):break
        delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return dict(type='http.request',body=bytes(body),more_body=False)
            return await receive()
        await self.app(scope,replay,send)
