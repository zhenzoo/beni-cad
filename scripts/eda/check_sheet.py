import argparse
import os
import shutil
import subprocess
from pathlib import Path

from bench import PDF_CRASH, export_sheet
from coupon import require, sha


def check(exe, sample, out):
    import pymupdf
    require(sample.is_file() and sample.stem == "JF27", "Supply the generated JF27 schematic")
    out.mkdir(parents=True, exist_ok=False)
    expected = {
        "recovered": (2, ""),
        "double": (2, "sheet " + str(PDF_CRASH)),
        "ordinary": (1, "sheet 5"),
        "missing": (1, "sheet absent"),
        "stale": (0, "fresh PDF required"),
        "refs": (1, "sheet component labels missing ['J9']"),
        "changed": (1, "sheet source changed"),
        "truncated": (1, "FileDataError")
    }
    for case, (count, message) in expected.items():
        folder = out/case
        folder.mkdir()
        sheet = folder/sample.name
        shutil.copyfile(sample, sheet)
        dest = folder/"out"/"JF27.pdf"
        dest.parent.mkdir()
        if case == "stale":
            dest.write_bytes(b"previous")
        calls = []

        def dispatch(args, **kw):
            calls.append(args[5])
            require(sha(sheet) == sha(sample), "input drift")
            if case == "changed":
                sheet.write_bytes(b"replacement")
            if case == "truncated" or (case == "recovered" and len(calls) == 1):
                (folder/args[5]).write_bytes(b"%PDF-1.4\n%%EOF")
            if case in ("double", "changed") or (case == "recovered" and len(calls) == 1):
                return subprocess.CompletedProcess(args, PDF_CRASH, b"process crash")
            if case == "ordinary":
                return subprocess.CompletedProcess(args, 5, b"bad input")
            if case in ("missing", "truncated"):
                return subprocess.CompletedProcess(args, 0, b"")
            return subprocess.run(args, **kw)

        actual = ""
        try:
            refs = {"J1", "J9" if case == "refs" else "J2"}
            result = export_sheet(exe, folder, sheet, dest, refs, runner=dispatch)
        except pymupdf.FileDataError:
            actual = "FileDataError"
        except (RuntimeError, ValueError) as exc:
            actual = str(exc).split(" | ")[0]
        require(message == actual and count == len(calls) == len(set(calls)), (case, actual, calls))
        if case == "recovered":
            require([i["status"] for i in result["attempts"]] == [PDF_CRASH, 0], "wrong retry")
            require(sha(dest) == result["readback"]["sha256"] and result["readback"]["pages"], "invalid PDF")
        elif case == "stale":
            require(dest.read_bytes() == b"previous", "overwritten")
        else:
            require(not dest.exists(), "unsafe PDF")
        print(case, count, actual or "same input, verified PDF")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("schematic", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    check(Path(os.environ["BENI_EDA"])/"kicad/bin/kicad-cli.exe", args.schematic.resolve(), args.out.resolve())
