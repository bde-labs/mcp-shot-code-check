import csv
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from mcp_shot_code_check import check_points_rows, format_report, parse_cell
from mcp_shot_code_check.cli import main, read_rows
from mcp_shot_code_check.checker import POINTS_HEADER


def row(pt, first, second='', mid='synthetic', svr='1', winner='1'):
    return [mid, str(pt), '0', '0', '0', '0', '0-0', '1', 'True', svr, first, second, '', winner]


class CheckerTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-m', 'mcp_shot_code_check', *args], capture_output=True, text=True)

    def sample(self, name, code, matches=False):
        args = ['samples/clean.csv', '--matches', f'samples/{name}.csv'] if matches else [f'samples/{name}.csv']
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, Path(f'samples/{name}.expected').read_text(encoding='utf-8'))
        self.assertEqual(result.stderr, '')

    def test_clean_sample_cli(self): self.sample('clean', 0)
    def test_bad_code_sample_cli(self): self.sample('bad_code', 1)
    def test_serve_pair_sample_cli(self): self.sample('serve_pair', 1)
    def test_winner_parity_sample_cli(self): self.sample('winner_parity', 1)
    def test_file_shape_sample_cli(self): self.sample('file_shape', 1)
    def test_short_row_points_sample_cli(self): self.sample('short_row_points', 1)
    def test_undocumented_form_sample_cli(self): self.sample('undocumented_form', 0)
    def test_matches_short_row_sample_cli(self): self.sample('matches_short_row', 1, True)
    def test_matches_bad_format_sample_cli(self): self.sample('matches_bad_format', 1, True)

    def test_cli_exit_2_headers_and_missing_files(self):
        for args in [('samples/wrong_header.csv',), ('samples/clean.csv', '--matches', 'samples/matches_wrong_header.csv'), ('samples/nonexistent.csv',), ('samples/clean.csv', '--matches', 'samples/nonexistent.csv')]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, '')
                self.assertTrue(result.stderr.startswith('error: '))

    def test_cli_missing_and_unknown_options(self):
        for args in [(), ('samples/clean.csv', '--matches'), ('--bad-flag', 'samples/clean.csv'), ('samples/clean.csv', '--match', 'samples/matches_short_row.csv'), ('samples/clean.csv', 'extra')]:
            result = self.run_cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, '')
            self.assertTrue(result.stderr.startswith('error: '))

    def test_strict_grammar_and_disambiguation(self):
        for code in ['6+f2*', '6f2!#', '6f!@', '6f7*', 'cc6+#', '4+w', 'V', 'S', 'R', 'P', 'Q', 'C', '4', '6f2']:
            with self.subTest(code=code):
                parsed = parse_cell(code)
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed.reasons, ())
        for code in ['4@', '5!#', '6f2b37*', '6f72*', '6f++2*', '6f2+', '6f2!', '6f2d', '6f2d@w', '6#n', '6f2-b1*', ' 4*', '4* ']:
            with self.subTest(code=code): self.assertIsNone(parse_cell(code))
        self.assertIsNone(parse_cell('V', True))
        self.assertIsNone(parse_cell('S', True))

    def test_undocumented_form_variants(self):
        cases = [('4;w', 1, 'w', "misplaced ';'"), ('4+;w', 1, 'w', "misplaced ';'"), ('6;f2*', 2, '*', "misplaced ';'"), ('6b29f1+f3i#', 5, '#', "misplaced '+'"), ('4f19f2+b3z1n@', 5, '@', "misplaced '+'"), ('4b37f3+*', 3, '*', "misplaced '+'"), ('4f39b!3d#', 3, '#', "'!' inside rally"), ('6r!3#', 2, '#', "'!' inside rally"), ('4f3!b2*', 3, '*', "'!' inside rally"), ('6f2@d', 2, '@', "reversed ending '@d'"), ('6b3#n', 2, '#', "reversed ending '#n'")]
        for code, shots, ending, reason in cases:
            with self.subTest(code=code):
                parsed = parse_cell(code)
                self.assertIsNotNone(parsed)
                self.assertEqual((parsed.shot_count, parsed.ending, parsed.reasons), (shots, ending, (reason,)))

    def test_serve_pair_and_time_violation_edge_cases(self):
        rows = [row(1, 'V', '6*'), row(2, 'V'), *[row(i+3, c) for i, c in enumerate('SRPQC')], row(8, 'S', '6*'), row(9, '', '6*'), row(10, 'bad', '6*')]
        report = check_points_rows(rows)
        self.assertEqual([f.check for f in report.findings], ['serve-pair', 'serve-pair', 'serve-pair', 'bad-code'])
        self.assertEqual(report.skipped_whole_point, 5)
        self.assertEqual(report.checked_winners, 4)

    def test_skip_counters_pt_repeat_and_empty_match_id(self):
        report = check_points_rows([row(1, '4'), row(2, '6f2'), row(2, 'S'), row(3, 'R'), row(4, 'P'), row(5, 'Q'), row(6, 'C'), row(1, '4*', mid=''), row(7, '4*') + ['extra']])
        self.assertEqual(report.skipped_no_ending, 2)
        self.assertEqual(report.skipped_whole_point, 5)
        self.assertEqual([f.check for f in report.findings], ['file-shape', 'file-shape', 'short-row'])
        self.assertEqual(report.findings[1].match_id, '<unknown>')
        large = '9' * 4301
        following = '1' + '0' * 4301
        report = check_points_rows([row(large, '4*'), row(following, '4*'), row(following, '4*')])
        self.assertEqual(len(report.findings), 2)
        self.assertEqual(report.findings[0].detail, f"Pt expected 1, got '{large}'")
        self.assertEqual(report.findings[1].detail, f"Pt expected {'1' + '0' * 4300 + '1'}, got '{following}'")

    def test_invalid_utf8_empty_csv_and_newline_sanitization(self):
        with patch('pathlib.Path.open', return_value=io.StringIO('')):
            with self.assertRaises(ValueError): read_rows('unused', POINTS_HEADER)
        for exception in [UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid'), csv.Error('invalid CSV')]:
            with patch('mcp_shot_code_check.cli.read_rows', side_effect=exception), patch('sys.stdout', new_callable=io.StringIO) as stdout, patch('sys.stderr', new_callable=io.StringIO) as stderr:
                self.assertEqual(main(['unused']), 2)
                self.assertEqual(stdout.getvalue(), '')
                self.assertTrue(stderr.getvalue().startswith('error: '))
        report = check_points_rows([row('1\n2', '4\r*', mid='a\\b\nc')])
        output = format_report(report)
        self.assertIn(r'a\\b\nc pt 1\n2', output)
        self.assertIn(r"invalid 1st code '4\r*'", output)
        self.assertEqual(len(output.splitlines()), 4)


if __name__ == '__main__':
    unittest.main()
