"""Fail-closed parser for the supported shot notation."""
from dataclasses import dataclass

WHOLE_POINTS = frozenset('SRPQC')
SERVE_DIRECTIONS = frozenset('4560')
FAULTS = frozenset('nwdxge!')
SHOTS = frozenset('fbrsvzopuy lm hijktq'.replace(' ', ''))
MARKS = frozenset('+-=^;')
ERRORS = frozenset('nwdx!e')


@dataclass(frozen=True)
class ParsedCell:
    kind: str
    shot_count: int = 0
    ending: str | None = None
    reasons: tuple[str, ...] = ()


def _parse(cell: str, is_second: bool, loose: bool) -> ParsedCell | None:
    if cell in WHOLE_POINTS or cell == 'V':
        if is_second:
            return None
        return ParsedCell('whole_point' if cell in WHOLE_POINTS else 'time_violation')
    n = len(cell)
    i = 0
    reasons: list[str] = []

    def reason(value: str) -> None:
        if value not in reasons:
            reasons.append(value)

    while i < n and cell[i] == 'c':
        i += 1
    if i == n or cell[i] not in SERVE_DIRECTIONS:
        return None
    i += 1
    if i < n and cell[i] == '+':
        i += 1
    if loose and i < n and cell[i] == ';':
        reason("misplaced ';'")
        i += 1
        if i == n:
            return None
    if i == n:
        return ParsedCell('bare_serve', 1, reasons=tuple(reasons))
    if i == n - 1 and cell[i] in FAULTS:
        return ParsedCell('fault', 1, cell[i], tuple(reasons))
    if i == n - 1 and cell[i] in '*#':
        return ParsedCell('serve_only_ending', 1, cell[i], tuple(reasons))
    count = 1
    while i < n and cell[i] in SHOTS:
        count += 1
        i += 1
        marks: set[str] = set()
        bang = False
        while i < n and (cell[i] in MARKS or (loose and cell[i] == '!' and i + 1 < n and cell[i + 1] not in '@#')):
            mark = cell[i]
            if mark == '!':
                if bang:
                    return None
                bang = True
                reason("'!' inside rally")
            else:
                if mark in marks:
                    return None
                marks.add(mark)
            i += 1
        digit = False
        if i < n and cell[i] in '0123':
            digit = True
            i += 1
        if count == 2 and i < n and cell[i] in '789':
            digit = True
            i += 1
        if loose and digit and i < n and cell[i] in '+;!' and i + 1 < n:
            mark = cell[i]
            if mark == '!':
                if cell[i + 1] not in '@#':
                    if bang:
                        return None
                    bang = True
                    reason("'!' inside rally")
                    i += 1
            else:
                if mark in marks:
                    return None
                reason("misplaced '%s'" % mark)
                i += 1
    if count == 1:
        return None
    rem = cell[i:]
    ending = None
    if rem == '*':
        ending = '*'
    elif rem in ('@', '#'):
        ending = rem
    elif len(rem) == 2 and rem[0] in ERRORS and rem[1] in '@#':
        ending = rem[1]
    elif loose and len(rem) == 2 and rem[0] in '@#' and rem[1] in ERRORS:
        ending = rem[0]
        reason("reversed ending '%s'" % rem)
    elif rem:
        return None
    return ParsedCell('rally', count, ending, tuple(reasons))


def parse_cell(cell: str, is_second: bool = False) -> ParsedCell | None:
    """Parse strict notation first, then the closed set of known variants."""
    return _parse(cell, is_second, False) or _parse(cell, is_second, True)
