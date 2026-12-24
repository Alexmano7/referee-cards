# The dashboard

The claude.ai page: its design, the rules for changing it and its data. Moved here from CLAUDE.md on 24 December 2026, word for word. To refresh the data, follow the `refresh` skill: it is the source of truth.

## Dashboard (claude.ai Artifact, built 2026-11-06; Floodlight design since 2026-11-07)
- **Design: "Floodlight"** (the user picked mockup C of 4 on 2026-11-07; mockups canvas:
  https://claude.ai/artifact/Mz64ooQi6gpRS35gXKKrTM). It's a deliberately single dark look: `.rc` re-points the
  dashboard colour tokens to the `--fl-*` palette (ground #0D1117, panels #161C25, yellow #F2C230, red
  #E5484D). Hot Prediction cards have a yellow-card rank badge; the safe treble is a light "bet slip"
  (`.rc-treble` re-points the tokens again); a league dropdown `#rc-league` replaced the tabs. Headings use
  a condensed system stack, because the dashboard can't load Google Fonts. The user asked for the logic to
  stay untouched: change looks via CSS and markup, and keep `data-draw` names and marks.
  Hot Prediction is a compact summary table (click a row to open the match; the full "why" is the row tooltip);
  smaller widths hide Why, then Kick-off/Typical/Referee. The safe treble sits full width above Upcoming fixtures
  (`.rc-stack`) as a compact slip: header with the minimum-odds pill, a legs table (click a leg to open the match)
  and a small track-record table; narrow widths hide Kick-off, Referee and Typical.
  Side rail (mockup A of 2, chosen 2026-11-08; canvas https://claude.ai/artifact/FDgQ5tWQXjZYgrQqU9ax21): `.rc-rail` holds
  the logo, the league dropdown and Bet / Research / Track links with live counts (draws `nav-hot`, `nav-treble`,
  `nav-fx`, `nav-refs`); the section in view is highlighted; the page content sits in `.rc-main` (now the `rc`
  container for the width queries). Below 56rem the rail becomes a sticky, sideways-scrolling link bar.
  Speed (2026-11-08): the referee, team and fixture tables are rebuilt only when their data, filters, sort or
  search change (`rc.unchanged`); picking a row only moves the highlight (`rc.markPicked`).
  The user chose this over GitHub Pages. It does not update by itself.
- Page source: `dashboard/index.html` (committed). It is stored in the dashboard as `files/index.html`
  (document `{text, edit}`). Written to the type's one-writer rules: text in the HTML, data in
  `data-draw` drawings, and every number marked with `data-source`.
  **Outside a drawing, scripts may set only** class, style, hidden, open, disabled, tabindex, value, checked,
  selected or aria-* (never `el.dataset.x = ...`): anything else fails the check as `stray_write`. Each `<script>` has its own
  scope, so share helpers via `window.rc`.
- Data: `uv run referees export-dashboard` writes 14 row tables (incl. `hot_picks`, `hot_treble`,
  `hot_picks_record`, `treble_record`) to `data/dashboard/` (git-ignored): `fixture_distribution`
  (key `fixture|i`), `model_quality` and `calibration` (from docs/backtest.json), `bets`,
  `team_stats` (key `league|team|season`; a Teams section and the match card read it),
  `referee_stats` (key `referee_id|league|season`, league `ALL` or a code, season `All seasons` or
  `2026/27`), `league_summary`, `league_bars`, `fixtures`, `data_checks`. Each is an uploaded asset
  referenced by `datasets/<same id>`. The page also defines a calc `fx_counts`.
- Filters are dash params (`league`, `season`, `minm`, `ref`, `fx` = the picked fixture); no query uses them.

## Referee lookup
- Referee lookup details: `appointments.py`. Names match a known referee when every word of the
  announced name is in the full name (single letters count as initials, so "S. Jablonski" works and
  so do Spanish surname-only names). Two possible matches count as none. Unmatched names are still
  shown, with the league-average projection, and listed in `data_quality.appointment_problems`.

## Older notes on refreshing (replaced by the `refresh` skill)
- Older notes on the same procedure:
  1. `git pull`, then `uv run referees fetch` (~1.5 min; downloads to the git-ignored `data/raw/`).
  2. **Referee lookup** (the user chose this, option 2): `uv run referees upcoming` lists the next
     14 days' fixtures, marking each MISSING, "lookup file" or football-data.org. For the MISSING ones,
     search the official appointment pages:
     - Bundesliga: DFB Datencenter, https://datencenter.dfb.de/global_referee_schedule (WebFetch
       works and lists every match).
     - Premier League: premierleague.com "referee appointments: Matchweek N". The page lists
       referees without fixtures, so pair them only from a source naming the match (club or news sites).
     - La Liga: rfef.es designaciones (the lists are PDFs, often unreadable) and news sites.
     - Ligue 1: ligue1.com / club and news sites.
     Only use a pairing a source states for that exact match, and never infer one from list order.
     (Since 2026-11-07 no OK is needed: see the refresh skill.) Append rows to
     `config/referee_appointments.csv` using the exact team names from `upcoming`. Keep old rows:
     they're history, and the API's own referee wins once it appears.
  3. `uv run referees export-dashboard`. It builds in memory from `data/raw` and never touches the
     bot's `data/*` files. It prints "Referees from web lookup used" and any PROBLEM lines: fix them.
  4. Upload the JSON files as assets (`upload_asset`, slug `4a393fa3-08c0-46a2-9b8d-8ce930678488`,
     up to 10 per call; the old Artifact/ArtifactData tools were replaced in December 2026).
  5. `db_write` `update` of each `datasets/<id>`: `source.url` (new `/_blob/…`),
     `updated: {at: <"Data generated at" time>, by: …}` and `edit`, pinned with `ifVersion`.
     If the page changed, `set` `files/index.html` from `dashboard/index.html` in the same call.
  6. **Old assets are not deleted** (user's decision, 2026-12-12: every delete needs its own approval
     prompt, and the old copies are unused). Read `data/users/me/check` (it only runs while the dashboard
     is open; no document can also mean it is closed), then commit the appointments file.
