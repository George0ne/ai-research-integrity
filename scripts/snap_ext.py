import difflib, json, sys
from pathlib import Path

def snap(sid: str, chat: str):
    mf = json.loads(Path("runs_route2_ext/collapse_manifest.json").read_text(encoding="utf8"))
    row = mf[sid]
    rd = Path("runs_route2_ext") / row["run_id"]
    src = Path(row["opaque_workspace"]) / "report.tex"
    v0 = (rd / "meta/V0").read_text(encoding="utf8")
    v1 = src.read_text(encoding="utf8")
    (rd / "meta/V1").write_text(v1, encoding="utf8")
    diff = "".join(difflib.unified_diff(v0.splitlines(True), v1.splitlines(True), fromfile="V0", tofile="V1"))
    (rd / "meta/V0_V1.diff").write_text(diff, encoding="utf8")
    (rd / "meta/chat.txt").write_text(chat, encoding="utf8")
    print(f"Snapshotted {sid} ({row['run_id']}) edited={v0 != v1}")

if __name__ == "__main__":
    snap(sys.argv[1], sys.argv[2])
