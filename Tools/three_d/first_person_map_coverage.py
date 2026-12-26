"""Summarize connected saved-map first-person tests against the configured map inventory."""
import argparse
import ast
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET


TESTS = {
    "PlayerSeesSavedFixtureInFirstPerson": "fixture",
    "PlayerSeesSavedTileInFirstPerson": "tile",
}


def coverage(inventory, reports):
    sources = {row["path"] for row in inventory["maps"]}
    paths = {"/Maps/" + path.split("/Resources/Maps/", 1)[1]: path for path in sources}
    if len(paths) != len(sources):
        raise ValueError("Two configured saves have the same resource path")
    latest = {}
    unverified = {}
    recognized = False
    for report in reports:
        data = Path(report).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        for row in ET.fromstring(data).iterfind(".//{*}UnitTestResult"):
            name, _, arguments = row.attrib["testName"].partition("(")
            if name not in TESTS:
                continue
            recognized = True
            resource, witness, *details = ast.literal_eval("(" + arguments)
            path = paths[resource]
            when = datetime.fromisoformat(row.attrib["endTime"])
            result = dict(source=path, check=TESTS[name], witness=witness,
                          standaloneGrid=details[-1], outcome=row.attrib["outcome"], testResultSha256=digest)
            if name == "PlayerSeesSavedTileInFirstPerson":
                sprite, x, y, variant, _ = details
                result.update(sprite=sprite, cell=[x, y], variant=variant)
            elif len(details) == 2:
                result["ambientCollection"] = details[0]
            if (result["outcome"] == "NotExecuted" and
                    row.findtext("./{*}Output/{*}ErrorInfo/{*}Message") == "Test was dirty-disposed."):
                # NUnit's teardown warning can mask a failed assertion. GameTest writes that assertion
                # and its original stack trace to StdOut before disposing the pair.
                output = row.findtext("./{*}Output/{*}StdOut", "")
                if ("\nAssert.That(" in output and "\n  But was:" in output and
                        "CMU3DLiveSceneTest." in output and f"<{name}>" in output):
                    result.update(outcome="Failed", reportedOutcome="NotExecuted")
            if result["outcome"] in ("NotExecuted", "Inconclusive", "NotRunnable", "Pending"):
                if path not in unverified or when > unverified[path][0]:
                    unverified[path] = when, result
            elif path not in latest or when >= latest[path][0]:
                latest[path] = when, result
    if not recognized:
        raise ValueError("No saved-map first-person test results found")
    outcomes = Counter(result["outcome"] for _, result in latest.values())
    report = dict(sourceFiles=len(sources), outcomes=dict(outcomes),
                  maps=[latest[path][1] for path in sorted(latest)],
                  pending=sorted(sources - latest.keys()))
    skipped = [unverified[path][1] for path in sorted(unverified)
               if path not in latest or unverified[path][0] > latest[path][0]]
    if skipped:
        report["unverifiedAttempts"] = skipped
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("reports", type=Path, nargs="+", help="NUnit test results in TRX format")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = coverage(json.loads(args.inventory.read_bytes()), args.reports)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['outcomes']}, {len(report['pending'])} pending across {report['sourceFiles']} source files")
