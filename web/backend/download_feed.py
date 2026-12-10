from collections import OrderedDict
from threading import Lock
from time import monotonic
from uuid import uuid4


class DownloadFeed:
    """Share the downloader snapshot and send each browser changes since its cursor."""

    def __init__(self):
        self._lock = Lock()
        self._refresh_lock = Lock()
        self._epoch = uuid4().hex
        self._revision = 0
        self._history = OrderedDict()
        self._rows = {}
        self._refreshed = None

    def read(self, cursor, fetch):
        with self._refresh_lock:
            now = monotonic()
            if self._refreshed is None or now - self._refreshed >= 1:
                rows = {str(row['id']): {**row, 'id': str(row['id'])}
                        for row in fetch(self._refreshed is not None) if row.get('id') is not None}
                with self._lock:
                    if not self._history or rows != self._rows:
                        self._revision += 1
                        self._rows = {key: self._rows[key] if self._rows.get(key) == row else row
                                      for key, row in rows.items()}
                        self._history[self._cursor()] = self._rows
                        if len(self._history) > 32:
                            self._history.popitem(last=False)
                self._refreshed = monotonic()

        with self._lock:
            previous = self._history.get(cursor)
            reset = previous is None
            previous = previous or {}
            return {
                'cursor': self._cursor(),
                'reset': reset,
                'changed': [row for key, row in self._rows.items() if previous.get(key) != row],
                'removed': [key for key in previous if key not in self._rows],
            }

    def tasks(self, ids):
        with self._lock:
            return [dict(self._rows[key]) for key in ids if key in self._rows]

    def _cursor(self):
        return f'{self._epoch}:{self._revision}'
