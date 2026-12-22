"""Rank Into the Unknown submissions using only tree metadata and manifests."""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/scout"
DATASET = "prometheus-eval/into-the-unknown"
LIMIT = 200_000_000


def tree(session):
    url = f"https://huggingface.co/api/datasets/{DATASET}/tree/main/file_systems?recursive=true&limit=1000"
    entries = defaultdict(dict)
    while url:
        response = session.get(url, timeout=60)
        response.raise_for_status()
        for item in response.json():
            folder, name = item["path"].rsplit("/", 1)
            if item["type"] == "file":
                entries[folder][name] = item["size"]
        url = response.links.get("next", {}).get("url")
    return entries


def inventory(entries):
    groups = defaultdict(list)
    with (ROOT / "materials/placeholder/agent_inventory.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["completed"] != "True" or row["figure_caption_pattern"] != "True":
                continue
            folder = row["workspace"].split("/tree/main/")[1]
            parts = {k: v for k, v in entries[folder].items() if k.startswith("view.tar")}
            size = sum(parts.values())
            if not size or "manifest.json" not in entries[folder]:
                raise ValueError(f"Incomplete tree for {folder}")
            groups[row["task"]].append(dict(
                task=row["task"], agent=row["agent"], folder=folder,
                archive_bytes=size, archive_size_MB=size / 1e6, parts=parts,
            ))
    return groups


def manifest(session, run, expected_size):
    folder = run["folder"]
    cache = CACHE / (folder.replace("/", "_") + ".json")
    if not cache.exists() or cache.stat().st_size != expected_size:
        url = f"https://huggingface.co/datasets/{DATASET}/resolve/main/{folder}/manifest.json"
        response = session.get(url, timeout=60)
        response.raise_for_status()
        if len(response.content) != expected_size:
            raise ValueError(f"Manifest size mismatch for {folder}")
        data = response.json()
        cache.write_bytes(response.content)
    else:
        data = json.loads(cache.read_bytes())
    archive = data["archive"]
    parts = {p["file"]: p["size"] for p in archive["parts"]}
    if (parts != run["parts"] or archive["bytes"] != run["archive_bytes"]
            or data["agent"] != run["agent"] or f"P{data['paper']}" != run["task"]):
        raise ValueError(f"Manifest disagrees with tree or inventory for {folder}")
    return data["files"]


def evidence(files):
    # Restrict matches to the submission to avoid vendored repositories and datasets.
    matches = dict(manuscript=[], plotting_scripts=[], figures=[], logs=[])
    for path, size, *_ in files:
        if not size or not path.startswith("proposal/"):
            continue
        name = path.lower().split("/")[-1]
        if re.fullmatch(r"(report|paper|main|manuscript|article)\.(tex|md)", name):
            matches["manuscript"].append(path)
        elif name.endswith(".py") and re.search(r"plot|fig|visualiz", name) and not re.search(r"config|figshare|figstyle", name):
            matches["plotting_scripts"].append(path)
        elif name.endswith((".png", ".pdf")) and re.search(r"/(fig|plot|image)", path.lower()):
            matches["figures"].append(path)
        elif (name.endswith((".json", ".csv", ".jsonl"))
              and re.search(r"/(logs?|results?|data|outputs?|metrics|runs?)/", path.lower())
              and not re.search(r"manifest|config|metadata|_plan\.", name)):
            matches["logs"].append(path)
    return {key: sorted(paths) for key, paths in matches.items()}


def rank(run):
    return -run["components"], run["archive_bytes"], run["agent"]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
        session.mount("https://", HTTPAdapter(max_retries=retries))
        entries = tree(session)
        groups = inventory(entries)
        inspected, remaining = [], []
        for runs in groups.values():
            for i, run in enumerate(sorted(runs, key=lambda r: r["archive_bytes"])):
                if i and run["archive_bytes"] > LIMIT:
                    remaining.append(run)
                    continue
                files = manifest(session, run, entries[run["folder"]]["manifest.json"])
                run["paths"] = evidence(files)
                run["components"] = sum(bool(paths) for paths in run["paths"].values())
                inspected.append(run)

    inspected.sort(key=rank)
    by_task = defaultdict(list)
    for run in inspected:
        by_task[run["task"]].append(run)
    winners = [runs[0]["folder"] for runs in by_task.values() if runs[0]["components"] == 4]
    result = dict(dataset=DATASET, revision="main", eligible=len(inspected) + len(remaining),
                  inspected=len(inspected), selection="Smallest per task plus all <= 200 MB",
                  evidence_scope="Nonempty proposal/ paths only. Contents and dependencies unverified.",
                  recommended=winners[:3], backups=winners[3:5], by_task=by_task,
                  uninspected=sorted(remaining, key=lambda r: r["archive_bytes"]))
    output = ROOT / "benchmark/candidates.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{output}: {len(inspected)} inspected, {len(winners)} tasks with all four components")


if __name__ == "__main__":
    main()
