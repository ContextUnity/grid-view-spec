"""Pytest plugin: run one part of the tests (SHARD=index/count), at most 60 s for each test."""

import os
import signal
from collections.abc import Generator

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    index, count = map(int, os.environ.get("SHARD", "0/1").split("/"))
    items[:] = items[index::count]


def _late(*_: object) -> None:
    raise TimeoutError("the test took over 60 s")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, None, None]:
    signal.signal(signal.SIGALRM, _late)
    signal.alarm(60)
    yield
    signal.alarm(0)
