import os
import sys
from typing import Dict, List, Optional, Tuple

from . import rules
from .links import check_links
from .model import Finding, InputError, counts, render_json, render_text
from .shape import Row, check_shape
from .spill import check_spill
from .twin import check_aliases, read_twin, weak_in_alt


def parse_args(argv: List[str]) -> Optional[Tuple[Dict[str, bool], str]]:
    flags = {"--json": False, "--join": False, "--ascii": False}
    folders: List[str] = []
    for arg in argv:
        if arg in flags and not flags[arg]:
            flags[arg] = True
        elif arg == "" or arg.startswith("-"):
            return None
        else:
            folders.append(arg)
    return (flags, folders[0]) if len(folders) == 1 else None


def read_dir(folder: str) -> Dict[str, str]:
    try:
        names = os.listdir(folder)
    except OSError:
        raise InputError("the folder cannot be read")
    found: Dict[str, str] = {}
    for want in rules.REQUIRED + (rules.FILE_COMMENTS, rules.FILE_XML):
        match = [n for n in sorted(names) if n.lower() == want]
        if not match:
            if want in rules.REQUIRED:
                raise InputError("%s is missing" % want)
            continue
        try:
            with open(os.path.join(folder, match[0]), "rb") as fh:
                blob = fh.read(rules.MAX_BYTES + 1)
        except OSError:
            raise InputError("%s cannot be read" % want)
        if len(blob) > rules.MAX_BYTES:
            raise InputError("%s is too large (limit is %d bytes)" % (want, rules.MAX_BYTES))
        found[want] = blob.decode("latin-1")
    return found


def check_set(files: Dict[str, str], join: bool, ascii_only: bool) -> List[Finding]:
    rows: Dict[str, List[Row]] = {}
    found: List[Finding] = []
    for name in (rules.FILE_SDN, rules.FILE_ADD, rules.FILE_ALT, rules.FILE_COMMENTS):
        if name in files:
            rows[name], part = check_shape(name, files[name], ascii_only)
            found += part
        else:
            rows[name] = []
    xml_present = rules.FILE_XML in files
    twin = read_twin(files[rules.FILE_XML]) if xml_present else None
    found += check_links(rows[rules.FILE_SDN], rows[rules.FILE_ADD], rows[rules.FILE_ALT], rows[rules.FILE_COMMENTS], twin.types if twin else None)
    found += check_spill(rows[rules.FILE_SDN], rows[rules.FILE_COMMENTS], join)
    ids = {r.cells[0] for r in rows[rules.FILE_SDN]}
    alt = rows[rules.FILE_ALT]
    found += check_aliases(twin, xml_present, ids, [r.cells for r in alt])
    if twin is not None:
        found += weak_in_alt(twin, [r.cells for r in alt], [r.num for r in alt])
    return found


def main(argv: List[str]) -> int:
    parsed = parse_args(argv)
    if parsed is None:
        sys.stderr.write(rules.USAGE + chr(10))
        return 2
    flags, folder = parsed
    try:
        files = read_dir(folder)
        found = check_set(files, flags["--join"], flags["--ascii"])
    except InputError as exc:
        sys.stderr.write("error: %s%s" % (exc, chr(10)))
        return 2
    sys.stdout.write(render_json(found, len(files)) if flags["--json"] else render_text(found, len(files)))
    return 1 if counts(found)["error"] else 0


def main_cli() -> int:
    """Console-script entry point: run main on the process arguments."""
    return main(sys.argv[1:])
