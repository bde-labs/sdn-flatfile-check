import xml.etree.ElementTree as ET
from typing import Dict, List, NamedTuple, Optional, Set

from .model import Finding


class Twin(NamedTuple):
    uids: Set[str]
    types: Dict[str, str]
    strong: int
    weak_names: Set[str]
    weak: int


def local(tag: str) -> str:
    return tag.split("}")[-1]


def child_text(node: ET.Element, name: str) -> str:
    for child in node:
        if local(child.tag) == name:
            return (child.text or "").strip()
    return ""


def alias_names(node: ET.Element) -> Set[str]:
    last, first = child_text(node, "lastName").lower(), child_text(node, "firstName").lower()
    return {n for n in (last, last + ", " + first if first else "") if n}


def read_twin(text: str) -> Optional[Twin]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    uids: Set[str] = set()
    types: Dict[str, str] = {}
    strong = weak = 0
    weak_names: Set[str] = set()
    for entry in root.iter():
        if local(entry.tag) != "sdnEntry":
            continue
        uid = child_text(entry, "uid")
        uids.add(uid)
        types[uid] = child_text(entry, "sdnType")
        for alias in entry.iter():
            if local(alias.tag) != "aka":
                continue
            if child_text(alias, "category").lower() == "strong":
                strong += 1
            else:
                weak += 1
                weak_names |= alias_names(alias)
    return Twin(uids, types, strong, weak_names, weak)


def check_aliases(twin: Optional[Twin], xml_present: bool, sdn_ids: Set[str], alt_rows: List[List[str]]) -> List[Finding]:
    if not xml_present:
        return [Finding("sdn.xml", "-", "aliases", "info", "no XML twin was given; the alias checks are skipped")]
    if twin is None:
        return [Finding("sdn.xml", "-", "aliases", "error", "the XML twin cannot be parsed; the alias checks are skipped")]
    found: List[Finding] = []
    if twin.uids != sdn_ids:
        found.append(Finding("sdn.xml", "-", "aliases", "error", "the uids differ from the sdn.csv ids (%d only in the XML, %d only in the CSV)" % (len(twin.uids - sdn_ids), len(sdn_ids - twin.uids))))
    if twin.strong != len(alt_rows):
        found.append(Finding("alt.csv", "-", "aliases", "error", "alt.csv has %d rows but the XML has %d strong aliases" % (len(alt_rows), twin.strong)))
    found.append(Finding("sdn.xml", "-", "aliases", "info", "%d weak aliases are in the XML only, as the data specification says" % twin.weak))
    return found


def weak_in_alt(twin: Twin, rows: List[List[str]], numbers: List[int]) -> List[Finding]:
    found: List[Finding] = []
    for num, cells in zip(numbers, rows):
        if cells[3].strip().lower() in twin.weak_names:
            found.append(Finding("alt.csv", str(num), "aliases", "warning", "alt_name matches a weak alias in the XML; alt.csv should hold strong aliases only"))
    return found
