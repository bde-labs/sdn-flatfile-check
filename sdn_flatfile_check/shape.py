import csv
import io
from typing import List, NamedTuple, Tuple

from . import rules
from .model import Finding, InputError


class Row(NamedTuple):
    num: int
    cells: List[str]


def is_integer(text: str) -> bool:
    return text != "" and all(c in "0123456789" for c in text)


def read_rows(name: str, text: str) -> Tuple[List[List[str]], bool]:
    tail = len(text) >= 2 and text.endswith(rules.EOF_BYTE) and text[-2] in (chr(10), chr(13))
    body = text[:-1] if tail else text
    try:
        return list(csv.reader(io.StringIO(body, newline=""))), tail
    except csv.Error:
        raise InputError("%s: cannot be read as CSV" % name)


def check_shape(name: str, text: str, ascii_only: bool) -> Tuple[List[Row], List[Finding]]:
    spec = rules.SPECS[name]
    records, tail = read_rows(name, text)
    found: List[Finding] = []
    good: List[Row] = []
    seen = set()
    bare = spaced = 0
    for num, cells in enumerate(records, 1):
        where = str(num)
        if any(rules.EOF_BYTE in c for c in cells):
            found.append(Finding(name, where, "shape", "error", "a 0x1A byte appears inside the file, not only after the last line break"))
            continue
        if num == 1 and cells and not is_integer(cells[0]):
            found.append(Finding(name, where, "shape", "error", "the first row looks like a header (its first cell is not an integer); the format has no header row"))
            continue
        if len(cells) != len(spec.names):
            found.append(Finding(name, where, "shape", "error", "row has %d columns, expected %d" % (len(cells), len(spec.names))))
            continue
        bare += sum(1 for c in cells if c == rules.NULL_BARE)
        spaced += sum(1 for c in cells if c == rules.NULL_SPACED)
        ok = True
        for index in spec.integers:
            if not is_integer(cells[index]):
                found.append(Finding(name, where, "shape", "error", "%s is not an integer" % spec.names[index]))
                ok = False
        if ok and spec.unique is not None:
            if cells[spec.unique] in seen:
                found.append(Finding(name, where, "shape", "error", "%s is a duplicate" % spec.names[spec.unique]))
                ok = False
            seen.add(cells[spec.unique])
        for index, width in enumerate(spec.widths):
            if width is not None and len(cells[index]) > width and cells[index] not in (rules.NULL_BARE, rules.NULL_SPACED):
                found.append(Finding(name, where, "shape", "error", "%s is %d characters, over the width of %d" % (spec.names[index], len(cells[index]), width)))
        if ok:
            good.append(Row(num, cells))
    if tail:
        found.append(Finding(name, "-", "shape", "info", "DOS end-of-file byte at end of file; strip it before parsing"))
    if ascii_only:
        high = sum(1 for c in text if ord(c) > 127)
        if high:
            found.append(Finding(name, "-", "shape", "error", "%d bytes above 0x7F" % high))
    if bare and spaced:
        found.append(Finding(name, "-", "shape", "warning", "both null spellings occur (-0- in %d cells, -0- with a trailing space in %d)" % (bare, spaced)))
    elif spaced:
        found.append(Finding(name, "-", "shape", "info", "null spelling is -0- with a trailing space (%d cells)" % spaced))
    elif bare:
        found.append(Finding(name, "-", "shape", "info", "null spelling is -0- (%d cells)" % bare))
    return good, found
