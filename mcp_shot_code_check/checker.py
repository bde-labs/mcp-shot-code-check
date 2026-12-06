"""Validation and report formatting for point and match rows."""
from dataclasses import dataclass, field
from typing import Iterable
from .grammar import parse_cell

POINTS_HEADER = 'match_id,Pt,Set1,Set2,Gm1,Gm2,Pts,Gm#,TbSet,Svr,1st,2nd,Notes,PtWinner'.split(',')
MATCHES_HEADER = 'match_id,Player 1,Player 2,Pl 1 hand,Pl 2 hand,Date,Tournament,Round,Time,Court,Surface,Umpire,Best of,Final TB?,Charted by'.split(',')
CHECKS = ('bad-code', 'serve-pair', 'winner-parity', 'file-shape', 'short-row', 'bad-format-code', 'undocumented-form')


def escape(value: str) -> str:
    return value.replace('\\', '\\\\').replace('\r', r'\r').replace('\n', r'\n')


def next_point(value: str) -> str:
    digits = list(value)
    for index in range(len(digits) - 1, -1, -1):
        if digits[index] != '9':
            digits[index] = str(int(digits[index]) + 1)
            return ''.join(digits)
        digits[index] = '0'
    return '1' + ''.join(digits)


@dataclass(frozen=True)
class Finding:
    check: str
    match_id: str
    location: str
    detail: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    points: int = 0
    matches: int = 0
    checked_winners: int = 0
    skipped_no_ending: int = 0
    skipped_whole_point: int = 0

    def add(self, check: str, match_id: str, location: str, detail: str) -> None:
        self.findings.append(Finding(check, escape(match_id), escape(location), detail))


def check_points_rows(rows: Iterable[list[str]], report: Report | None = None) -> Report:
    report = report if report is not None else Report()
    expected: dict[str, str] = {}
    for line, row in enumerate(rows, 2):
        report.points += 1
        mid = (row[0] if row else '') or '<unknown>'
        pt = (row[1] if len(row) > 1 else '') or f'row-{line}'
        loc = 'pt ' + pt
        if len(row) != 14:
            report.add('short-row', mid, loc, f'expected 14 fields, got {len(row)} (line {line})')
            continue
        raw_mid, raw_pt, svr, first, second, winner = row[0], row[1], row[9], row[10], row[11], row[13]
        if not raw_mid:
            report.add('file-shape', mid, loc, 'empty match_id')
        else:
            exp = expected.get(raw_mid, '1')
            if raw_pt == exp:
                expected[raw_mid] = next_point(exp)
            else:
                report.add('file-shape', mid, loc, f"Pt expected {exp}, got '{escape(raw_pt)}'")
                if raw_pt and raw_pt[0] in '123456789' and all(c in '0123456789' for c in raw_pt):
                    if (len(raw_pt), raw_pt) > (len(exp), exp):
                        expected[raw_mid] = next_point(raw_pt)
        for name, value in (('Svr', svr), ('PtWinner', winner)):
            if value not in ('1', '2'):
                report.add('file-shape', mid, loc, f"{name} must be 1 or 2, got '{escape(value)}'")

        def parse(value: str, name: str, is_second: bool = False):
            parsed = parse_cell(value, is_second)
            if parsed is None:
                report.add('bad-code', mid, loc, f"invalid {name} code '{escape(value)}'")
            elif parsed.reasons:
                report.add('undocumented-form', mid, loc, f"[info] {', '.join(parsed.reasons)} in {name} '{escape(value)}'")
            return parsed

        if second:
            deciding = parse(second, '2nd', True)
            if not first:
                report.add('serve-pair', mid, loc, '1st is empty while 2nd is filled')
            else:
                initial = parse(first, '1st')
                if initial is not None and initial.kind not in ('fault', 'time_violation'):
                    report.add('serve-pair', mid, loc, f"1st '{escape(first)}' is not a fault or V but 2nd is filled")
        elif not first:
            deciding = None
            report.add('bad-code', mid, loc, 'empty 1st cell')
        else:
            deciding = parse(first, '1st')
            if deciding is not None and deciding.kind in ('fault', 'time_violation'):
                report.add('serve-pair', mid, loc, f"1st '{escape(first)}' requires non-empty 2nd")
        if deciding is None or svr not in ('1', '2') or winner not in ('1', '2'):
            continue
        if deciding.kind == 'whole_point':
            report.skipped_whole_point += 1
            continue
        if not second and deciding.kind in ('fault', 'time_violation'):
            continue
        if deciding.kind == 'bare_serve' or (deciding.kind == 'rally' and deciding.ending is None):
            report.skipped_no_ending += 1
            continue
        other = '2' if svr == '1' else '1'
        if deciding.kind == 'serve_only_ending':
            target = svr
        elif deciding.kind == 'fault':
            target = other
        elif deciding.ending == '*':
            target = svr if deciding.shot_count % 2 else other
        else:
            target = svr if deciding.shot_count % 2 == 0 else other
        report.checked_winners += 1
        if winner != target:
            report.add('winner-parity', mid, loc, f'expected PtWinner {target} from {deciding.shot_count} shots (Svr {svr}), got {winner}')
    return report


def check_matches_rows(rows: Iterable[list[str]], report: Report | None = None) -> Report:
    report = report if report is not None else Report()
    for row_no, row in enumerate(rows, 1):
        report.matches += 1
        mid = (row[0] if row else '') or '<unknown>'
        loc = f'match row {row_no}'
        if len(row) != 15:
            report.add('short-row', mid, loc, f'expected 15 fields, got {len(row)}')
            continue
        for name, value, allowed in (('Best of', row[12], ('', '1', '3', '5')), ('Final TB?', row[13], ('', '0', '1', 'A', 'N', 'S', 'T', 'V', 'W'))):
            if value not in allowed:
                report.add('bad-format-code', mid, loc, f"{name} '{escape(value)}' not in allowed set")
    return report


def format_report(report: Report) -> str:
    counts = {check: 0 for check in CHECKS}
    lines = []
    for finding in report.findings:
        counts[finding.check] += 1
        lines.append(f'{finding.check} {finding.match_id} {finding.location}: {finding.detail}')
    info = counts['undocumented-form']
    errors = len(report.findings) - info
    lines.append(f'summary: points={report.points} matches={report.matches} checked_winners={report.checked_winners} skipped_no_ending={report.skipped_no_ending} skipped_whole_point={report.skipped_whole_point} errors={errors} info={info}')
    lines.append('counts: ' + ' '.join(f'{key}={counts[key]}' for key in CHECKS))
    return '\n'.join(lines) + '\n'
