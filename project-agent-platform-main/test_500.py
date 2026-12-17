import httpx
import asyncio

async def main():
    async with httpx.AsyncClient() as client:
        r = await client.get('http://localhost:8000/admin/plugins')
        print(r.status_code)
        print(r.text)

asyncio.run(main())
