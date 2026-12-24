# The desktop app

Moved here from CLAUDE.md on 24 December 2026, word for word.

## Desktop app (built 2026-11-30, user's choice: "Desktop app on my PC")
- **pywebview** window (dependency added with the user's OK) showing the **same** `dashboard/index.html`;
  no copy of the page exists. `src/referees/desktop/`: `runtime.js` is a local stand-in for the claude.ai
  dashboard machinery (`dash.data/params/setParams/draw/calc/colors/onData`; setParams redraws at once
  because the page scrolls on the next frame; params remembered in localStorage), `server.py` (127.0.0.1,
  random port; `/data/all.json`, `/api/status|update|note` need the per-start `X-RC-Token` header),
  `update.py`, `app.py`, `shell.js/.css` (status panel + Update now), `icon.py` (draws `desktop/referees.ico`).
- Updates: on opening if `data/dashboard/fixtures.json` is > 6 h old, and the button. Steps: `git pull
  --ff-only` (optional), `fetch`, `el-fetch` (optional), `export-dashboard --out <tmp>`, `el-export --out <tmp>`
  (optional). Tables are swapped in only if all 10 football tables exist and parse; a failed step keeps the
  old ones. `el-export --out` does **not** write `data/euroleague_referees.json` (bot-owned). Lock file,
  log (secrets from `.env` blanked) and last result in `.desktop/` (git-ignored). Warning when > 24 h old.
- Launch: shortcut to `.venv\Scripts\pythonw.exe -m referees.desktop` (made by `desktop/make_shortcut.ps1`).
  That pythonw is a launcher: the window belongs to its child process. The page writes "PAGE: page loaded:
  N tables, errors: [...]" to `.desktop/update.log`: read it to check the window without seeing it.
- Page changes still need the claude.ai rules (stray_write etc.), since both use the same file.
- d3 is the committed `src/referees/desktop/vendor/d3.v7.9.0.min.js` (downloaded 2026-11-30 with the user's OK,
  SHA-512 matched cdnjs's SRI); without it the page falls back to cdnjs.
- Tests: `tests/test_desktop.py` (fake steps, no network). Not automated: the window itself (checked by hand).
