"""Find out which project files a terminal command changed.

Claude Code reports the file name when an agent uses its edit tools. For a
terminal command (`printf ... > app.js`, `sed -i`, `npm run format`) it reports
only the command. So the hook looks at the project just before the command and
again just after it, and compares.

before() notes the files with unsaved changes and keeps a copy of their text,
because Git does not have it. The note stays in coord/.state on this computer
and is deleted when the command ends. after() returns what is different.

Files that a command only brought in from Git (pull, switch, restore) are not
edits, so they are left out. Files Git ignores are left out too. Changes made by
a command that is still running in the background are not seen.
"""

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "coord"))

from live_sync import FILE_LIMIT, SECRET_NAMES, SKIP_FOLDERS, project_files, read_file, shareable  # noqa: E402

NOTES = ROOT / "coord/.state/commands"
KEEP_TEXT = 3_000_000          # characters of unsaved text copied before one command
OLD_NOTE_SECONDS = 24 * 3600   # a refused command never ends, so its note is removed later
UNFINISHED = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")


def git(*args: str) -> bytes | None:
    """Git's output, or None when it failed. Never takes the lock the command itself may need."""
    try:
        result = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def names(output: bytes | None) -> set[str]:
    return {path for path in (output or b"").decode(errors="replace").split("\0")
            if shareable(path) and not SKIP_FOLDERS.intersection(path.split("/"))}


def look() -> dict:
    """Where the project stands: the commit, its log, and the files with unsaved changes."""
    folder = git("rev-parse", "--absolute-git-dir")
    if folder is None:  # not a Git project: every file counts as unsaved
        return {"head": None, "log": 0, "unfinished": False, "folder": None, "unsaved": set(project_files())}
    folder = Path(folder.decode().strip())
    head = (git("rev-parse", "--verify", "-q", "HEAD") or b"").decode().strip() or None
    tracked = git("diff", "--name-only", "--relative", "--no-renames", "-z", "HEAD") if head else git("ls-files", "-z")
    untracked = git("ls-files", "-o", "--exclude-standard", "-z")
    if tracked is None or untracked is None:
        raise OSError("Git did not answer in time")
    log = folder / "logs/HEAD"
    return {
        "head": head, "log": log.stat().st_size if log.is_file() else 0, "folder": folder,
        "unfinished": any((folder / name).exists() for name in UNFINISHED),
        "unsaved": names(tracked) | names(untracked),
    }


def note_file(command_id: str) -> Path:
    return NOTES / f"{hashlib.sha256(command_id.encode()).hexdigest()[:16]}.json"


def before(command_id: str) -> None:
    started = time.time()
    now = look()
    files, room = {}, KEEP_TEXT
    for path in sorted(now["unsaved"]):
        there = os.path.lexists(ROOT / path)
        text = read_file(path)[0] if there and room > 0 else None
        room -= len(text or "")
        files[path] = [there, text]
    NOTES.mkdir(parents=True, exist_ok=True)
    # These copies must never reach a commit, even in a project whose .gitignore misses them.
    guard = NOTES / ".gitignore"
    if not guard.is_file():
        guard.write_text("*\n")
    for old in NOTES.glob("*.json"):
        if started - old.stat().st_mtime > OLD_NOTE_SECONDS:
            old.unlink(missing_ok=True)
    note_file(command_id).write_text(json.dumps(
        {"started": started, "head": now["head"], "log": now["log"], "unfinished": now["unfinished"], "files": files}))


def committed(folder: Path | None, log_size: int) -> set[str]:
    """Files in the commits this command made. Git's log says how each new commit came about."""
    if folder is None:
        return set()
    try:
        with (folder / "logs/HEAD").open("rb") as log:
            log.seek(log_size)
            lines = log.read().decode(errors="replace").splitlines()
    except OSError:
        return set()
    paths = set()
    for line in lines[-20:]:
        ids, _, action = line.partition("\t")
        if action.startswith(("commit:", "commit (initial):", "commit (amend):")):
            paths |= names(git("show", "--format=", "--name-only", "--relative", "--no-renames", "-z", ids.split()[1]))
    return paths


def text_at(commit: str | None, path: str) -> tuple[bool, str | None]:
    """(was the file in that commit, its text). No text for a binary file."""
    data = git("show", f"{commit}:./{path}") if commit else None
    if data is None:
        return False, None
    try:
        return True, None if b"\0" in data or len(data) > FILE_LIMIT else data.decode()
    except UnicodeDecodeError:
        return True, None


def after(command_id: str) -> tuple[list[dict], bool, float]:
    """(edits, whether other files moved too, when the command started).

    An edit is {"path", "old", "new", "created", "deleted"}. old and new are
    None when the text cannot be shown: a secret, binary or very large file.
    """
    file = note_file(command_id)
    try:
        note = json.loads(file.read_text())
    except (OSError, ValueError):
        return [], False, 0.0
    file.unlink(missing_ok=True)
    now = look()
    earlier = note["files"]
    moved = now["head"] != note["head"] or bool(set(earlier) - now["unsaved"])
    if now["unfinished"] and not note["unfinished"]:
        return [], True, note["started"]  # a merge stopped halfway: these are not this agent's edits
    new_commits = committed(now["folder"], note["log"])
    edits = []
    for path in sorted(now["unsaved"] | new_commits | set(earlier)):
        place = ROOT / path
        there = os.path.lexists(place)
        if there:
            stat = place.stat() if place.is_file() else None
            if not stat or max(stat.st_mtime, stat.st_ctime) < note["started"]:
                continue  # untouched by this command
            if path not in now["unsaved"] and path not in new_commits:
                continue  # put back to what Git has
        was_there, old = earlier[path] if path in earlier else text_at(note["head"], path)
        if not there and not was_there:
            continue
        new = read_file(path)[0] if there else None
        if there and was_there and old is not None and old == new:
            continue  # rewritten with the same text
        if SECRET_NAMES.search(place.name) or (there and new is None):
            old = None
        edits.append({"path": path, "old": old, "new": new, "created": not was_there, "deleted": not there})
    return edits, moved, note["started"]
