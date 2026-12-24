# Referee card tracker

Counts **yellow and red cards per referee** in nine leagues: the Premier League, La Liga,
Bundesliga, Serie A, Ligue 1, Liga Portugal, Super League Greece, Belgian Pro League and the
Scottish Premiership over the current season and the two before it. It works out fair "adjusted" averages
and projects how many cards to expect in upcoming matches. The result is one file,
`data/referees.json`.

**Where the data comes from**
- [football-data.org](https://www.football-data.org): who refereed each match, and upcoming fixtures (needs a free token).
- [football-data.co.uk](https://www.football-data.co.uk): how many cards were shown in each match (free CSV files).

The two sites spell team names differently, so `config/team_name_mapping.csv` says which names
belong together.

## What you need
- Windows, with **uv** installed (it installs Python for you).
- A free football-data.org token (it arrives by email when you register).

## First-time setup
1. Open a terminal in this folder.
2. Install the libraries:
   ```bash
   uv sync
   ```
3. Copy `.env.example` to a new file called `.env` in the same folder. Open it and paste your token
   after `FOOTBALL_DATA_API_TOKEN=`. **Never share or commit `.env`.** Git already ignores it.

## Using it
| Command | What it does |
|---|---|
| `uv run referees fetch` | Downloads the data (takes about 1.5 minutes because of the API's 10-calls-per-minute limit). |
| `uv run referees suggest-mapping` | Fills the team-name mapping with suggestions. Open the file and check them, then change `checked` to `yes`. |
| `uv run referees check` | Shows 10 joined matches to check by hand, lists matches that failed to join, and says whether referee names arrived for every league. |
| `uv run referees build` | Writes `data/matches.csv`, `data/unmatched.csv` and `data/referees.json`. |
| `uv run referees update` | `fetch` + `build` in one go (what the daily job will run). |

## EuroLeague referees (basketball)
On the dashboard behind the **Football | EuroLeague** switch in the menu, and part of the daily job.
Data comes from the official EuroLeague live data feed: three seasons (2024/25 to 2026/27), playoffs
and Final Four included.

| Command | What it does |
|---|---|
| `uv run referees el-fetch` | Downloads schedules and box scores (first time ~15 minutes at one request per second; afterwards only new games). |
| `uv run referees el-build` | Writes `data/euroleague_referees.json`: per referee fouls, free throws made/attempted (home and away) and the player foul effect, plus per-player season figures. |
| `uv run referees el-crew "Name 1" "Name 2" "Name 3"` | A crew's expected fouls and free throws per game, compared with the league average. Surnames are enough if they're unique. |
| `uv run referees el-upcoming` | The next 7 days of games, with each crew's figures once it is announced. |
| `uv run referees el-backtest` | Checks the player picks on past weeks (each week predicted from earlier games only) and writes `docs/el_backtest.md`. |
| `uv run referees el-export` | Builds the EuroLeague dashboard tables in `data/dashboard/` (picks, games, players, referees). |

- **EuroLeague Hot Prediction** = up to 5 player bets (fouls, fouls drawn, free throws made) where the
  model differs most from a typical player in the same role. The shown chances are corrected by the
  backtest, where the picks won about 66%. Bet only at the "Bet at" odds or higher.

- **Factor** = the referee (or crew) compared with an average one: 1.05 means 5% more.
- **Player foul effect** = how many fouls players commit (or draw) with this referee compared with
  their own usual rate per minute: 1.10 means 10% more than usual.
- Each game counts for all three referees, so partners' effects partly mix; it evens out over many games.

## Understanding the numbers
- **Cards** = yellows + reds. **Booking points** = 10 per yellow, 25 per red.
- **Adjusted** rates count recent seasons more (this season 1, last season 0.6, the one before 0.36).
  They also pull referees with few matches toward their league's average, so a referee with 3 wild
  matches doesn't top the table.
- **pct_over_4_5** = the percentage of a referee's matches with 5 or more cards.
- **Projected cards** for a fixture = the referee's adjusted rate, scaled by how card-heavy the two
  teams' matches usually are.
- ⚠️ **Premier League caveat:** football-data.co.uk counts a second-yellow sending-off as *just a red*
  in English files, but as *a yellow plus a red* in the other three leagues.

## Automatic daily update
GitHub runs the update every day at **07:00 Athens time** and saves the new
`data/referees.json` to the repository (see the **Actions** tab).
- **Run it now:** Actions → **Daily update** → **Run workflow**.
- **The token** is stored as the repository secret `FOOTBALL_DATA_API_TOKEN`
  (Settings → Secrets and variables → Actions). If you get a new token, update it there and in `.env`.
- **If a run fails** (red cross), click it to read the error. A failed run never overwrites
  the last good data.
- **Working on your PC:** the daily job saves new data every morning, so run `git pull` first
  to get the latest version before changing anything.

## Dashboard
A private dashboard on claude.ai: <https://claude.ai/artifact/AAbaGSrga4xFAG6SG47hMZ>
- **League tabs** and filters for season and minimum matches, plus a search box.
- **Headline figures:** cards and booking points per match, and the share of matches over 4.5 cards.
- **Charts and tables:** a chart comparing the leagues, upcoming fixtures with projections, and a
  sortable referee table (click a referee for their season-by-season record).
- **It does not update by itself.** To get the latest numbers, open this project in Claude Code
  and say **"refresh my referee dashboard"**.
- **Referees for upcoming matches:** the free football-data.org data names a referee only after
  the match. When you refresh, Claude also looks up announced referees on the leagues' official
  appointment pages, shows you what it found with sources, and saves them in
  `config/referee_appointments.csv`. Projections then use that referee's record, and the
  fixtures table shows where each name came from.
- **Teams:** a sortable table of cards each team receives (per match, home and away,
  over 1.5 / 2.5 cards), its opponents' cards and its matches' totals.
- **Match card:** click a fixture to see the projection split between the two sides, the
  referee's history with each team, and both teams' card records side by side.
- **Hot Prediction:** up to 5 card bets this week where the model differs most from a typical match,
  each with the minimum odds worth taking and the reasons. They're updated every time you type
  **refresh** in Claude Code, and their past track record is shown underneath.
  Below them is a **safe treble**: 3 safe bets from 3 matches with combined odds of about 2.00. It
  won about half the time in testing, so it only pays at the minimum combined odds shown.
- **Chances and fair odds:** every upcoming match shows the card model's expected cards, the
  chance of over 3.5 / 4.5 / 5.5 cards and fair odds (1 ÷ chance, no bookmaker margin). Click a match
  for each side's chances, the chance of every card count, the reasons ("why"), and an **odds check**
  that compares your bookmaker's odds with the model.
- **Bet log:** tell Claude "log a bet: … over 4.5 cards at 2.05, stake 10"; bets are settled
  automatically from the card data and totalled on the dashboard.
- **Model quality:** how well the model predicted matches it had not seen (from `uv run referees
  backtest`), compared with simpler methods. The edge is real but small; card counts are very random.
- To see which upcoming matches still lack a referee:
  ```bash
  uv run referees upcoming
  ```
- The page's source is `dashboard/index.html`. Its data tables come from:
  ```bash
  uv run referees export-dashboard
  ```

## Desktop app
The same dashboard in its own window on your PC, working from local files (no claude.ai needed).
- **Open it:** double-click the **Referee cards** shortcut on the Desktop, or run `uv run referees app`.
  To (re)create the shortcut: `powershell -ExecutionPolicy Bypass -File desktop\make_shortcut.ps1`.
- **Updates:** when it opens and the data is more than 6 hours old, and whenever you click
  **Update now** (bottom right). An update takes 1-5 minutes: it pulls the referee names Claude saved
  (`git pull`), downloads new matches and EuroLeague games, and rebuilds every table. You keep
  seeing the old data meanwhile, and **if a step fails the previous data stays** (the panel says why).
- **What still needs Claude:** looking up announced referees, the Greek/Belgian/Portuguese referee
  history, logging bets and the claude.ai dashboard. Type `refresh` in Claude Code for those; the app
  picks up the saved referees at its next update.
- **Where things are:** the tables in `data/dashboard/`, the update log and last result in
  `.desktop/` (both git-ignored). The app never changes files the GitHub job commits.
- The charts use a saved copy of the d3 chart library (`src/referees/desktop/vendor/`, v7.9.0 from
  cdnjs, checked against its published SHA-512), so the app works offline.

## Testing
```bash
uv run pytest
```
The tests use small made-up files in `tests/fixtures/` and don't need the internet or a token.

Code style checks:
```bash
uv run ruff check .
```

## Project structure
See `CLAUDE.md` for the full layout, `DECISIONS.md` for design decisions and `docs/HOW-IT-WORKS.md` for known data quirks.
