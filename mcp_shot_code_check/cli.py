"""Command line entry point."""
import argparse
import csv
import sys
from pathlib import Path
from .checker import POINTS_HEADER, MATCHES_HEADER, check_points_rows, check_matches_rows, format_report


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, f'error: {message}\n')


def read_rows(path: str, header: list[str]) -> list[list[str]]:
    with Path(path).open('r', encoding='utf-8', newline='') as source:
        reader = csv.reader(source, strict=True)
        actual = next(reader, None)
        if actual is None:
            raise ValueError(f'empty file: {path}')
        if actual != header:
            raise ValueError(f'header mismatch: {path}')
        return list(reader)


def main(argv: list[str] | None = None) -> int:
    parser = Parser(prog='mcp-shot-code-check', allow_abbrev=False)
    parser.add_argument('points_file')
    parser.add_argument('--matches')
    args = parser.parse_args(argv)
    try:
        points = read_rows(args.points_file, POINTS_HEADER)
        matches = read_rows(args.matches, MATCHES_HEADER) if args.matches is not None else None
        report = check_points_rows(points)
        if matches is not None:
            check_matches_rows(matches, report)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(format_report(report), end='')
    return 1 if any(f.check != 'undocumented-form' for f in report.findings) else 0
