# How the card tracker works

Data sources, the join, the statistics, the probability model and the picks. Moved here from CLAUDE.md on 24 December 2026, word for word. How to talk about picks and bets is in CLAUDE.md.

> **Status (2026-11-06):** the full pipeline runs with the user's token. Results: 3,096 matches
> joined, 0 unmatched, 111 referees, `data/referees.json` built. The mapping file has 97 rows
> (reviewed by Claude, still `checked=no` until the user confirms). Phase 2 hand-checks by the
> user are pending. Since 2026-11-06 it is on GitHub and updates itself daily (see "GitHub and
> automation"). Keep this file up to date.

## Verified data facts (first real run, 2026-11-06)
- The free tier returns all three seasons (2024–2026) for all four leagues.
- Referee coverage of finished matches: PL 100%, BL1 100%, FL1 689/691, **PD 820/869**
  (La Liga gaps: 92% in 2025/26, 84% in 2026/27). Those matches count in league averages only.
- **No upcoming fixture had a referee** (0 of 1,019), even for the next weekend. Re-checked on
  2026-11-06: still none, with `lastUpdated` the day before. Upcoming referees therefore come from the
  web lookup (see Dashboard).
- The API uses status `AWARDED` for 3 decided-at-the-table matches. These are joined like `FINISHED`.
- PL cross-check: the CSV and API referee agree on 844/850 matches. The 6 disagreements are listed
  in `data_quality.referee_disagreements`; which source is right is unknown.

## CSV leagues (`csv_leagues.py`)
- GR/BEL/SCO aren't on football-data.org's free plan, so their matches are built from the card files and
  shaped like API rows (synthetic match ids; referee ids = `stable_referee_id(name)`, 2,000,000,000+).
  Their team names *are* the CSV names (`identity_mapping`, never written to the mapping file).
- Upcoming fixtures for them come from `football-data.co.uk/fixtures.csv` (the coming week; UK times).
- GR/BEL past referees: `referee_observer.py` reads public pages (robots.txt allows them; never `/api/`),
  1.5 s apart. A 404 past the last page means "no more"; a 403/429 means stop and report it.
- **Liga Portugal gap fill (2026-11-07):** football-data.org names a referee for only 260 of 703 finished
  PPL matches. `fill_api_referees` (csv_leagues.py) fills gaps from the referee.observer history
  (competition "Primeira Liga", id 2045), keyed by CSV team names via the team mapping. A filled name is
  linked to the same referee's API id via `match_referee`, so no referee is split in two (all 147 fills
  linked; 0 new ids). The API's own referee is never overwritten. Coverage now 407/703
  (2024/25: 15/306, because referee.observer starts mid-2025; 2025/26: 301/306; 2026/27: 91/91).
  `uv run referees fetch-ro [--full]` writes `data/referee_observer_history.csv` (committed, so the daily
  GitHub job doesn't contact the site) and `config/ro_team_mapping.csv` (same-day vote suggestions).
- Scottish card files abbreviate referee names ("N Walsh"), and `match_referee` accepts "Nicholas Walsh".

## Data sources
1. **football-data.org API v4** (free tier): gives referee names for finished matches, plus upcoming fixtures.
   - `GET https://api.football-data.org/v4/competitions/{code}/matches?season=<start year>`,
     header `X-Auth-Token`. We use the `referees[]` entry with `type == "REFEREE"` (others are
     assistants and VAR).
   - Free tier: **10 requests/minute**. A run makes up to 12 calls (4 leagues × 3 seasons), spaced
     6.5 s apart. Finished seasons are cached in `data/raw/api/<season>/<code>.json` and only
     re-fetched for the current season. A 429 response waits for `X-RequestCounter-Reset`.
   - **Unverified:** whether the free tier returns referees for all four leagues and for past
     seasons. `uv run referees check` prints referee coverage per league.
2. **football-data.co.uk CSVs**: give the cards for each match.
   - `https://football-data.co.uk/mmz4281/<2627>/<E0>.csv`. Use the host without `www`, because `www`
     answers with a 302 redirect. Files start with a UTF-8 BOM.
   - Columns used: `Date` (dd/mm/yyyy), `HomeTeam`, `AwayTeam`, `HY`, `AY`, `HR`, `AR`. Only `E0`
     has `Referee` (used as a cross-check: `csv_referee_agrees` in `data/matches.csv`).
   - **Second yellows (from notes.txt):** in English files a second-yellow dismissal is counted
     as a red only. In Spanish, German and French files it is a yellow plus a red. So PL yellow counts
     run slightly low. This can't be corrected from these files, and it's noted in `referees.json`.
   - Known gap: Union Berlin v Bochum, 14/12/2024 (abandoned, awarded) has blank card columns.
     Card columns are `Int64` (they allow blanks). Such matches are left out of the stats and listed in
     `data_quality.matches_without_card_data`.

## How the join works (`join.py`)
- `config/team_name_mapping.csv` (`league, api_name, csv_name, checked`) is committed and
  hand-reviewed. `uv run referees suggest-mapping` *adds* suggestions (checked=no) for unknown
  teams by voting on which CSV match was played the same day. It never changes existing rows.
- Primary key: **league + season + local date + mapped home + mapped away**. The API's UTC time
  is converted to the league's timezone first.
- Fallback: same league, season and teams with the date off by ±1 day (`date_diff_days`). This is safe
  because each home/away pairing happens once per league season.
- Nothing is dropped silently. Rows that fail go to `data/unmatched.csv` with a reason.

## Stats engine (`stats.py`)
- Per match: cards = yellows + reds. Booking points = 10 × yellow + 25 × red.
- Per referee, per season and league, plus overall: matches, yellows, reds, cards, booking points,
  per-match rates, and % of matches over 3.5 / 4.5 / 5.5 cards.
- Adjusted rates: recency weight `0.6^(seasons ago)`. Then shrinkage toward the referee's league
  average, as if they had `PRIOR_MATCHES = 8` extra average matches.
- Projection for upcoming fixtures: referee's adjusted rate × the average of the two teams'
  card factors (a team's adjusted cards per match ÷ league average). If no referee is appointed, the
  league average is used instead. The panel covers the next 14 days. `next_fixture` is the referee's
  next appointed match on any date.

## Team stats (`team_stats.py`, added 2026-11-06)
- `team_long`: two rows per match (one per side) with the team's own yellows/reds/cards/booking
  points, the opponent's cards and the match total. All teams' cards add up to all match cards
  (checked: 12,952).
- Per team, league and season: cards received, yellows, reds, booking points, opponents' cards and
  match total per match, home/away cards per match, % of matches where the team got over 1.5 / 2.5,
  and % of its matches over 4.5 in total. Adjusted rates use the same recency + shrinkage as referees,
  toward the league's average cards per team (overall, at home, away).
- Fixture split: the match projection is shared in proportion to the home team's adjusted home rate
  and the away team's adjusted away rate, so `projected_home_cards + projected_away_cards =
  projected_cards`. Fixtures also carry `referee_home/away_matches` and `..._cards_per_match`
  (the referee's history with each team, which is often a small sample).
- `referees.json` has a `teams` section, and the dashboard has a `team_stats` table (key
  `league|team|season`).

## Fouls, home/away bias, settlement (added 2026-11-07)
- Fouls (`HF`/`AF`) are read from football-data.co.uk. Referees and leagues get `fouls_per_match`,
  `cards_per_10_fouls` (strictness per foul), `home/away_cards_per_match` and `away_share_pct`.
  Teams get fouls committed and suffered, and cards per 10 fouls.

## Probability model (`model.py`, added 2026-11-07)
- Per side of each match: `base[league, venue] x referee x receives[team] x draws[opponent]`, fitted
  together by weighted Poisson with Gamma(mean 1) priors (`k_referee`, `k_team` = strength in expected
  cards). Recency weight is `0.5^(age_days / half_life_days)`. Negative binomial with per-league `phi`
  (method of moments) gives the probabilities.
- `stats.apply_model` replaces fixture projections: `projected_cards`, `prob_over_3_5/4_5/5_5` (as %),
  fair odds (1/p, no margin), side means and `home/away_prob_over_1_5/2_5`, `distribution` (0..10, 11+),
  and factors (`referee_factor`, `home/away_receives_factor`, `home/away_draws_factor`). `referees.json`
  referee/team blocks get `model_factor` / `model_receives_factor` / `model_draws_factor`.
- Settings live in `config/model_params.json`, tuned by **`uv run referees backtest`**
  (`backtest.py`, about 1 minute). That run is a weekly walk-forward: tuned on 2025/26 by log score,
  then scored on 2026/27 so far against the old method and the league average. It writes
  `docs/backtest.md` and `docs/backtest.json`. The first grid picked its edge, so the grid was widened;
  the chosen settings are interior (half-life 180 d, k_ref 80, k_team 40).
- Result with 9 leagues (2026-11-07, 763 holdout matches): the model is best (log score -2.148 vs -2.153
  for the old method and -2.163 for the league average; Brier for over 4.5 is 0.229 for both the model and
  the old method, vs 0.233). It is well calibrated (41.3% predicted → 41.7%, 56.9% → 55.6%). Tuned settings:
  half-life 365 d, k_ref 80, k_team 80. The grid was widened to 730 d to confirm 365 is interior.
  Re-run 2026-11-08 after the Portugal gap fill: half-life 540 d (k 80/80); holdout log score -2.146 vs
  -2.152 (old method) and -2.164 (league average).

## Hot Prediction (`picks.py`, added 2026-11-07)
- Each refresh picks up to 5 card bets (`N_PICKS`, raised from 3 on 2026-11-08 at the user's request) in the next 7 days where the model differs most from a
  **typical match** (the same model with referee/team effects switched off, `k = 1e9`). The
  candidates are match total over/under 3.5/4.5/5.5 and each side over/under 1.5/2.5. Only bets with
  a model chance of at least 55% count. The score is model chance minus typical chance; the best
  candidate per fixture is taken, then the top 5 fixtures, with a known referee first.
- `report["hot_picks"]`; dashboard datasets `hot_picks` and `hot_picks_record`.
- Backtest of the exact rule (`backtest.hot_pick_record`, in `docs/backtest.md`), 9 leagues, 5 picks a week
  (re-run 2026-11-08): 2026/27 so far 48/65 won (73.8%) against 64.9% predicted and 49.0% for a typical match;
  2025/26, 142/201 (70.6%) against 65.1% and 48.0%.

- **Safe treble** (user request, 2026-11-07: "safest, combined odds around 2.00"): `best_treble` picks
  3 legs from 3 different matches. Each leg is at least 60% likely and above a typical match (top 3 legs
  per match by shift); combined fair odds must be 1.85-2.15; the choice maximises (combined model
  chance) / (combined typical chance); known referees first. The dashboard calc `treble_combined`
  gives the combined chance, fair odds and minimum odds (ceil(105/p)/100).
- Treble backtest (one per week, 9 leagues, re-run 2026-11-08): 2025/26 20/40 won (50.0%, model said 47.9%,
  break-even 2.00); 2026/27 so far 7/12. Single legs won 74-80%.

## Referee sources tested (2026-11-07, user's list)
- **referee.observer/fixtures**: the best. It listed 25 of the weekend's PL/BL1/FL1 referees and agreed with
  all 24 official pairings we had, and it gave Man United v Aston Villa = Chris Kavanagh. No La Liga.
- **RFEF**: per-day articles on `/es/federacion/arbitros/designaciones`; the referees are only in a linked PDF,
  which `referees rfef-pdf` reads (`<date> <home> <away> <time>` then `Árbitro:<name>`).
- StatsBet (free view: top 5 only) is a usable second check. WorldReferee and OddAlerts return 403 (blocked:
  don't work around it). premierleague.com/en/referees, NinetyMinutesPlus and the DFB season page have no pairings.
- The order is in the refresh skill. A preview article once named Brooks for Man United v Villa; two
  aggregators said Kavanagh. Lesson: conflicts are resolved by official sources or aggregators, never by guessing.
- Name matching: RFEF writes full middle names ("Francisco José Hernández" = "Francisco Hernández Maeso"),
  so `match_referee` has a fallback: first name and last announced word, only if exactly one referee fits.
- **Upcoming means the kick-off is still ahead** (fixed 2026-11-07). A run for today drops matches that
  already kicked off, so picks and trebles never include a started game. Appointments for today's started
  matches are skipped silently.
