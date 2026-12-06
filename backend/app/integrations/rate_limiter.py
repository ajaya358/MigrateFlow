from collections import deque
from threading import Lock
from time import monotonic, sleep


class RateLimiter:
    def __init__(self, limit=5, clock=monotonic, wait=sleep):
        self.limit = limit
        self.clock = clock
        self.wait = wait
        self.calls = deque()
        self.lock = Lock()

    def acquire(self):
        while True:
            with self.lock:
                now = self.clock()
                while self.calls and self.calls[0] + 1 <= now:
                    self.calls.popleft()
                if len(self.calls) < self.limit:
                    self.calls.append(now)
                    return
                delay = self.calls[0] + 1 - now
            self.wait(delay)
