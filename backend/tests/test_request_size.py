import asyncio

import pytest

from finance_overview.request_size import RequestSizeLimit

LIMIT = 10


def send_chunks(chunks: list[bytes]) -> tuple[list[int], bytes, int]:
    """Statuses sent, the body the app got, and the chunks left unread."""
    pending = [
        {"type": "http.request", "body": chunk, "more_body": number < len(chunks) - 1}
        for number, chunk in enumerate(chunks)
    ]
    statuses: list[int] = []
    received = bytearray()

    async def app(scope, receive, send) -> None:
        received.extend((await receive())["body"])

    async def receive() -> dict:
        return pending.pop(0)

    async def send(message: dict) -> None:
        if "status" in message:
            statuses.append(message["status"])

    scope = {"type": "http", "headers": []}
    asyncio.run(RequestSizeLimit(app, LIMIT)(scope, receive, send))
    return statuses, bytes(received), len(pending)


def test_body_up_to_the_limit_reaches_the_app_in_one_piece() -> None:
    assert send_chunks([b"01234", b"56789"]) == ([], b"0123456789", 0)


@pytest.mark.parametrize("chunks", [[b"x" * 11], [b"x" * 6] * 5])
def test_larger_body_is_read_to_its_end_and_refused(chunks: list[bytes]) -> None:
    # A client that is still sending would not receive an earlier answer.
    assert send_chunks(chunks) == ([413], b"", 0)
