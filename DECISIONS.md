# Decisions

Each decision with its date. Moved here from CLAUDE.md on 24 December 2026, word for word. The decisions about the desktop app are in KICKOFF.md.

## Decisions log
- 2026-11-05: Python + uv (user request). Join on league, date and teams via a mapping file.
- 2026-11-06: Following the user's Word plan: three seasons, outputs in `data/referees.json`
  (+ matches.csv / unmatched.csv), booking points 10/25, recency weighting and shrinkage,
  over-line percentages, projections.
- 2026-11-06: Matches with blank card data are excluded from stats but listed. They're never counted as 0.

## API-Football: free key added, staying on the free plan (decided 2026-11-07)
- `api_football.py` and **`uv run referees api-football-probe`** (a few of the 100 daily requests)
  report the plan, seasons and coverage per league, the referee field on upcoming fixtures, and card
  bet types. The key is in `.env` as `API_FOOTBALL_KEY` (never print it).
- Probe result: **the free plan has no access to the current season** ("try from 2022 to 2024"), so it
  gives no upcoming fixtures, referees, card events or odds for now. Paid plans offer 21 card markets
  (e.g. 80 Cards Over/Under, 82/83 Home/Away Team Total Cards, 252 Both Teams to Receive a Card).
- **Decision:** stay free. Odds are entered by hand in the dashboard's odds check, and bets go in the
  bet log. Revisit a one-month paid test only if the logged bets suggest the model finds value. Don't
  integrate API-Football data unless the user asks again.

## Sofascore / datafc: tried and rejected (2026-11-06)
- The user asked for Sofascore via the `datafc` package as a referee source. A throwaway trial
  (`uv run --no-project --with datafc`, not added to the project) got **HTTP 403 for every
  Sofascore URL, including the home page**. Sofascore blocks automated access, and opening it in the
  browser was refused as bot-check circumvention. **Do not retry or work around it.** Official
  appointment pages (see the refresh procedure) remain the referee source.
