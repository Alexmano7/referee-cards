"""Desktop app: the update job and the local server (offline: fake steps, no network)."""

import json
import os
import sys
import time
import urllib.error
import urllib.request

import pytest

from referees.desktop import update as up
from referees.desktop.server import AppServer, compose_page, load_tables


def py(code: str) -> list[str]:
    return [sys.executable, "-c", code]


def write_tables(folder, names=up.REQUIRED_TABLES, rows=None):
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        (folder / f"{n}.json").write_text(
            json.dumps(rows or [{"key": "1"}]), encoding="utf-8"
        )


def make_updater(tmp_path, steps):
    tables = tmp_path / "dashboard"
    write_tables(tables, rows=[{"key": "old"}])
    return up.Updater(
        tables_dir=tables, state_dir=tmp_path / "state", steps=steps, cwd=tmp_path
    ), tables


def builder(names=up.REQUIRED_TABLES):
    """A fake 'export' step that writes new tables into the temporary folder."""

    def steps(tmp):
        code = (
            "import json, pathlib, sys; d = pathlib.Path(sys.argv[1]); "
            f"[(d / (n + '.json')).write_text(json.dumps([{{'key': 'new'}}])) for n in {list(names)!r}]"
        )
        return [up.Step("Build football tables", [*py(code), str(tmp)])]

    return steps


def rows(tables, name):
    return json.loads((tables / f"{name}.json").read_text(encoding="utf-8"))


def test_successful_update_swaps_in_new_tables(tmp_path):
    u, tables = make_updater(tmp_path, builder())
    assert u.run_now()
    assert rows(tables, "hot_picks") == [{"key": "new"}]
    assert u.status.ok and not u.status.running
    assert not (tmp_path / "state" / "new_tables").exists()
    assert not (tmp_path / "state" / "update.lock").exists()


def test_failed_required_step_keeps_old_tables(tmp_path):
    def steps(tmp):
        return [
            *builder()(tmp),
            up.Step(
                "Download football matches",
                py("import sys; print('HTTP 500'); sys.exit(1)"),
            ),
        ]

    u, tables = make_updater(tmp_path, steps)
    assert not u.run_now()
    assert rows(tables, "hot_picks") == [{"key": "old"}]
    assert "Download football matches failed: HTTP 500" in u.status.message
    assert "previous data is still shown" in u.status.message


def test_failed_optional_step_is_a_warning(tmp_path):
    def steps(tmp):
        return [
            up.Step(
                "Download EuroLeague games",
                py("raise SystemExit('PROBLEM: blocked')"),
                False,
            ),
            *builder()(tmp),
        ]

    u, tables = make_updater(tmp_path, steps)
    assert u.run_now()
    assert rows(tables, "fixtures") == [{"key": "new"}]
    assert u.status.warnings == ["Download EuroLeague games failed: PROBLEM: blocked"]


def test_incomplete_tables_are_not_swapped_in(tmp_path):
    u, tables = make_updater(tmp_path, builder(names=["hot_picks"]))
    assert not u.run_now()
    assert rows(tables, "hot_picks") == [{"key": "old"}]
    assert "fixtures.json missing" in u.status.message


def test_tables_not_rebuilt_keep_their_version(tmp_path):
    u, tables = make_updater(tmp_path, builder())
    (tables / "el_games.json").write_text('[{"key": "el-old"}]', encoding="utf-8")
    assert u.run_now()
    assert rows(tables, "el_games") == [{"key": "el-old"}]


def test_check_tables_finds_broken_json(tmp_path):
    write_tables(tmp_path)
    (tmp_path / "bets.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "league_bars.json").write_text('{"a": 1}', encoding="utf-8")
    problems = up.check_tables(tmp_path)
    assert any("bets.json unreadable" in p for p in problems)
    assert "league_bars.json is not a list of rows" in problems


def test_lock_blocks_a_second_update(tmp_path):
    lock = up.Lock(tmp_path / "update.lock")
    assert lock.acquire()
    assert not up.Lock(tmp_path / "update.lock").acquire()
    lock.release()
    assert lock.acquire()


def test_stale_lock_from_a_crash_is_removed(tmp_path):
    path = tmp_path / "update.lock"
    path.write_text("123")
    old = time.time() - up.LOCK_STALE_S - 10
    os.utime(path, (old, old))
    assert up.Lock(path).acquire()


def test_secrets_are_blanked_in_the_log(tmp_path):
    (tmp_path / ".env").write_text(
        "FOOTBALL_DATA_API_TOKEN=abc123secret\nOTHER=visible\n", encoding="utf-8"
    )
    secrets = up.secrets_from_env(tmp_path / ".env")
    assert secrets == ["abc123secret"]
    assert up.redact("token abc123secret used", secrets) == "token *** used"

    def steps(tmp):
        return [
            up.Step("Download football matches", py("print('using abc123secret')")),
            *builder()(tmp),
        ]

    u, _ = make_updater(tmp_path, steps)
    assert u.run_now()
    log = (tmp_path / "state" / "update.log").read_text(encoding="utf-8")
    assert "abc123secret" not in log and "using ***" in log


def test_needs_update_and_staleness(tmp_path):
    assert up.needs_update(tmp_path)  # no tables yet
    write_tables(tmp_path)
    now = time.time()
    assert not up.needs_update(tmp_path, now)
    assert up.needs_update(tmp_path, now + up.AUTO_UPDATE_HOURS * 3600 + 60)


def test_last_result_survives_a_restart(tmp_path):
    u, tables = make_updater(tmp_path, builder())
    u.run_now()
    again = up.Updater(
        tables_dir=tables, state_dir=tmp_path / "state", steps=builder(), cwd=tmp_path
    )
    assert again.status.ok is True and again.status.finished_at


def test_default_steps_never_touch_committed_files(tmp_path):
    args = [" ".join(s.args) for s in up.default_steps(tmp_path)]
    assert any("export-dashboard --out" in a for a in args)
    assert any("el-export --out" in a for a in args)
    assert not any(
        "el-build" in a or "fetch-ro" in a or a.endswith(" build") for a in args
    )


# -- the local server --


def test_compose_page_wraps_the_dashboard(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        '<meta name="dash-one-writer">\n<div class="rc">hello</div>', encoding="utf-8"
    )
    html = compose_page("tok", page)
    assert '<div class="rc">hello</div>' in html
    assert "dash-one-writer" not in html
    assert '"tok"' in html and "/runtime.js" in html and 'id="rcapp-update"' in html


def test_load_tables_skips_broken_files(tmp_path):
    write_tables(tmp_path, names=["fixtures"])
    (tmp_path / "bets.json").write_text("{half", encoding="utf-8")
    assert list(load_tables(tmp_path)) == ["fixtures"]


@pytest.fixture
def server(tmp_path):
    u, tables = make_updater(tmp_path, builder())
    page = tmp_path / "index.html"
    page.write_text('<div class="rc"></div>', encoding="utf-8")
    s = AppServer(updater=u, tables_dir=tables, page_file=page)
    s.start()
    yield s
    s.stop()


def get(url, token=None, method="GET"):
    req = urllib.request.Request(
        url, method=method, headers={"X-RC-Token": token} if token else {}
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.read()


def test_server_listens_on_this_pc_only(server):
    assert server.url.startswith("http://127.0.0.1:")


def test_server_needs_the_token_for_data_and_updates(server):
    assert get(server.url)[0] == 200
    for path, method in (
        ("data/all.json", "GET"),
        ("api/status", "GET"),
        ("api/update", "POST"),
    ):
        with pytest.raises(urllib.error.HTTPError) as e:
            get(server.url + path, method=method)
        assert e.value.code == 403
        with pytest.raises(urllib.error.HTTPError):
            get(server.url + path, token="wrong", method=method)


def test_server_serves_tables_and_status(server):
    code, body = get(server.url + "data/all.json", server.token)
    data = json.loads(body)
    assert code == 200 and data["hot_picks"] == [{"key": "old"}]
    status = json.loads(get(server.url + "api/status", server.token)[1])
    assert status["running"] is False and status["stale"] is False
    for path in ("runtime.js", "shell.js", "shell.css"):
        assert get(server.url + path)[0] == 200


def test_page_notes_go_to_the_log(server, tmp_path):
    req = urllib.request.Request(
        server.url + "api/note",
        data=b"page loaded: 25 tables, errors: []",
        method="POST",
        headers={"X-RC-Token": server.token},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.status == 200
    log = (tmp_path / "state" / "update.log").read_text(encoding="utf-8")
    assert "PAGE: page loaded: 25 tables, errors: []" in log
