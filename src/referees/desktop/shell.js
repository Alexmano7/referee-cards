// The app's status panel (bottom right): when the data was built, update progress,
// warnings and the "Update now" button. Talks only to the app's own local server.
(() => {
  const TOKEN = window.__RC_TOKEN;
  const $ = (id) => document.getElementById(id);
  const api = (path, opts = {}) =>
    fetch(path, { ...opts, cache: 'no-store', headers: { 'X-RC-Token': TOKEN } }).then((r) => r.json());
  const when = (secs) =>
    new Date(secs * 1000).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

  let lastTime = null;
  let wasRunning = false;

  const show = (s) => {
    const box = $('rcapp-status');
    const state = s.running ? 'busy' : s.ok === false ? 'bad' : s.stale ? 'warn' : 'ok';
    box.dataset.state = state;
    $('rcapp-when').textContent = s.tables_time ? `Data from ${when(s.tables_time)}` : 'No data yet';
    let line = '';
    if (s.running) line = `Updating: ${s.step || 'starting'} (${s.step_no} of ${s.steps || 5})`;
    else if (s.ok === false) line = `Last update failed: ${s.message}`;
    else if (s.warnings && s.warnings.length) line = `Updated with warnings: ${s.warnings.join(' | ')}`;
    else if (s.stale) line = 'The data is more than a day old.';
    $('rcapp-line').textContent = line;
    $('rcapp-line').hidden = !line;
    const btn = $('rcapp-update');
    btn.disabled = s.running;
    btn.textContent = s.running ? 'Updating…' : 'Update now';
    return s;
  };

  const poll = async () => {
    try {
      const s = show(await api('/api/status'));
      // New tables arrived (or a run just ended): reload them without reloading the page.
      if ((wasRunning && !s.running) || (lastTime !== null && s.tables_time !== lastTime)) {
        await window.__rcLoad();
      }
      lastTime = s.tables_time;
      wasRunning = s.running;
      setTimeout(poll, s.running ? 1500 : 15000);
    } catch (e) {
      $('rcapp-line').textContent = `The app's local server stopped answering (${e.message}).`;
      $('rcapp-line').hidden = false;
      setTimeout(poll, 5000);
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    $('rcapp-update').addEventListener('click', async () => {
      show(await api('/api/update', { method: 'POST' }));
      wasRunning = true;
      setTimeout(poll, 500);
    });
    $('rcapp-hide').addEventListener('click', () => $('rcapp-status').classList.toggle('is-small'));
    window.addEventListener('rc-error', () => {
      $('rcapp-errors').hidden = false;
      $('rcapp-errors').textContent = `Page problem: ${window.__rcErrors.slice(-1)[0]}`;
    });
    // Note in the app's log that the page loaded, how many tables it got and any page errors.
    const note = (text) =>
      fetch('/api/note', { method: 'POST', headers: { 'X-RC-Token': TOKEN }, body: text }).catch(() => {});
    window
      .__rcLoad()
      .then((n) => setTimeout(() => note(`page loaded: ${n} tables, errors: ${JSON.stringify(window.__rcErrors)}`), 1000))
      .catch((e) => {
        note(`page could not load the tables: ${e.message}`);
        $('rcapp-line').textContent = `Could not load the tables: ${e.message}`;
        $('rcapp-line').hidden = false;
      })
      .finally(poll);
  });
})();
