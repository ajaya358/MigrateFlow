import asyncio

import httpx


class MockTransport(httpx.BaseTransport):
    """Send the synchronous client's requests through the simulator's ASGI routes."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    def handle_request(self, request):
        async def send():
            transport = httpx.ASGITransport(app=self.asgi_app)
            async with httpx.AsyncClient(transport=transport) as client:
                forwarded = client.build_request(
                    request.method, request.url, headers=request.headers, content=request.read(),
                )
                result = await client.send(forwarded)
                return httpx.Response(
                    result.status_code, headers=result.headers, content=result.content,
                )

        return asyncio.run(send())
