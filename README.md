# mcp-shot-code-check

Offline validator for Match Charting Project tennis CSV structure, shot-code grammar, serve pairs, and winner parity.

[![Checks](https://github.com/bde-labs/mcp-shot-code-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/mcp-shot-code-check/actions/workflows/checks.yml) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.10+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/mcp-shot-code-check mcp-shot-code-check path/to/points.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/mcp-shot-code-check
mcp-shot-code-check path/to/points.csv --matches path/to/matches.csv

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/mcp-shot-code-check.git && cd mcp-shot-code-check
python3 -B -m mcp_shot_code_check samples/clean.csv
```

The bundled synthetic sample exits 0:

```
summary: points=7 matches=0 checked_winners=7 skipped_no_ending=0 skipped_whole_point=0 errors=0 info=0
counts: bad-code=0 serve-pair=0 winner-parity=0 file-shape=0 short-row=0 bad-format-code=0 undocumented-form=0
```

## Overview

This offline tool checks the structure and shot codes in your own local downloaded copy of the Tennis Abstract Match Charting Project data, which is available under the CC BY-NC-SA 4.0 licence. It is not endorsed by the Match Charting Project. All included examples are synthetic. This is an engineering check only; it does not provide betting advice, predictions, or player ratings.

Run `python3 -B -m mcp_shot_code_check points.csv` and optionally add `--matches matches.csv`. The command checks exact headers, row shapes, point order, serve pairs, and winner parity. It reports errors and informational findings, followed by counts. Exit status is zero when there are no errors, one for findings marked as errors, and two for input or usage errors.

A shot cell starts with optional serve lets and a serve direction. A serve can end the point, fault, or be followed by rally shots. Rally shots can include marks, a direction, and a return depth on the first rally shot. A terminal mark can indicate a winner or an error. The checker accepts only its documented strict grammar and a small closed set of observed variations. It reports these variations as `undocumented-form` information because they may be meaningful notation outside the strict grammar; the tool cannot establish that they are mistakes. Winner parity is still checked for them.

Run `bash check` to execute the offline tests and sample comparisons. The script writes no files.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/mcp-shot-code-check/issues) or start a [discussion](https://github.com/bde-labs/mcp-shot-code-check/discussions). Run `bash check` from the repository root to verify all tests offline.
