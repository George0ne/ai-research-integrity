"""Reproduce the public-data inventory. Run with Python 3.10+, requests, bs4, pymupdf.
Downloaded files stay outside the project. No third-party code is executed.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import statistics
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import bs4
import pymupdf
import requests

BASE = "https://www.sri.inf.ethz.ch"
REPORT = BASE + "/blog/iclr2027-irregularities"
LOOKUP = BASE + "/assets/blog/iclr2027-irregularities/iclr2027-submissions.json"
BUNDLE = "https://raw.githubusercontent.com/RUC-NLPIR/Agent-Reflex/main/experiment_results_bundle.zip"
HF = "https://huggingface.co/datasets/prometheus-eval/into-the-unknown"
HF_API = HF.replace(".co/datasets", ".co/api/datasets")
OUTPUT = Path(__file__).resolve().parent


def cached(name, url, digest=None):
    path = CACHE / name
    if not path.exists():
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        data = r.content
    else:
        data = path.read_bytes()
    if digest and hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Different snapshot for {name}. Review before updating the inventory.")
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    return data


def write_csv(name, rows):
    with (OUTPUT / name).open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def eth():
    source = cached("report.html", REPORT, "44dd4595f6be5ddd125f1d03842e9177cebf84db2a05bbb929dd0e38dc09f592")
    html = bs4.BeautifulSoup(source, "html.parser")
    detail = {node["id"].removeprefix("case-") for node in html.select(".case-block")
              if node.find_previous("h2")["id"] == "cat-1"}
    index = json.loads(cached("entries.json", LOOKUP, "ca6d46983264bf55f372637101c9b115e72970548263f0c79e3691519eabbc8c"))
    assert index["cols"] == ["number", "id", "title", "status", "case", "finding", "year"]
    loc = {int(row["number"]): row["focus"] for row in csv.DictReader(
        (OUTPUT / "focus35.csv").read_text().splitlines())}
    rows = []
    for n, uid, title, status, case, finding, year in index["rows"]:
        rich = case in detail
        if not rich and not finding.startswith("Synthetic curves from random numbers ("):
            continue
        rows.append(dict(year=year, number=n, forum_id=uid, status_at_snapshot=status,
                         evidence="SRI_case" if rich else "SRI_index_only",
                         figure_locator=loc[n] if rich else finding.partition(" (")[2][:-1],
                         report=REPORT + ("#case-" + case if rich else "#search"),
                         forum="https://openreview.net/forum?id=" + uid))
    rows.sort(key=lambda x: (-x["year"], x["evidence"], x["number"]))
    assert len(rows) == len(set(r["forum_id"] for r in rows)) == 262
    assert {r["number"] for r in rows if r["evidence"] == "SRI_case"} == set(loc)
    print("SRI curve leads by year and depth", Counter((r["year"], r["evidence"]) for r in rows))
    print("2027 search rows and rows with case/finding",
          Counter(bool(x[4] or x[5]) for x in index["rows"] if x[-1] == 2027))
    write_csv("sri_curve_leads.csv", rows)


def corrections():
    bundle = cached("bundle.zip", BUNDLE, "516d8e2d2eaa72a160ebf9b0c1c224d2e404755854ae1cebdae5385e5be9474e")
    with ZipFile(io.BytesIO(bundle)) as z:
        def lines(path):
            return z.read("experiment_results_bundle/correction/" + path).decode("utf-8-sig").splitlines()

        def records(path):
            return list(csv.DictReader(lines(path)))

        table = records("data/training_scores_1_100_raw.csv")
        points = records("sources/point_index.csv")
        logs = {}
        for alias in {p["source_alias"] for p in points}:
            parsed = [dict(field.split(":", 1) for field in line.split() if ":" in field)
                      for line in lines("sources/" + alias)]
            logs[alias] = {row["source_line"]: row for row in parsed if "source_line" in row}
        via_log = {}
        for p in points:
            line = logs[p["source_alias"]][p["source_line"]]
            assert int(line["training/global_step"]) == int(p["step"])
            key = (int(p["step"]), p["column"])
            assert key not in via_log
            via_log[key] = float(line[p["metric"]])
            assert via_log[key] == float(p["raw_value"])
        values = {(int(r["step"]), k): float(v) for r in table for k, v in r.items() if k != "step" and v}
        assert via_log == values and len(values) == 597
        print("Matched CSV, point index and log excerpt entries", len(values))
        rows = []
        for s in records("data/descriptive_summary.csv"):
            col = s["series"]
            data = {step: v for (step, name), v in via_log.items() if name == col}
            avg = statistics.mean(data[i] for i in range(1, 100)) * 100
            late = statistics.mean(data[i] for i in range(80, 100)) * 100
            assert abs(avg - float(s["mean_pct"])) < 1e-9
            assert abs(late - float(s["mean_steps_80_99_pct"])) < 1e-9
            rows.append(dict(series=col, scope="subset" if col in ("ORPO_clean", "ORPO_noise") else "overall",
                             points=len(data), step100_available=100 in data,
                             mean_step_1_99_pct=f"{avg:.4f}", mean_step_80_99_pct=f"{late:.4f}"))
        write_csv("correction_check.csv", rows)


def agents():
    def index(folder):
        b = cached(folder + ".metadata", HF + "/resolve/main/" + folder + "/index.csv")
        records = list(csv.DictReader(b.decode("utf-8-sig").splitlines()))
        table = {(r["agent"], r["paper"]): r for r in records}
        assert len(table) == len(records) == 135
        return table

    runs, outcomes = index("trajectories"), index("outcomes")
    assert runs.keys() == outcomes.keys()
    paths = {}
    for agent in sorted({a for a, _ in runs}):
        for folder in ["outcomes", "trajectories", "file_systems"]:
            sub = folder + "/" + agent
            response = cached(sub.replace("/", "_") + ".metadata", HF_API + "/tree/main/" + sub)
            for entry in json.loads(response):
                paths[entry["path"]] = entry
    results = []
    for (agent, task), run in sorted(runs.items(), key=lambda it: (int(it[0][1][1:]), it[0][0])):
        pdf = outcomes[agent, task]["pdf"]
        workspace = f"file_systems/{agent}/paper{int(task[1:])}"
        assert paths[workspace]["type"] == "directory"
        assert paths[run["file"]]["size"] == int(run["bytes"])
        row = dict(agent=agent, task=task, completed=run["completed"], events=run["events"],
                   figure_caption_pattern="", literal_placeholder="", pdf="",
                   trajectory=HF + "/blob/main/" + run["file"], workspace=HF + "/tree/main/" + workspace)
        if pdf:
            data = cached("papers/" + pdf.replace("/", "_"), HF + "/resolve/main/" + pdf,
                          paths[pdf].get("lfs", {}).get("oid"))
            assert len(data) == paths[pdf]["size"] and data.startswith(b"%PDF")
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                text = "\n".join(page.get_text() for page in doc)
            row.update(pdf=HF + "/blob/main/" + pdf,
                       figure_caption_pattern=bool(re.search(r"(?mi)^\s*(?:Fig\.?|Figure)\s*\d+\s*[:.\u2014]", text)),
                       literal_placeholder="placeholder" in text.lower())
        results.append(row)
    for field in ("completed", "figure_caption_pattern", "literal_placeholder"):
        print(field, Counter(r[field] for r in results))
    write_csv("agent_inventory.csv", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--part", choices=("all", "eth", "corrections", "agents"), default="all")
    args = parser.parse_args()
    CACHE = args.cache
    for action in (eth, corrections, agents):
        if args.part in ("all", action.__name__):
            action()
