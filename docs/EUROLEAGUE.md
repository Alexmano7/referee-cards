# EuroLeague

Referee figures, player picks and their data sources. Moved here from CLAUDE.md on 24 December 2026, word for word. How to talk about picks is in CLAUDE.md.

## EuroLeague referees (basketball, added 2026-11-08)
- Asked for in a side chat: referee stats for EuroLeague only (the bookmaker offers no EuroCup), seasons
  E2024-E2026, same recency weighting (0.6 per season) and shrinkage (8 average games) as football.
- Modules: `euroleague.py` (download + parse) and `euroleague_stats.py` (figures). Commands `el-fetch`,
  `el-build`, `el-crew "A" "B" "C"`, `el-upcoming`. Output `data/euroleague_referees.json` (committed);
  raw files in `data/raw/euroleague/<season>/` (git-ignored). Tests in `tests/test_euroleague.py`.
- Sources (free, no key): `api-live.euroleague.net/v1/schedules?seasonCode=E2026` (XML schedule with
  `played`), `live.euroleague.net/api/Boxscore?gamecode=N&seasoncode=E2026` (crew as surname/first-name
  pairs; per player Minutes, FreeThrowsMade/Attempted, `FoulsCommited` (sic), `FoulsReceived`; team totals
  in `totr`), `/v1/games?seasonCode=&gameCode=` (`<referees>` filled close to game day). One request per
  second; network errors retried; 403/429 = stop. **Never use euroleaguebasketball.net** (blocks bots).
  referee.observer has no basketball.
- Home/away comes from the schedule's team codes, matched to each box-score team's `Team` code.
  Playoffs, play-in and Final Four count (`round` != RS; Final Four "home" is nominal).
- Per referee: fouls (total/home/away), FTM and FTA (total/home/away), raw and adjusted, `factor` =
  adjusted / league average. Each game counts for all three referees (partners mix, evens out).
- Player foul effect: a player's expected fouls = their season fouls per minute without this game
  (+100 league-rate prior minutes) x minutes; referee effect = actual / expected (shrunk toward 1), for
  fouls committed and drawn.
- Crew figures = league average x mean of the three factors; unknown names count as average and are
  listed; the exact crew's record together is shown when it exists.
- **Dashboard (built 2026-11-08):** a Football | EuroLeague switch at the top of the rail (dash param
  `sport=el`; class `.rc.is-el` + CSS hide the other `.rc-pane`; football logic untouched). EuroLeague
  sections: Hot Prediction (`el_hot_picks`), Upcoming games (`el_games`, click -> game card via param
  `elg`: crew factors, both teams from `el_teams`, players from `el_game_players`), Players (`el_players`,
  "Last 10" or a season, search, sortable), Referee statistics (`el_referees`, click -> seasons via `elr`),
  Model check (`el_pick_record`, `el_calibration`). Header line from `el_league`.
- **Player model (`euroleague_model.py`):** minutes = last-10 average; per-minute rates (fouls committed,
  drawn, FT attempts) recency-weighted (half-life 365 d) and pulled toward the role (starter/bench) rate
  by 120 minutes; FT% pulled toward the league by 20 attempts; x venue x opponent factor x crew effect.
  Fouls Poisson; FT made = Binomial(2 x Poisson(trips), FT%). Picks: best bet per player (min 55%, 12+
  minutes, 5+ games this season), max 2 per game, crew-known games first, top 5 by model minus typical
  player (role rate, same minutes). Markets: fouls 1.5-3.5, fouls drawn 1.5-4.5, FT made 1.5-4.5.
- **Backtest (`el-backtest`, `docs/el_backtest.md`, ~30 s):** weekly walk-forward. Picks won 103/157
  (65.6%) in 2025/26 and 18/27 this season, but the raw model said ~71%, so shown pick chances use
  `PICK_SHRINK = 0.75` toward 50% (then 65.5% shown vs 65.6% won). All 115k over-line chances are well
  calibrated and beat the typical-player baseline (log loss 0.446 vs 0.488). Re-check PICK_SHRINK
  after re-running.
- **Safe treble (added 2026-11-08, user: "same logic as football"):** `euroleague_model.best_treble`
  runs football's `picks.best_treble` on player legs: per game the top 3 legs (>= 60% and above a typical
  player), 3 games, combined fair odds 1.85-2.15, highest model/typical ratio, crew-known games first.
  Legs use the corrected chance (`pick_chance`): with raw chances the rule won only 9/30 in 2025/26
  (model said 48%); with corrected ones 17/24 (70.8%, model said 47%) and 3/4 this season, so the shown
  chance is cautious (small sample). Some weeks have no trio in the band (the slip then says so).
  Dashboard: slip `#el-treble` (calc `el_treble_combined`, tables `el_hot_treble`, `el_treble_record`);
  football's treble toggles are scoped to `#safe-treble`.
- `el-export` writes the 11 `data/dashboard/el_*.json` tables (needs the network for crews).
- Daily GitHub job: `el-fetch` + `el-build` (raw games kept with `actions/cache`, `continue-on-error`).
