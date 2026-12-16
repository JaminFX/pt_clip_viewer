import unittest
from unittest.mock import Mock
import pt_clip_viewer as viewer


def clip(start, end):
    return {'start': f'00:00:{start:02d}:00', 'end': f'00:00:{end:02d}:00'}


class CopyMergeTests(unittest.TestCase):
    def setUp(self):
        # Use production methods without creating a window or touching clipboard.
        self.app = object.__new__(viewer.App)
        self.app.tracks = [
            {'track_name': 'Reading_1', 'clips': [clip(3, 4), clip(0, 1), clip(1, 2), clip(0, 1)]},
            {'track_name': '回答', 'clips': [clip(2, 3), clip(0, 1)]},
        ]
        self.app.selected_set = {0}
        self.app.view_idx = 0
        self.app._smart_merge_ask = Mock(get=Mock(return_value=True))
        self.app._reading_merge_ask = Mock(get=Mock(return_value=True))
        self.app._show_merge_dialog = Mock(return_value='merge')
        self.app._notify_duplicates = Mock()
        self.app._set_preview = Mock()
        self.app._do_copy = Mock()
        self.app.copy_single_btn = self.app.copy_sel_btn = self.app.copy_all_btn = None

    def output(self, route):
        getattr(self.app, route)()
        text = self.app._do_copy.call_args.args[0]
        self.app._set_preview.assert_called_with(text)
        return text

    def test_single_selection_checks_both_merge_types(self):
        self.assertEqual(self.output('_copy_selected'), '00:00:00:00-00:00:04:00')
        self.assertEqual([c.args[0] for c in self.app._show_merge_dialog.call_args_list], ['adjacent', 'gap'])
        self.app._notify_duplicates.assert_called_once_with(1, '复制所选轨道')

    def test_all_and_multiple_selection_keep_names_and_duplicate_times_across_tracks(self):
        self.app.selected_set = {1, 0}
        expected = 'Reading_1：\n00:00:00:00-00:00:04:00\n\n回答：\n00:00:00:00-00:00:01:00\n00:00:02:00-00:00:03:00'
        for route in ('_copy_selected', '_copy_all'):
            with self.subTest(route=route):
                self.assertEqual(self.output(route), expected)

    def test_keep_decisions_remain_independent(self):
        for adjacent, gap, expected in [
            ('keep', 'keep', '00:00:00:00-00:00:01:00\n00:00:01:00-00:00:02:00\n00:00:03:00-00:00:04:00'),
            ('merge', 'keep', '00:00:00:00-00:00:02:00\n00:00:03:00-00:00:04:00'),
            ('keep', 'merge', '00:00:00:00-00:00:01:00\n00:00:01:00-00:00:04:00'),
        ]:
            with self.subTest(adjacent=adjacent, gap=gap):
                self.app._show_merge_dialog.side_effect = lambda kind, n: adjacent if kind == 'adjacent' else gap
                self.assertEqual(self.output('_copy_selected'), expected)

    def test_automatic_preferences_for_all_copy_routes(self):
        self.app._smart_merge_ask.get.return_value = False
        self.app._reading_merge_ask.get.return_value = False
        for route in ('_copy_single', '_copy_selected', '_copy_all'):
            self.assertIn('00:00:00:00-00:00:04:00', self.output(route))
        self.app._show_merge_dialog.assert_not_called()

    def test_empty_tracks_and_no_selection(self):
        self.app.selected_set.clear()
        self.app._copy_selected()
        self.app._do_copy.assert_not_called()
        self.app.tracks[0]['clips'] = []
        self.assertEqual(self.app._tracks_to_text([0, 1], 'test'), '回答：\n00:00:00:00-00:00:01:00\n00:00:02:00-00:00:03:00')


if __name__ == '__main__':
    unittest.main(verbosity=2)
