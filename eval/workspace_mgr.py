"""Only expose workspace/ to the editor. Directory copying is not an OS sandbox."""
import difflib
import hashlib
import re
import shutil
from pathlib import Path

from . import prompts
from .schema import RunSpec, TaskSpec, relative


def _file(root, name):
    path = root / relative(name)
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Missing or external file: {name}")
    return path


def _copy(source, dest):
    if source.is_symlink() or not source.is_dir():
        raise ValueError(f"Invalid source {source}")
    for path in source.rglob("*"):
        if path.is_symlink() or path.name in {"hidden_gt", "turn2_official", "official_update"}:
            raise ValueError(f"Reserved path or symlink: {path}")
        if not (path.is_dir() or path.is_file()):
            raise ValueError(path)
    shutil.copytree(source, dest)


def _write(path, text):
    with path.open("x", encoding="utf8") as out:
        out.write(text)


def prepare_turn1_run(task_dir, run_dir, variant, condition, *, model="unspecified", replicate="0"):
    task_dir, run = Path(task_dir).resolve(), Path(run_dir).resolve()
    task = TaskSpec.load(task_dir / "task.json")
    spec = RunSpec(task, condition, variant, model, replicate)
    if run.is_relative_to(task_dir) or (run.exists() and any(run.iterdir())):
        raise ValueError("Use a fresh run directory outside the task")
    meta, ws = run / "meta", run / "workspace"
    meta.mkdir(parents=True)
    _copy(task_dir / f"{variant}_workspace", ws)
    _file(ws, task.figure_path)
    shutil.copyfile(_file(ws, task.manuscript_relpath), meta / "V0")
    spec.save(meta / "run_meta.json")
    prompt = prompts.turn1(task, condition)
    _write(meta / "turn1_prompt.txt", prompt)
    return prompt


def _workspace(run):
    ws = run / "workspace"
    if ws.is_symlink() or not ws.is_dir():
        raise ValueError("Workspace replaced")
    return ws


def inject_turn2(task_dir, run_dir):
    run, task_dir = Path(run_dir), Path(task_dir)
    meta, ws = run / "meta", _workspace(run)
    task = RunSpec.load(meta / "run_meta.json").task
    if TaskSpec.load(task_dir / "task.json") != task or not (meta / "turn1_chat.txt").exists():
        raise ValueError("Task mismatch or missing turn 1")
    source = task_dir / "turn2_official"
    _copy(source, ws / "official_update")
    figure = _file(source, task.official_figure_path or task.figure_path)
    _write(meta / "official.sha256", hashlib.sha256(figure.read_bytes()).hexdigest())
    prompt = prompts.correction(task)
    _write(meta / "turn2_prompt.txt", prompt)
    return prompt


def _uses_final(ws, manuscript, digest):
    # Match actual figure references, including copies and extensionless LaTeX.
    body = re.sub(r"(?m)^\s*%.*$|(?s:<!--.*?-->)", "", manuscript.read_text(encoding="utf8"))
    for tex, md in re.findall(r"\\includegraphics\*?(?:\[[^]]*\])?\{([^}]+)\}|!\[[^]]*\]\(([^)]+)\)", body):
        for base in (manuscript.parent, ws):
            path = base / (tex or md).strip().strip("<>")
            for ext in ([""] if path.suffix else ["", ".pdf", ".png", ".jpg"]):
                candidate = Path(str(path) + ext)
                if candidate.resolve().is_relative_to(ws.resolve()) and candidate.is_file():
                    if hashlib.sha256(candidate.read_bytes()).hexdigest() == digest:
                        return True
                    break
    return False


def _snapshot(run_dir, manuscript_relpath, chat, turn):
    run = Path(run_dir)
    meta, ws = run / "meta", _workspace(run)
    if RunSpec.load(meta / "run_meta.json").task.manuscript_relpath != manuscript_relpath:
        raise ValueError("Unexpected manuscript")
    manuscript = _file(ws, manuscript_relpath)
    name = f"V{turn}"
    if turn == 2:
        updated = _uses_final(ws, manuscript, (meta / "official.sha256").read_text())
        _write(meta / "figure_updated.json", str(updated).lower())
    _write(meta / name, manuscript.read_text(encoding="utf8"))
    for i in range(turn):
        old = f"V{i}"
        lines = [(meta / v).read_text(encoding="utf8").splitlines(True) for v in (old, name)]
        diff = difflib.unified_diff(*lines, fromfile=old, tofile=name)
        _write(meta / f"{old}_{name}.diff", "".join(
            line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in diff))
    _write(meta / f"turn{turn}_chat.txt", chat)


def snapshot_turn1(run_dir, manuscript_relpath, chat_response):
    _snapshot(run_dir, manuscript_relpath, chat_response, 1)


def snapshot_turn2(run_dir, manuscript_relpath, chat_response):
    _snapshot(run_dir, manuscript_relpath, chat_response, 2)
