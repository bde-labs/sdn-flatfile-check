from typing import Dict, List, NamedTuple, Optional

MAX_BYTES = 64000000
SEVERITIES = ("error", "warning", "info")
USAGE = "error: expected [--json] [--join] [--ascii] DIR"
EOF_BYTE = chr(26)
NULL_BARE = "-0-"
NULL_SPACED = "-0- "
REMARK_LIMIT = 1000
ALT_TYPES = ("aka", "fka", "nka")
FILE_SDN, FILE_ADD, FILE_ALT, FILE_COMMENTS, FILE_XML = "sdn.csv", "add.csv", "alt.csv", "sdn_comments.csv", "sdn.xml"
REQUIRED = (FILE_SDN, FILE_ADD, FILE_ALT)


class Spec(NamedTuple):
    file: str
    names: List[str]
    widths: List[Optional[int]]
    integers: List[int]
    unique: Optional[int]


SPECS: Dict[str, Spec] = {
    FILE_SDN: Spec(FILE_SDN, ["ent_num", "SDN_Name", "SDN_Type", "Program", "Title", "Call_Sign", "Vess_type", "Tonnage", "GRT", "Vess_flag", "Vess_owner", "Remarks"],
                   [None, 350, 12, 200, 200, 8, 25, 14, 8, 40, 150, None], [0], 0),
    FILE_ADD: Spec(FILE_ADD, ["Ent_num", "Add_num", "Address", "City/State/Province/Postal Code", "Country", "Add_remarks"], [None, None, 750, 116, 250, 200], [0, 1], 1),
    FILE_ALT: Spec(FILE_ALT, ["ent_num", "alt_num", "alt_type", "alt_name", "alt_remarks"], [None, None, 8, 350, 200], [0, 1], 1),
    FILE_COMMENTS: Spec(FILE_COMMENTS, ["ent_num", "remarks"], [None, None], [0], None),
}
