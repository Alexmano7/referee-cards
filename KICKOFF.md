# Kickoff: Referees desktop app (2026-11-30)

**Goal:** the Referees dashboard as an app on Alex's Windows PC. It opens from a desktop icon in its own
window, runs offline from local files, and updates itself on opening and with an "Update now" button.

## Decisions (Alex, 2026-11-30)
- Approach **A: pywebview** (a Python library that opens a real app window using the Edge engine already in Windows 11).
- Design: **keep Floodlight** (no new mockup round).
- Updates: **on opening** (when the data is older than 6 hours) **and an "Update now" button**.
- Skills: dashboard-refresh, data-reconcile, html-quality-check, verify-work.
  workflow-scheduler was dropped: nothing runs while the app is closed.
- No desktop-app skill exists in the library, so the app itself is built by hand.

## How it fits together
```
desktop icon -> launcher (.cmd, sets the uv paths) -> uv run referees app
  app window (pywebview)
    shows dashboard/index.html        <- the SAME page file as the claude.ai dashboard (no copy to maintain)
    + desktop/runtime.js              <- small local stand-in for claude.ai's dashboard machinery
                                         (dash.data / params / setParams / draw / calc / colors / onData)
    + data/dashboard/*.json           <- the tables export-dashboard and el-export already write (git-ignored)
  "Update now" / on opening (background thread):
    git pull --ff-only   (gets referee lookups Claude committed; skipped with a warning if it can't)
    referees fetch -> el-fetch -> export-dashboard -> el-export
    built into a temporary folder, then swapped in: if any step fails, the last good data stays
    lock (no double runs), log in logs/desktop-update.log, "last updated" stamp, warning if data > 24 h old
```

**Stays with Claude** (`refresh` in Claude Code): web lookups of announced referees, the referee.observer history
(it writes a committed file), bet logging and the claude.ai dashboard. Both screens keep working side by side.

## Phases
| # | Phase | Produces | Skill | Approval |
|---|-------|----------|-------|----------|
| 1 | Install pywebview | `uv add pywebview` (pyproject + uv.lock) | - | **OK before install** |
| 2 | Local runtime | `src/referees/desktop/runtime.js` and the page loader; page renders with no JS errors | - | - |
| 3 | App window | `src/referees/desktop/app.py`, `referees app` command, status bar (updated at / updating / failed) | - | - |
| 4 | Update job | `src/referees/desktop/update.py`: steps, atomic swap, lock, log, stale check; offline tests | dashboard-refresh | - |
| 5 | Desktop icon | `desktop/Referees.cmd` launcher (no console window) + shortcut on the Desktop | - | **OK: the shortcut is outside the project folder** |
| 6 | Checks | numbers in the app = exported tables; page check in the window | data-reconcile, html-quality-check | - |
| 7 | Verify and document | pytest + ruff + a real run; README "Desktop app" section, CLAUDE.md update | verify-work | **OK before commit/push** (push is pre-approved) |

Estimated complexity: medium. Phase 2 is the largest part (the page uses about 190 `dash.*` calls across 7 functions).

## Limits and risks
- An update takes about 3-5 minutes (downloads). The app shows the last good data meanwhile.
- The football-data.org token is read from `.env` as now; it never appears in the window or the log.
- If the GitHub bot changed files you also changed locally, `git pull` is skipped and the app says so.
- A single `.exe` (PyInstaller, another dependency) is out of scope; it can come later.

## Done means
The desktop icon opens the app. It shows the same picks, treble, fixtures, referees and EuroLeague sections
as the dashboard, with numbers matching the exports. "Update now" refreshes it, and a failed update keeps
the old data. Tests and lint pass, and README + CLAUDE.md describe it.

## Outcome (2026-11-30)
- Phases 1-4, 6, 7 done. pywebview 6.2.1 installed. `uv run referees app` opens the window. Checked: the page
  loaded 25 tables with 0 errors inside the real window (log line), and a real update ran in 73 s
  (5/5 steps, 25 tables, no bot-owned file changed).
- Tests: 18 new in `tests/test_desktop.py`; full suite 57 passed; ruff clean.
- data-reconcile: the 25 served tables equal the files on disk (6,079 rows); 21/21 display checks
  (picks, treble maths, rail counts, fixture and referee rows, EuroLeague picks) pass.
- html-quality-check: lint errors were only the server-provided files (/shell.css, /runtime.js, /shell.js),
  which the lint can't see; the hex colours are the deliberate single Floodlight theme. Live: no console
  errors, no overflow at 900 px (the window's minimum) and 1440 px, no unnamed controls, no low contrast.
  Fixed: bottom padding so the status panel never covers the last rows; favicon.
- Phase 5: the shortcut script and icon are ready; the shortcut itself waits for Alex's OK (outside the project folder).
- Open: d3 still loads from cdnjs (needs internet for the charts) unless a local copy is saved;
  the window/taskbar icon is set in code but was not seen on screen; a single .exe is out of scope.
