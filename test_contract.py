import asyncio


def test_total():
    assert sum([2, 3]) == 5


async def test_async_total():
    assert await asyncio.sleep(0, result=sum([2, 3])) == 5
