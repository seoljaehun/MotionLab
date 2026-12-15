"""다른 스레드가 깨울 수 있는 시간 제한 대기. 벽시계가 아니라 단조 시계를 따른다."""

from __future__ import annotations

import os
import select

__all__ = ["Wakeup"]


class Wakeup:
    """A wakeup that other threads can set, waited for on the monotonic clock.

    ``threading`` waits with a timeout may follow the wall clock (Python built without ``sem_clockwait``). WSL2 steps
    that clock back by seconds, which delayed pings past ``timeout_s`` and dropped healthy connections.
    """

    def __init__(self) -> None:
        self._fd = os.eventfd(0, os.EFD_NONBLOCK | os.EFD_CLOEXEC)
        self._poller = select.poll()
        self._poller.register(self._fd, select.POLLIN)

    def set(self) -> None:
        os.eventfd_write(self._fd, 1)

    def wait(self, timeout_s: float) -> bool:
        """Return whether it was set, and clear it."""
        if not self._poller.poll(max(0.0, timeout_s) * 1000):
            return False
        os.eventfd_read(self._fd)
        return True

    def close(self) -> None:
        os.close(self._fd)
