"""Offline replay keeps original measurements immutable and labels later findings."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .experimental_verifier import verify
from .fixtures import ROOT
from .runner import load_results, save_result
from .viewer import export_html


def revalidate():
    fixtures = json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    scenarios = {row["id"]: row for row in fixtures["scenarios"]}
    sources = ("two_pass_2026-11-19", "two_pass_v2_2026-11-19", "two_pass_targeted_2026-11-19")
    output = []
    for source in sources:
        for row in load_results(ROOT/"results"/source):
            drafts = [("final", row["answer"])] if row.get("answer") else []
            if not row.get("answer"):
                drafts += [(entry["stage"], entry.get("raw_answer")) for entry in row.get("passes", ())
                           if entry["stage"].startswith("editor") and entry.get("raw_answer")]
            for stage, text in drafts:
                output.append({
                    "source": source, "run_id": row["id"], "scenario": row["scenario"],
                    "configuration": row["configuration"], "original_status": row["status"], "stage": stage,
                    "recheck": verify(text, scenarios[row["scenario"]]),
                })
    document = {"verifier_sha256": hashlib.sha256((ROOT/"experimental_verifier.py").read_bytes()).hexdigest(),
                "source_records_changed": False, "records": output}
    path = ROOT/"results/two_pass_revalidation.json"
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    return fixtures, document


def comparison():
    fixtures, rechecks = revalidate()
    v2 = load_results(ROOT/"results/two_pass_v2_2026-11-19")
    targeted = load_results(ROOT/"results/two_pass_targeted_2026-11-19")
    selected = [row for row in v2 if not (row["provider"] == "openrouter"
                and row["configuration"] == "E" and row["scenario"] == "S02")]
    selected += [row for row in targeted if row["scenario"] == "S02"]
    folder = ROOT/"results/two_pass_comparison_2026-11-19"
    folder.mkdir(parents=True, exist_ok=True)
    for original in selected:
        row = deepcopy(original)
        source = "two_pass_targeted_2026-11-19" if original in targeted else "two_pass_v2_2026-11-19"
        row["source_measurement"] = source
        if row["answer"]:
            row["offline_recheck"] = verify(row["answer"], next(s for s in fixtures["scenarios"] if s["id"] == row["scenario"]))
            row["automatic_flags"] += [{"rule": error["rule"], "source": "offline_verifier_v3",
                                       "confirmed_by_human": False} for error in row["offline_recheck"]["errors"]]
        path = folder/"runs"/(row["id"]+".json")
        if not path.exists():
            save_result(folder, row)
        elif json.loads(path.read_text(encoding="utf-8")) != row:
            raise ValueError("comparison_copy_already_exists")
    export_html(fixtures, folder)
    return folder


if __name__ == "__main__":
    print(comparison())
