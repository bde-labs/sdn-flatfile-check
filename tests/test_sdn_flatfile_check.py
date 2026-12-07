import contextlib
import io
import json
import os
import unittest
from typing import Dict, List, Optional, Tuple

from sdn_flatfile_check import cli
from sdn_flatfile_check.model import Finding

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)
CRLF = chr(13) + chr(10)
EOF = chr(26)
NULL = "-0-"
SPACED = "-0- "


def sdn_line(ent: str = "1001", name: str = "TEST ONE", kind: str = '"individual"', remarks: str = '"note"', nul: str = NULL) -> str:
    return ",".join([ent, '"%s"' % name, kind, '"PROG"'] + [nul] * 7 + [remarks])


def q(text: str) -> str:
    return '"%s"' % text


def make(sdn: Optional[List[str]] = None, add: Optional[List[str]] = None, alt: Optional[List[str]] = None, comments: Optional[List[str]] = None,
         xml: Optional[str] = None, eol: str = NL) -> Dict[str, str]:
    def join(rows: List[str]) -> str:
        return eol.join(rows) + eol if rows else ""

    files = {
        "sdn.csv": join(sdn if sdn is not None else [sdn_line("1001"), sdn_line("1002", "TEST TWO")]),
        "add.csv": join(add if add is not None else ['1001,2001,"1 Test Street","Test City","Testland","note"', "1002,2002,%s,%s,%s,%s" % ((NULL,) * 4)]),
        "alt.csv": join(alt if alt is not None else ['1001,3001,"aka","TEST UNO",-0-', '1002,3002,"fka","TEST DOS",-0-']),
    }
    if comments is not None:
        files["sdn_comments.csv"] = join(comments)
    if xml is not None:
        files["sdn.xml"] = xml
    return files


def entry(uid: str, kind: str = "Individual", strong: int = 0, weak: int = 0, names: Tuple[str, ...] = ()) -> str:
    akas = "".join("<aka><uid>%d</uid><category>strong</category><lastName>S%s%d</lastName></aka>" % (i, uid, i) for i in range(strong))
    akas += "".join("<aka><uid>9%d</uid><category>weak</category><lastName>%s</lastName></aka>" % (i, names[i] if i < len(names) else "W%s%d" % (uid, i)) for i in range(weak))
    return "<sdnEntry><uid>%s</uid><sdnType>%s</sdnType><akaList>%s</akaList></sdnEntry>" % (uid, kind, akas)


def xml(*entries: str) -> str:
    return "<sdnList>" + "".join(entries) + "</sdnList>"


def go(files: Dict[str, str], join: bool = False, ascii_only: bool = False) -> List[Finding]:
    return cli.check_set(files, join, ascii_only)


def sev(found: List[Finding], severity: str, check: Optional[str] = None) -> List[str]:
    return ["%s:%s %s" % (f.file, f.row, f.message) for f in found if f.severity == severity and (check is None or f.check == check)]


def errors(files: Dict[str, str], **kw: bool) -> List[str]:
    return sev(go(files, **kw), "error")


def shape_errors(files: Dict[str, str], **kw: bool) -> List[str]:
    return sev(go(files, **kw), "error", "shape")


def run(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def spill_files(remark: int, overflow: Optional[List[str]], cut: str = "x") -> Dict[str, str]:
    remarks = q(cut * remark)
    return make(sdn=[sdn_line("1001", remarks=remarks)], add=["1001,2001,%s,%s,%s,%s" % ((NULL,) * 4)], alt=[], comments=overflow)


class ShapeTests(unittest.TestCase):
    def test_clean_set_has_no_shape_errors(self) -> None:
        files = make(xml=xml(entry("1001", strong=1), entry("1002", strong=1)))
        self.assertEqual(shape_errors(make(), ), [])
        self.assertEqual(errors({**files, "alt.csv": '1001,3001,"aka","A",-0-' + NL + '1002,3002,"aka","B",-0-' + NL}), [])

    def test_header_row_is_an_error(self) -> None:
        header = "ent_num,SDN_Name,SDN_Type,Program,Title,Call_Sign,Vess_type,Tonnage,GRT,Vess_flag,Vess_owner,Remarks"
        found = shape_errors(make(sdn=[header, sdn_line()]))
        self.assertEqual(found, ["sdn.csv:1 the first row looks like a header (its first cell is not an integer); the format has no header row"])

    def test_wrong_column_counts(self) -> None:
        self.assertEqual(shape_errors(make(sdn=[sdn_line() + ",x"])), ["sdn.csv:1 row has 13 columns, expected 12"])
        self.assertEqual(shape_errors(make(sdn=[",".join(sdn_line().split(",")[:11])])), ["sdn.csv:1 row has 11 columns, expected 12"])
        self.assertEqual(shape_errors(make(add=["1001,2001,-0-"])), ["add.csv:1 row has 3 columns, expected 6"])
        self.assertEqual(shape_errors(make(alt=["1001,3001,aka"])), ["alt.csv:1 row has 3 columns, expected 5"])

    def test_eof_byte_after_the_last_line_break_is_an_info(self) -> None:
        for eol in (NL, CRLF):
            files = make(eol=eol)
            files["sdn.csv"] += EOF
            found = go(files)
            self.assertEqual(sev(found, "error"), [])
            self.assertIn("sdn.csv:- DOS end-of-file byte at end of file; strip it before parsing", sev(found, "info"))

    def test_eof_byte_in_the_middle_is_an_error(self) -> None:
        files = make(sdn=[sdn_line("1001"), sdn_line("1002", "TEST" + EOF + "TWO")])
        self.assertEqual(shape_errors(files), ["sdn.csv:2 a 0x1A byte appears inside the file, not only after the last line break"])

    def test_eof_byte_without_a_line_break_is_an_error(self) -> None:
        files = make()
        files["sdn.csv"] = files["sdn.csv"].rstrip() + EOF
        self.assertEqual(len(shape_errors(files)), 1)

    def test_null_spelling_is_reported(self) -> None:
        bare = [x for x in sev(go(make()), "info") if x.startswith("sdn.csv")]
        self.assertEqual(bare, ["sdn.csv:- null spelling is -0- (14 cells)"])
        spaced = make(sdn=[sdn_line(nul=SPACED)])
        self.assertIn("sdn.csv:- null spelling is -0- with a trailing space (7 cells)", sev(go(spaced), "info"))
        self.assertEqual(shape_errors(spaced), [])

    def test_both_spellings_in_one_file_warn(self) -> None:
        found = go(make(sdn=[sdn_line("1001"), sdn_line("1002", nul=SPACED)]))
        self.assertEqual(sev(found, "warning", "shape"), ["sdn.csv:- both null spellings occur (-0- in 7 cells, -0- with a trailing space in 7)"])
        self.assertEqual(sev(found, "error"), [])

    def test_ids_must_be_integers_and_unique(self) -> None:
        self.assertEqual(shape_errors(make(sdn=[sdn_line("1001"), sdn_line("10x1")])), ["sdn.csv:2 ent_num is not an integer"])
        self.assertIn("sdn.csv:2 ent_num is a duplicate", shape_errors(make(sdn=[sdn_line("1001"), sdn_line("1001")])))
        self.assertIn("add.csv:2 Add_num is a duplicate", shape_errors(make(add=["1001,2001,-0-,-0-,-0-,-0-", "1002,2001,-0-,-0-,-0-,-0-"])))
        self.assertIn("alt.csv:2 alt_num is a duplicate", shape_errors(make(alt=['1001,3001,"aka","A",-0-', '1002,3001,"aka","B",-0-'])))

    def test_width_limits(self) -> None:
        self.assertEqual(shape_errors(make(sdn=[sdn_line(name="N" * 351)])), ["sdn.csv:1 SDN_Name is 351 characters, over the width of 350"])
        self.assertEqual(shape_errors(make(sdn=[sdn_line(name="N" * 350)])), [])
        self.assertEqual(shape_errors(make(alt=['1001,3001,"aka","' + "N" * 351 + '",-0-'])), ["alt.csv:1 alt_name is 351 characters, over the width of 350"])
        self.assertEqual(shape_errors(make(sdn=[sdn_line(remarks=q("r" * 999))])), [])

    def test_a_null_is_never_too_wide(self) -> None:
        self.assertEqual(shape_errors(make(sdn=[sdn_line(kind=SPACED)], xml=None)), [])

    def test_ascii_flag(self) -> None:
        files = make(sdn=[sdn_line(name="T" + chr(233))])
        self.assertEqual(shape_errors(files), [])
        self.assertEqual(shape_errors(files, ascii_only=True), ["sdn.csv:- 1 bytes above 0x7F"])

    def test_quoted_newline_is_one_row(self) -> None:
        files = make(sdn=[sdn_line(name="TEST" + NL + "ONE"), sdn_line("1002")])
        self.assertEqual(shape_errors(files), [])

    def test_findings_never_repeat_values(self) -> None:
        text = json.dumps([f._asdict() for f in go(make(sdn=[sdn_line("1001", name="SECRETNAME" * 40), sdn_line("zzz")]))])
        self.assertNotIn("SECRETNAME", text)


class LinkTests(unittest.TestCase):
    def test_orphans_in_each_file(self) -> None:
        files = make(add=["7777,2001,-0-,-0-,-0-,-0-", "1001,2002,-0-,-0-,-0-,-0-", "1002,2003,-0-,-0-,-0-,-0-"], alt=['7777,3001,"aka","A",-0-'], comments=['7777,"x"'])
        found = sev(go(files), "error", "links")
        self.assertEqual(found, ["add.csv:1 ent_num is not an id in sdn.csv", "alt.csv:1 ent_num is not an id in sdn.csv", "sdn_comments.csv:1 ent_num is not an id in sdn.csv"])

    def test_an_id_with_no_add_row_warns(self) -> None:
        found = go(make(add=["1001,2001,-0-,-0-,-0-,-0-"]))
        self.assertEqual(sev(found, "warning", "links"), ["sdn.csv:2 no ADD row for this id (the real files give every id one, all null when there is no address)"])

    def test_bad_alt_type(self) -> None:
        self.assertEqual(errors(make(alt=['1001,3001,"aka2","A",-0-'])), ["alt.csv:1 alt_type is not one of aka, fka, nka"])
        self.assertEqual(errors(make(alt=['1001,3001,-0-,"A",-0-'])), ["alt.csv:1 alt_type is not one of aka, fka, nka"])

    def test_null_entity_type_with_an_entity_twin_warns(self) -> None:
        files = make(sdn=[sdn_line("1001", kind=NULL)], add=["1001,2001,-0-,-0-,-0-,-0-"], alt=[], xml=xml(entry("1001", "Entity")))
        found = go(files)
        self.assertEqual(sev(found, "error"), [])
        self.assertEqual(sev(found, "warning", "links"), ["sdn.csv:1 SDN_Type is null and the XML twin says Entity, so a null type means entity, not unknown"])

    def test_null_entity_type_with_another_twin_type_is_an_error(self) -> None:
        files = make(sdn=[sdn_line("1001", kind=NULL)], add=["1001,2001,-0-,-0-,-0-,-0-"], alt=[], xml=xml(entry("1001", "Individual")))
        self.assertEqual(errors(files), ["sdn.csv:1 SDN_Type is null but the XML twin does not say Entity"])

    def test_without_a_twin_a_null_type_is_not_judged(self) -> None:
        self.assertEqual(sev(go(make(sdn=[sdn_line(kind=NULL)])), "warning", "links"), [])


class SpillTests(unittest.TestCase):
    def test_a_full_remark_with_one_overflow_row_is_clean(self) -> None:
        found = go(spill_files(1000, ['1001,"tail"']))
        self.assertEqual(sev(found, "error"), [])

    def test_join_prints_the_joined_length(self) -> None:
        found = go(spill_files(1000, ['1001,"tail"']), join=True)
        info = [m for m in sev(found, "info", "spillover")]
        self.assertEqual(len(info), 1)
        self.assertTrue(info[0].startswith("sdn.csv:1 joined remark is 1004 characters (1000 + 4): " + "x" * 1000 + "tail"))
        self.assertEqual(len(sev(go(spill_files(1000, ['1001,"tail"'])), "info", "spillover")), 0)

    def test_a_cut_inside_a_word_warns(self) -> None:
        self.assertEqual(sev(go(spill_files(1000, ['1001,"tail"']), join=True), "warning", "spillover"), ["sdn.csv:1 the cut falls inside a word"])
        self.assertEqual(sev(go(spill_files(1000, ['1001," tail"']), join=True), "warning", "spillover"), [])

    def test_a_full_remark_without_an_overflow_row(self) -> None:
        self.assertEqual(errors(spill_files(1000, None)), ["sdn.csv:1 Remarks is exactly 1000 characters, so it needs exactly one overflow row, found 0"])

    def test_two_overflow_rows_are_an_error(self) -> None:
        self.assertEqual(len(errors(spill_files(1000, ['1001,"a"', '1001,"b"']))), 1)

    def test_an_overflow_row_for_a_short_remark(self) -> None:
        self.assertEqual(errors(spill_files(999, ['1001,"tail"'])), ["sdn_comments.csv:1 an overflow row exists but the Remarks value is only 999 characters"])

    def test_a_remark_over_the_limit(self) -> None:
        self.assertEqual(errors(spill_files(1001, ['1001,"tail"'])), ["sdn.csv:1 Remarks is 1001 characters, over the limit of 1000"])


class TwinTests(unittest.TestCase):
    ALT = ['1001,3001,"aka","A",-0-', '1002,3002,"aka","B",-0-']

    def test_an_extra_uid_in_the_xml(self) -> None:
        files = make(xml=xml(entry("1001", strong=1), entry("1002", strong=1), entry("1003")))
        self.assertEqual(errors(files), ["sdn.xml:- the uids differ from the sdn.csv ids (1 only in the XML, 0 only in the CSV)"])

    def test_three_strong_aliases_against_two_alt_rows(self) -> None:
        files = make(xml=xml(entry("1001", strong=2), entry("1002", strong=1)))
        self.assertEqual(errors(files), ["alt.csv:- alt.csv has 2 rows but the XML has 3 strong aliases"])

    def test_two_strong_and_one_weak_alias_exit_clean_and_count_the_weak_one(self) -> None:
        files = make(xml=xml(entry("1001", strong=1, weak=1), entry("1002", strong=1)))
        found = go(files)
        self.assertEqual(sev(found, "error"), [])
        self.assertIn("sdn.xml:- 1 weak aliases are in the XML only, as the data specification says", sev(found, "info"))

    def test_a_weak_alias_in_alt_by_name_warns(self) -> None:
        files = make(alt=['1001,3001,"aka","weak one",-0-', '1002,3002,"aka","B",-0-'], xml=xml(entry("1001", strong=1, weak=1, names=("Weak One",)), entry("1002", strong=1)))
        self.assertEqual(sev(go(files), "warning", "aliases"), ["alt.csv:1 alt_name matches a weak alias in the XML; alt.csv should hold strong aliases only"])

    def test_no_twin_skips_with_an_info(self) -> None:
        self.assertIn("sdn.xml:- no XML twin was given; the alias checks are skipped", sev(go(make()), "info"))

    def test_an_unparsable_twin_is_an_error(self) -> None:
        self.assertEqual(errors(make(xml="<sdnList>")), ["sdn.xml:- the XML twin cannot be parsed; the alias checks are skipped"])

    def test_a_namespaced_twin_is_read(self) -> None:
        text = xml(entry("1001", strong=1), entry("1002", strong=1)).replace("<sdnList>", '<sdnList xmlns="urn:test">')
        self.assertEqual(errors(make(xml=text)), [])


class CliTests(unittest.TestCase):
    def test_clean_sample(self) -> None:
        code, out, _ = run([sample("clean")])
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("files: 4, findings: 0 errors, 1 warnings, 4 infos" + NL))

    def test_bad_sample(self) -> None:
        code, out, _ = run([sample("bad")])
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("files: 4, findings: 8 errors, 3 warnings, 3 infos" + NL))

    def test_file_names_are_matched_without_regard_to_case(self) -> None:
        code, out, _ = run([sample("upper")])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("sdn.csv:- shape info: null spelling is -0-"))

    def test_json_output(self) -> None:
        code, out, _ = run(["--json", sample("bad")])
        doc = json.loads(out)
        self.assertEqual((code, doc["summary"]), (1, {"errors": 8, "files": 4, "infos": 3, "warnings": 3}))
        self.assertEqual(sorted(doc["findings"][0]), ["check", "file", "message", "row", "severity"])

    def test_missing_files_and_folders_exit_2(self) -> None:
        self.assertEqual(run([sample("no-sdn")]), (2, "", "error: sdn.csv is missing" + NL))
        self.assertEqual(run([sample("nothing-here")]), (2, "", "error: the folder cannot be read" + NL))

    def test_a_folder_without_the_csv_files_exits_2(self) -> None:
        self.assertEqual(run([os.path.join(ROOT, "tests")]), (2, "", "error: sdn.csv is missing" + NL))

    def test_usage_errors(self) -> None:
        for argv in ([], ["--json"], ["a", "b"], ["--bogus", "a"], [""], ["--json", "--json", "a"], ["--join", "--join", "a"]):
            self.assertEqual(run(argv), (2, "", "error: expected [--json] [--join] [--ascii] DIR" + NL), str(argv))


if __name__ == "__main__":
    unittest.main()
