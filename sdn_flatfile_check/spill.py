from typing import Dict, List

from . import rules
from .model import Finding
from .shape import Row

PRINTABLE = "".join(chr(c) for c in range(32, 127))


def show(text: str) -> str:
    return "".join(c if c in PRINTABLE else "?" for c in text)


def check_spill(sdn: List[Row], comments: List[Row], join: bool) -> List[Finding]:
    by_id: Dict[str, List[Row]] = {}
    for r in comments:
        by_id.setdefault(r.cells[0], []).append(r)
    found: List[Finding] = []
    for r in sdn:
        size = len(r.cells[11])
        extra = by_id.get(r.cells[0], [])
        where = str(r.num)
        if size > rules.REMARK_LIMIT:
            found.append(Finding(rules.FILE_SDN, where, "spillover", "error", "Remarks is %d characters, over the limit of %d" % (size, rules.REMARK_LIMIT)))
        elif size == rules.REMARK_LIMIT and len(extra) != 1:
            found.append(Finding(rules.FILE_SDN, where, "spillover", "error", "Remarks is exactly %d characters, so it needs exactly one overflow row, found %d" % (rules.REMARK_LIMIT, len(extra))))
        elif size < rules.REMARK_LIMIT and extra:
            found.append(Finding(rules.FILE_COMMENTS, str(extra[0].num), "spillover", "error", "an overflow row exists but the Remarks value is only %d characters" % size))
        elif size == rules.REMARK_LIMIT and join:
            tail = extra[0].cells[1]
            joined = r.cells[11] + tail
            found.append(Finding(rules.FILE_SDN, where, "spillover", "info", "joined remark is %d characters (%d + %d): %s" % (len(joined), size, len(tail), show(joined))))
            if r.cells[11][-1:].isalnum() and tail[:1].isalnum():
                found.append(Finding(rules.FILE_SDN, where, "spillover", "warning", "the cut falls inside a word"))
    return found
