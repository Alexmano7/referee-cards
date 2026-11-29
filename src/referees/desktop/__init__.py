"""The desktop app: the dashboard page in its own window, fed by local files.

- `runtime.js` is a small local stand-in for the claude.ai dashboard machinery (`dash.*`).
- `server.py` serves the page, the tables and the update controls on 127.0.0.1 only.
- `update.py` downloads new data and rebuilds the tables, keeping the last good copy.
- `app.py` opens the window (pywebview).

Everything the app writes lives in git-ignored places (`data/dashboard/`, `data/raw/`,
`.desktop/`), so the GitHub job's daily commits never conflict with it.
"""
