from unittest import TestCase
from unittest.mock import Mock, patch

from web.backend.download_feed import DownloadFeed


class DownloadFeedTest(TestCase):
    @patch('web.backend.download_feed.monotonic')
    def test_only_changed_tasks_are_sent_and_old_cursors_can_catch_up(self, clock):
        feed = DownloadFeed()
        fetch = Mock(side_effect=[
            [{'id': 'done', 'progress': 98}, {'id': 'steady', 'progress': 0}],
            [{'id': 'new', 'progress': 0}, {'id': 'steady', 'progress': 0}],
            [{'id': 'new', 'progress': 25}, {'id': 'steady', 'progress': 0}],
        ])
        clock.return_value = 0
        first = feed.read(None, fetch)
        self.assertTrue(first['reset'])
        self.assertEqual(len(first['changed']), 2)
        fetch.assert_called_once_with(False)

        clock.return_value = 2
        second = feed.read(first['cursor'], fetch)
        self.assertFalse(second['reset'])
        self.assertEqual(second['changed'], [{'id': 'new', 'progress': 0}])
        self.assertEqual(second['removed'], ['done'])
        fetch.assert_called_with(True)

        clock.return_value = 4
        catchup = feed.read(first['cursor'], fetch)
        self.assertEqual(catchup['changed'], [{'id': 'new', 'progress': 25}])
        self.assertEqual(catchup['removed'], ['done'])
        self.assertEqual(feed.read(catchup['cursor'], fetch)['changed'], [])
        self.assertEqual(fetch.call_count, 3)

    def test_reset_after_worker_restart_and_use_string_task_ids(self):
        feed = DownloadFeed()
        first = feed.read('old-worker:1', lambda sync: [{'id': 9, 'name': 'movie'}])
        self.assertTrue(first['reset'])
        self.assertEqual(first['changed'], [{'id': '9', 'name': 'movie'}])
        self.assertEqual(feed.tasks(['missing', '9']), [{'id': '9', 'name': 'movie'}])

    @patch('web.backend.download_feed.monotonic')
    def test_failed_fetch_does_not_remove_tasks_or_advance_cursor(self, clock):
        feed = DownloadFeed()
        clock.return_value = 0
        first = feed.read(None, lambda sync: [{'id': 'movie'}])
        clock.return_value = 2

        with self.assertRaises(ConnectionError):
            feed.read(first['cursor'], Mock(side_effect=ConnectionError))

        self.assertEqual(feed.tasks(['movie']), [{'id': 'movie'}])
        self.assertEqual(feed.read(first['cursor'], lambda sync: [{'id': 'movie'}]), {
            'cursor': first['cursor'], 'reset': False, 'changed': [], 'removed': [],
        })
