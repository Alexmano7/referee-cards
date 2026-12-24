# Referees: card tracker (project guide for Claude)

## What this project does
A local Python tool that counts **yellow and red cards per referee** in nine leagues, works out
adjusted per-referee rates, and projects cards for **upcoming fixtures**. Everything is written
to `data/referees.json`, which a dashboard will read later (plan phase 5).

| Key   | League               | football-data.org | Card file | Past referees from            | Timezone        |
|-------|----------------------|-------------------|-----------|-------------------------------|-----------------|
| `PL`  | Premier League       | `PL`              | `E0`      | football-data.org             | Europe/London   |
| `PD`  | La Liga              | `PD`              | `SP1`     | football-data.org             | Europe/Madrid   |
| `BL1` | Bundesliga           | `BL1`             | `D1`      | football-data.org             | Europe/Berlin   |
| `SA`  | Serie A              | `SA`              | `I1`      | football-data.org             | Europe/Rome     |
| `FL1` | Ligue 1              | `FL1`             | `F1`      | football-data.org             | Europe/Paris    |
| `PPL` | Liga Portugal        | `PPL`             | `P1`      | football-data.org + referee.observer gaps (407/703) | Europe/Lisbon |
| `GR`  | Super League Greece  | none (CSV league) | `G1`      | referee.observer (mid-2025 →) | Europe/Athens   |
| `BEL` | Belgian Pro League   | none (CSV league) | `B1`      | referee.observer (mid-2025 →) | Europe/Brussels |
| `SCO` | Scottish Premiership | none (CSV league) | `SC0`     | the card file's Referee column | Europe/London  |

Leagues were added on 2026-11-07 at the user's request (Serie A, Liga Portugal, Greece, Belgium, Scotland).
**Switzerland was deliberately skipped**: no free source has Swiss card counts.

## Working with the user
The user is a **beginner**. Explain each step in simple terms *before* running anything, define
jargon the first time it appears, and wait for an OK before installs, deletions or anything
else that leaves the machine.
**Pushing to GitHub needs no OK** (the user's standing instruction, 2026-11-08: "always push to github"):
after every commit, `git pull --rebase`, then `git push`, and report the pushed commit. Never force-push.

## Where the details are
Read the matching file before you work on that part.

| Part | File |
|---|---|
| Data sources, the join, statistics, the model, the picks, tested referee sources | `docs/HOW-IT-WORKS.md` |
| EuroLeague | `docs/EUROLEAGUE.md` |
| The dashboard page: design, rules for changing it, its data | `docs/DASHBOARD.md` |
| The desktop app | `docs/DESKTOP-APP.md` |
| A new data source, or anything decided before | `DECISIONS.md` |

## When you talk about picks and bets
- Card counts are noisy, so **don't overstate the edge** to the user.
- Each pick shows fair odds (1/p) and **minimum odds** (fair + 5%, rounded up). Tell the user to bet only at
  or above that. Bookmakers price better than "typical", so present it as a guide.
- Safe treble: **At 2.00 it is about break-even at best**: always say so and point to the minimum odds.
- EuroLeague picks: The typical player is not the bookmaker's price: say so.
- `config.RED_CARD_COUNTS_AS` (default 1) sets how many "cards" a red counts as, for card markets and
  the bet log. The user bets with **Stoiximan/Betano**; their exact rule wasn't confirmed online, so ask
  the user before changing it. A 35-point cap per player and second-yellow handling need player-level
  card events (possibly from API-Football).

## Bet log (`bets.py`, added 2026-11-07)
- `config/bets.csv`: placed_at, league, date, home, away (football-data.org names, as in `upcoming`),
  market (`match_cards` | `home_cards` | `away_cards` | `match_booking_points`), selection (over/under),
  line (half lines only), odds, stake, model_prob (the model's % for that selection at logging time), note.
- **"Log a bet …"** from the user: find the fixture in `uv run referees upcoming` or the fixtures table,
  take model_prob from the dashboard data (`prob_over_X`, or 100 minus it for under), append the row,
  confirm it back to the user, then refresh the dashboard's `bets` dataset (export, upload, update).
- `settle()` marks bets won/lost once the match is in the joined data. The dashboard shows them with totals
  (calc `bets_summary`).

## Dashboard
- **URL:** https://claude.ai/artifact/AAbaGSrga4xFAG6SG47hMZ (type "Dashboard", private to the user).
- **The user types `refresh`** (or `/refresh`) to run everything. The routine is the project skill
  `.claude/skills/refresh/SKILL.md`, and that skill is the source of truth. Since 2026-11-07, at the
  user's request, referee lookups are **saved automatically** (no confirmation step), still only for
  pairings a source states for that exact match. Found names are reported in the summary.

## Stack and why
- **Python 3.13** via **uv** (one tool for Python, the virtual environment and dependencies).
- `requests`, `python-dotenv`, `pandas`, `pypdf` (added 2026-11-07 with the user's OK, to read the
  RFEF's La Liga designation PDFs). Dev: `pytest`, `ruff`.
- **Machine quirk:** the Claude desktop app redirects writes to `AppData\Roaming`, which broke
  uv's default Python location. Python is installed in `C:\Users\worsh\.local\share\uv\python`.
  In Claude sessions, set `UV_PYTHON_INSTALL_DIR` to that path and add
  `C:\Users\worsh\.local\bin` to `PATH` before running `uv`.
- **Clock quirk:** `TZ=Europe/Athens date` in Git Bash here prints **UTC** (found 2026-11-22). For Athens time use
  Python: `datetime.now(ZoneInfo("Europe/Athens"))` through `uv run python`.

## Folder structure
```
Referees/
├─ pyproject.toml / uv.lock     # project + pinned dependencies
├─ .env.example                 # template: FOOTBALL_DATA_API_TOKEN=
├─ .env                         # real token. NEVER committed (in .gitignore)
├─ config/team_name_mapping.csv # created by suggest-mapping, then reviewed by hand
├─ config/referee_appointments.csv # upcoming referees found by Claude's web lookup, with sources
├─ config/model_params.json     # tuned model settings (written by `referees backtest`)
├─ config/bets.csv              # bet log (written by Claude on the user's request)
├─ docs/backtest.md / .json     # backtest report
├─ docs/*.md                    # details per topic, see "Where the details are"
├─ DECISIONS.md                 # decisions, with their dates
├─ dashboard/index.html         # the dashboard page (claude.ai files/index.html, and the desktop app)
├─ desktop/                     # desktop shortcut script + app icon
├─ src/referees/
│  ├─ config.py      # leagues, seasons, paths, token
│  ├─ fetch_csv.py   # football-data.co.uk download + read
│  ├─ fetch_api.py   # football-data.org download (rate-limited, cached) + parse
│  ├─ team_names.py  # mapping file, suggestions
│  ├─ join.py        # link API matches to CSV rows, unmatched report
│  ├─ stats.py       # referee stats, adjustments, projections, referees.json content
│  ├─ appointments.py    # looked-up referees: load, match names, apply to fixtures
│  ├─ team_stats.py      # card statistics per team, fixture split between teams
│  ├─ model.py           # probability model (referee/team/opponent factors, negative binomial)
│  ├─ backtest.py        # walk-forward backtest + settings tuning
│  ├─ bets.py            # bet log settlement
│  ├─ picks.py           # Hot Prediction rule
│  ├─ api_football.py    # API-Football client + free-plan probe
│  ├─ rfef.py            # download + read RFEF La Liga designation PDFs (rfef.es only)
│  ├─ csv_leagues.py     # GR/BEL/SCO matches + fixtures shaped like API rows
│  ├─ referee_observer.py # Greek/Belgian referee history from referee.observer
│  ├─ dashboard_export.py # flat row tables for the dashboard
│  ├─ euroleague.py       # EuroLeague schedules + box scores (download, parse)
│  ├─ euroleague_stats.py # EuroLeague referee/crew figures and player foul effect
│  ├─ euroleague_model.py # EuroLeague player projections and Hot Prediction picks
│  ├─ euroleague_backtest.py # walk-forward check of the EuroLeague picks
│  ├─ euroleague_export.py   # EuroLeague dashboard tables (el_*.json)
│  ├─ desktop/          # desktop app (window, local server, runtime, update job)
│  └─ cli.py         # `referees` command
├─ data/raw/{api,csv}/          # downloads (git-ignored)
├─ data/matches.csv             # joined match history (committed)
├─ data/unmatched.csv           # failed joins with reasons (committed)
├─ data/referees.json           # final output (committed; the dashboard reads it)
└─ tests/                       # pytest, offline, fixtures in tests/fixtures/
```

## Commands
- Install deps: `uv sync`
- Download everything: `uv run referees fetch`
- Suggest team-name mappings: `uv run referees suggest-mapping`
- Show 10 joined matches, failed joins and referee coverage: `uv run referees check`
- Build outputs: `uv run referees build` (or `update` = fetch + build)
- Upcoming fixtures and which lack a referee: `uv run referees upcoming`
- Backtest and tune the card model: `uv run referees backtest` (re-run after big data changes)
- Probe the API-Football free plan: `uv run referees api-football-probe`
- Greek/Belgian referee history: `uv run referees fetch-ro` (newest pages; `--full` for everything)
- Read an RFEF designation PDF: `uv run referees rfef-pdf "<pdf url on rfef.es>"` (saved to data/raw/rfef/)
- Dashboard tables: `uv run referees export-dashboard` (after `fetch`)
- EuroLeague: `uv run referees el-fetch` / `el-build` / `el-crew "A" "B" "C"` / `el-upcoming` /
  `el-backtest` / `el-export`
- Desktop app: `uv run referees app` (or the Desktop shortcut); shortcut: `desktop\make_shortcut.ps1`
- Tests: `uv run pytest`. Lint and format: `uv run ruff check .` / `uv run ruff format .`

## Conventions
- **Secrets:** the token lives only in `.env`. Never print or log it, and never ask the user to paste it in chat.
- Tests never call the network.
- Small commits, imperative messages. Git identity is set for this repo only.
- Dates are ISO `YYYY-MM-DD`. Seasons are stored as start year (2026) and shown as `2026/27`.

## GitHub and automation (Phase 4, done 2026-11-06)
- Public repo: https://github.com/Alexmano7/referee-cards (branch `main`, remote `origin`).
  Pushing uses Git Credential Manager (browser sign-in). `gh` CLI is not installed.
- `.github/workflows/daily-update.yml` runs at 04:00 and 05:00 UTC. A gate step lets only the run
  at 07:00 Athens time continue (it checks the `+0300`/`+0200` offset against `github.event.schedule`).
  It can also be started manually (`workflow_dispatch`). Steps: install uv 0.13.7 → `uv sync --locked`
  → pytest → `referees update` → commit the `data/*` outputs as github-actions[bot].
- **Real run time (found 2026-11-22):** GitHub starts the scheduled job 7-9 hours late. Every scheduled bot
  commit from 6 to 21 November landed 11:38-14:17 UTC (13:38-16:17 Athens), so don't tell the user it updates at 07:00.
- The token is the repository secret `FOOTBALL_DATA_API_TOKEN`.
- The first manual run (#1) succeeded and committed `cfbc65a` with complete data.
- **The bot commits `data/` every day.** Always `git pull` before working locally, and don't commit
  locally built `data/*` files (it causes merge conflicts).
- GitHub's scheduler uses UTC, so `date.today()` in CI is the UTC date (same day at 04:00–05:00 UTC).

## Next steps (from the user's plan)
- Phase 2 leftover: the user hand-checks 3 joined matches against match reports and marks the
  mapping rows `checked=yes`.
- Phase 5 was done here instead (the user decided everything is built in this project): see Dashboard.
- Watch whether football-data.org ever fills in upcoming referees. If it does, the API's referee
  automatically wins over the looked-up one.
- Every season: run `suggest-mapping` to add promoted teams.
