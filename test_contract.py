import asyncio
from demo_input import VALUE


def test_total():
    assert VALUE + 1 <= 3
    assert sum([2, 3]) == 5


async def test_async_total():
    assert await asyncio.sleep(0, result=sum([2, 3])) == 5
