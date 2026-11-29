// Local stand-in for the claude.ai dashboard machinery, so dashboard/index.html runs
// unchanged in the desktop app. It provides the parts the page uses:
//   dash.data(name)          -> {status: 'loading' | 'ok' | 'error', data: rows}
//   dash.params() / dash.setParams({k: v | null})   (remembered between app starts)
//   dash.draw(name, fn)      registers a drawing for every [data-draw=name]; dash.draw(name) redraws it
//   dash.calc(name, {inputs, fn})   a table computed from other tables
//   dash.onData(fn)          runs after every redraw
//   dash.colors              chart series colours
// Tables come from the app's local server (/data/all.json), never from the internet.
(() => {
  const TOKEN = window.__RC_TOKEN;
  const KEY = 'rc-desktop-params';
  const tables = {};
  const draws = {};
  const calcs = {};
  const memo = {};
  const onData = [];
  let loaded = false;
  let params = {};
  try {
    params = JSON.parse(localStorage.getItem(KEY) || '{}') || {};
  } catch (e) {
    params = {};
  }

  const errors = (window.__rcErrors = []);
  const report = (msg) => {
    errors.push(msg);
    console.error(msg);
    window.dispatchEvent(new CustomEvent('rc-error', { detail: msg }));
  };
  window.addEventListener('error', (e) => report(String(e.message)));

  const drawOne = (name) => {
    const fn = draws[name];
    if (!fn) return;
    for (const el of document.querySelectorAll(`[data-draw="${name}"]`)) {
      try {
        fn(el);
      } catch (e) {
        report(`${name}: ${e.message}`);
      }
    }
  };

  const render = () => {
    for (const name of Object.keys(draws)) drawOne(name);
    for (const fn of onData) {
      try {
        fn();
      } catch (e) {
        report(`onData: ${e.message}`);
      }
    }
  };

  window.dash = {
    colors: ['#F2C230', '#8B96A5', '#E5484D', '#3FB950', '#58A6FF', '#D2A8FF'],
    data(name) {
      if (name in calcs) {
        if (!loaded) return { status: 'loading', data: [] };
        if (!(name in memo)) {
          const c = calcs[name];
          try {
            memo[name] = c.fn(...c.inputs.map((i) => window.dash.data(i).data));
          } catch (e) {
            report(`calc ${name}: ${e.message}`);
            memo[name] = [];
          }
        }
        return { status: 'ok', data: memo[name] };
      }
      if (name in tables) return { status: 'ok', data: tables[name] };
      return { status: loaded ? 'error' : 'loading', data: [] };
    },
    params() {
      return { ...params };
    },
    setParams(p) {
      for (const [k, v] of Object.entries(p)) {
        if (v == null) delete params[k];
        else params[k] = v;
      }
      try {
        localStorage.setItem(KEY, JSON.stringify(params));
      } catch (e) {
        /* the view is simply not remembered */
      }
      render(); // at once: the page scrolls to new details on the next frame
    },
    draw(name, fn) {
      if (fn) draws[name] = fn;
      drawOne(name);
    },
    calc(name, spec) {
      calcs[name] = spec;
    },
    onData(fn) {
      onData.push(fn);
    },
  };

  // Load (or reload, after an update) every table, then redraw everything.
  window.__rcLoad = async () => {
    const res = await fetch('/data/all.json', { headers: { 'X-RC-Token': TOKEN }, cache: 'no-store' });
    if (!res.ok) throw new Error(`tables: HTTP ${res.status}`);
    const all = await res.json();
    for (const k of Object.keys(tables)) delete tables[k];
    Object.assign(tables, all);
    for (const k of Object.keys(memo)) delete memo[k];
    loaded = true;
    render();
    return Object.keys(all).length;
  };
})();
