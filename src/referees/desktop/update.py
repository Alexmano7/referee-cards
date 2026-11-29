"""Update the desktop app's data: download, rebuild, then swap in the new tables.

The steps run one after another as separate processes (the same commands as in a terminal).
New tables are built in a temporary folder and only moved into `data/dashboard/` once the
football tables are complete and every file reads as JSON. If anything required fails,
the last good tables stay where they are.

Optional steps (git pull, EuroLeague) may fail without stopping the update: the app then
shows a warning, and the EuroLeague tables keep their previous version.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from referees.config import DATA_DIR, PROJECT_ROOT

STATE_DIR = PROJECT_ROOT / ".desktop"
TABLES_DIR = DATA_DIR / "dashboard"
AUTO_UPDATE_HOURS = 6  # on opening, update when the tables are older than this
STALE_HOURS = 24  # show a warning when the tables are older than this
STEP_TIMEOUT_S = 30 * 60
LOCK_STALE_S = 60 * 60
LOG_MAX_BYTES = 1_000_000

# Football tables that must all be present before a swap.
REQUIRED_TABLES = (
    "hot_picks",
    "hot_treble",
    "fixtures",
    "fixture_distribution",
    "referee_stats",
    "team_stats",
    "league_summary",
    "league_bars",
    "data_checks",
    "bets",
)


@dataclass
class Step:
    label: str
    args: list[str]
    required: bool = True


def _python() -> str:
    """The project's python.exe (not pythonw, so output can be read), else this one."""
    exe = Path(sys.executable)
    console = exe.with_name("python.exe")
    return str(
        console if exe.name.lower() == "pythonw.exe" and console.exists() else exe
    )


def cli(*args: str) -> list[str]:
    return [_python(), "-c", "from referees.cli import main; main()", *args]


def default_steps(tmp: Path) -> list[Step]:
    return [
        Step(
            "Get saved referee names (git pull)",
            ["git", "pull", "--ff-only", "-q"],
            False,
        ),
        Step("Download football matches", cli("fetch")),
        Step("Download EuroLeague games", cli("el-fetch"), False),
        Step("Build football tables", cli("export-dashboard", "--out", str(tmp))),
        Step("Build EuroLeague tables", cli("el-export", "--out", str(tmp)), False),
    ]


def tables_time(tables_dir: Path = TABLES_DIR) -> float | None:
    """When the current tables were built (file time of fixtures.json), or None."""
    f = tables_dir / "fixtures.json"
    return f.stat().st_mtime if f.exists() else None


def age_hours(tables_dir: Path = TABLES_DIR, now: float | None = None) -> float | None:
    t = tables_time(tables_dir)
    return None if t is None else ((now or time.time()) - t) / 3600


def needs_update(tables_dir: Path = TABLES_DIR, now: float | None = None) -> bool:
    age = age_hours(tables_dir, now)
    return age is None or age >= AUTO_UPDATE_HOURS


def secrets_from_env(path: Path = PROJECT_ROOT / ".env") -> list[str]:
    """Values of *TOKEN* / *KEY* entries in .env, so they can be blanked out of the log."""
    found = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            name, sep, value = line.partition("=")
            value = value.strip().strip("\"'")
            if (
                sep
                and value
                and any(w in name.upper() for w in ("TOKEN", "KEY", "SECRET"))
            ):
                found.append(value)
    return found


def redact(text: str, secrets: list[str]) -> str:
    for s in secrets:
        if len(s) >= 6:
            text = text.replace(s, "***")
    return text


def check_tables(tmp: Path) -> list[str]:
    """Problems with a freshly built set of tables (empty list = fine to swap in)."""
    problems = [
        f"{n}.json missing" for n in REQUIRED_TABLES if not (tmp / f"{n}.json").exists()
    ]
    for f in sorted(tmp.glob("*.json")):
        try:
            if not isinstance(json.loads(f.read_text(encoding="utf-8")), list):
                problems.append(f"{f.name} is not a list of rows")
        except (OSError, ValueError) as e:
            problems.append(f"{f.name} unreadable ({e})")
    return problems


def swap_in(tmp: Path, tables_dir: Path = TABLES_DIR) -> list[str]:
    """Move each new table over the old one (each move is atomic). Tables that weren't
    rebuilt (e.g. EuroLeague after its step failed) keep their previous version."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for f in sorted(tmp.glob("*.json")):
        os.replace(f, tables_dir / f.name)
        moved.append(f.name)
    return moved


class Lock:
    """A lock file, so two app windows never update at the same time."""

    def __init__(self, path: Path):
        self.path = path

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if (
            self.path.exists()
            and time.time() - self.path.stat().st_mtime > LOCK_STALE_S
        ):
            self.path.unlink(missing_ok=True)  # left behind by a crash
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        with os.fdopen(fd, "w") as f:
            f.write(f"{os.getpid()} {datetime.now(UTC).isoformat()}")
        return True

    def release(self) -> None:
        self.path.unlink(missing_ok=True)


@dataclass
class Status:
    running: bool = False
    step: str = ""
    step_no: int = 0
    steps: int = 0
    started_at: str | None = None
    finished_at: str | None = None
    ok: bool | None = None
    message: str = ""
    warnings: list[str] = field(default_factory=list)


class Updater:
    def __init__(
        self,
        tables_dir: Path = TABLES_DIR,
        state_dir: Path = STATE_DIR,
        steps=default_steps,
        cwd: Path = PROJECT_ROOT,
    ):
        self.tables_dir = tables_dir
        self.state_dir = state_dir
        self.steps = steps
        self.cwd = cwd
        self.status = Status()
        self._load_last()
        self._lock = Lock(state_dir / "update.lock")
        self._guard = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._cancelled = False
        self._secrets = secrets_from_env(cwd / ".env")

    # -- state on disk (the last result survives a restart) --
    def _state_file(self) -> Path:
        return self.state_dir / "last_update.json"

    def _load_last(self) -> None:
        try:
            last = json.loads(self._state_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for k in ("finished_at", "ok", "message", "warnings"):
            if k in last:
                setattr(self.status, k, last[k])

    def _save_last(self) -> None:
        s = self.status
        data = {
            "finished_at": s.finished_at,
            "ok": s.ok,
            "message": s.message,
            "warnings": s.warnings,
        }
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._state_file().write_text(json.dumps(data, indent=1), encoding="utf-8")

    def log(self, text: str) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        path = self.state_dir / "update.log"
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_suffix(".old.log"))
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with path.open("a", encoding="utf-8") as f:
            for line in redact(text, self._secrets).rstrip().splitlines():
                f.write(f"{stamp}  {line}\n")

    def snapshot(self) -> dict:
        s = self.status
        age = age_hours(self.tables_dir)
        return {
            "running": s.running,
            "step": s.step,
            "step_no": s.step_no,
            "steps": s.steps,
            "started_at": s.started_at,
            "finished_at": s.finished_at,
            "ok": s.ok,
            "message": s.message,
            "warnings": s.warnings,
            "tables_time": tables_time(self.tables_dir),
            "age_hours": age,
            "stale": age is None or age >= STALE_HOURS,
        }

    # -- running --
    def start(self) -> bool:
        """Start an update in the background. False if one is already running."""
        if not self._begin():
            return False
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def cancel(self) -> None:
        """Stop a running update (the window was closed). The old tables stay."""
        self._cancelled = True
        proc = self._proc
        if proc and proc.poll() is None:
            proc.kill()

    def run_now(self) -> bool:
        """Run an update in this thread (tests and the command line). True if it worked."""
        if not self._begin():
            return False
        self._run()
        return bool(self.status.ok)

    def _begin(self) -> bool:
        with self._guard:
            if self.status.running or not self._lock.acquire():
                return False
            self._cancelled = False
            self.status = Status(running=True, started_at=datetime.now(UTC).isoformat())
        return True

    def _run(self) -> None:
        s = self.status
        tmp = self.state_dir / "new_tables"
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            steps = self.steps(tmp)
            s.steps = len(steps)
            self.log("=== update started ===")
            for i, step in enumerate(steps, 1):
                if self._cancelled:
                    raise RuntimeError("stopped because the app was closed")
                s.step, s.step_no = step.label, i
                self.log(f"--- {i}/{len(steps)} {step.label}")
                ok, tail = self._exec(step.args)
                if not ok:
                    if self._cancelled:
                        raise RuntimeError("stopped because the app was closed")
                    if step.required:
                        raise RuntimeError(f"{step.label} failed: {tail}")
                    s.warnings.append(f"{step.label} failed: {tail}")
            problems = check_tables(tmp)
            if problems:
                raise RuntimeError("new tables incomplete: " + "; ".join(problems))
            moved = swap_in(tmp, self.tables_dir)
            s.ok = True
            s.message = f"Updated {len(moved)} tables."
            self.log(
                s.message
                + (" Warnings: " + " | ".join(s.warnings) if s.warnings else "")
            )
        except Exception as e:  # noqa: BLE001 - every failure must keep the old tables and be shown
            s.ok = False
            s.message = f"{e}. The previous data is still shown."
            self.log("FAILED: " + s.message)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            s.running = False
            s.step = ""
            s.finished_at = datetime.now(UTC).isoformat()
            self._proc = None
            self._save_last()
            self._lock.release()

    def _exec(self, args: list[str]) -> tuple[bool, str]:
        """Run one command, log its output, and return (worked, last line of output)."""
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self._proc = subprocess.Popen(
                args,
                cwd=self.cwd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=flags,
            )
            out, _ = self._proc.communicate(timeout=STEP_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            return False, "took longer than 30 minutes"
        except OSError as e:
            return False, str(e)
        text = out.decode("utf-8", errors="replace")
        self.log(text)
        lines = [
            ln.strip() for ln in redact(text, self._secrets).splitlines() if ln.strip()
        ]
        code = self._proc.returncode
        return code == 0, (lines[-1][:200] if lines else f"exit code {code}")
