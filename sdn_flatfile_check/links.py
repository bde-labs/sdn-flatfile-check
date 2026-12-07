from typing import Dict, List, Optional, Set

from . import rules
from .model import Finding
from .shape import Row


def orphans(name: str, rows: List[Row], ids: Set[str]) -> List[Finding]:
    return [Finding(name, str(r.num), "links", "error", "ent_num is not an id in sdn.csv") for r in rows if r.cells[0] not in ids]


def check_links(sdn: List[Row], add: List[Row], alt: List[Row], comments: List[Row], types: Optional[Dict[str, str]]) -> List[Finding]:
    ids = {r.cells[0] for r in sdn}
    found = orphans(rules.FILE_ADD, add, ids) + orphans(rules.FILE_ALT, alt, ids) + orphans(rules.FILE_COMMENTS, comments, ids)
    with_address = {r.cells[0] for r in add}
    for r in sdn:
        if r.cells[0] not in with_address:
            found.append(Finding(rules.FILE_SDN, str(r.num), "links", "warning", "no ADD row for this id (the real files give every id one, all null when there is no address)"))
    for r in alt:
        if r.cells[2] not in rules.ALT_TYPES:
            found.append(Finding(rules.FILE_ALT, str(r.num), "links", "error", "alt_type is not one of aka, fka, nka"))
    if types is not None:
        for r in sdn:
            if r.cells[2] in (rules.NULL_BARE, rules.NULL_SPACED) and r.cells[0] in types:
                if types[r.cells[0]] == "Entity":
                    found.append(Finding(rules.FILE_SDN, str(r.num), "links", "warning", "SDN_Type is null and the XML twin says Entity, so a null type means entity, not unknown"))
                else:
                    found.append(Finding(rules.FILE_SDN, str(r.num), "links", "error", "SDN_Type is null but the XML twin does not say Entity"))
    return found
