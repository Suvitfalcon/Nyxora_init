'use strict';
const $ = id => document.getElementById(id);
const h = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let token = '';
try { token = sessionStorage.getItem('nyx-cloud-session') || ''; } catch (e) {}
let view = 'overview', timer = null;

function ago(t) {
  if (!t) return '—';
  const s = Math.max(0, Math.floor(Date.now() / 1000 - t));
  return s < 5 ? 'just now' : s < 60 ? s + 's ago' : s < 3600 ? Math.floor(s/60) + 'm ago'
    : s < 86400 ? Math.floor(s/3600) + 'h ago' : new Date(t * 1000).toLocaleDateString();
}
async function api(path) {
  const r = await fetch('/api/admin/' + path, { headers: { Authorization: 'Bearer ' + token } });
  if (r.status === 401) { signOut(); throw new Error('Session expired.'); }
  return r.json();
}

/* ---- login ---- */
$('login-form').addEventListener('submit', async e => {
  e.preventDefault();
  $('login-btn').disabled = true; $('login-error').textContent = '';
  try {
    const r = await fetch('/api/admin/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: $('u').value, password: $('p').value })
    });
    const d = await r.json();
    if (!r.ok) { $('login-error').textContent = d.error || 'Sign-in failed.'; return; }
    token = d.token;
    try { sessionStorage.setItem('nyx-cloud-session', token); } catch (e) {}
    enterConsole();
  } catch (err) {
    $('login-error').textContent = 'Could not reach the server.';
  } finally { $('login-btn').disabled = false; }
});
function signOut() {
  token = '';
  try { sessionStorage.removeItem('nyx-cloud-session'); } catch (e) {}
  if (timer) clearInterval(timer);
  $('console').classList.add('hidden'); $('login').classList.remove('hidden');
}
$('logout').addEventListener('click', signOut);

/* ---- views ---- */
document.querySelectorAll('.nav').forEach(b => b.addEventListener('click', () => {
  view = b.dataset.view;
  document.querySelectorAll('.nav').forEach(n => n.classList.toggle('active', n === b));
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('hidden', v.id !== view + '-view'));
  $('view-title').innerHTML = (view[0].toUpperCase() + view.slice(1)) + '<span class="dot">.</span>';
  refresh();
}));

function logRows(logs) {
  if (!logs.length) return '<div class="empty">No log events yet. Connected devices will appear here as they report.</div>';
  return `<div class="table-scroll"><table><thead><tr><th>DEVICE</th><th>TYPE</th><th>SOURCE</th><th>LOCATION</th><th>SEVERITY</th><th>FINGERPRINT</th><th>WHEN</th></tr></thead><tbody>${
    logs.map(l => `<tr><td>${h(l.device_id)}</td><td>${h(l.name || l.action || l.kind)}</td><td class="src">${h(l.source)}</td><td class="src">${h(l.resource || '—')}${l.line ? ' · L' + l.line : ''}</td><td>${l.severity ? `<span class="sev ${h(l.severity)}">${h(l.severity)}</span>` : '—'}</td><td class="fp">${h((l.fingerprint || '').slice(0, 16))}${l.fingerprint ? '…' : ''}</td><td class="src">${ago(l.ts)}</td></tr>`).join('')
  }</tbody></table></div>`;
}

async function refresh() {
  if (!token) return;
  try {
    if (view === 'overview') {
      const [s, logs] = await Promise.all([api('stats'), api('logs?limit=12')]);
      $('s-devices').textContent = s.devices; $('s-online').textContent = s.online;
      $('s-logs').textContent = Number(s.logs).toLocaleString(); $('s-crit').textContent = s.critical;
      $('s-rate').textContent = logs.logs.length ? ago(logs.logs[0].ts) : '—';
      $('recent-logs').innerHTML = logRows(logs.logs);
    } else if (view === 'devices') {
      const d = await api('devices');
      $('dev-count').textContent = d.devices.length + ' connected';
      $('device-list').innerHTML = d.devices.length ? d.devices.map(dev => {
        const online = (Date.now() / 1000 - dev.last_seen) < 120;
        return `<div class="dev-row"><span class="dev-badge">${h((dev.name || dev.device_id)[0] || 'N').toUpperCase()}</span>
          <div><div class="dev-name">${h(dev.name || dev.device_id)}</div><div class="dev-meta">${h(dev.device_id)} · first seen ${ago(dev.first_seen)}</div></div>
          <div class="dev-stat"><b>${Number(dev.logs_count || 0).toLocaleString()}</b><span>log events</span></div>
          <div class="dev-stat"><span class="dot-ind ${online ? 'online-dot' : 'offline-dot'}"></span><span>${online ? 'online' : ago(dev.last_seen)}</span></div></div>`;
      }).join('') : '<div class="empty">No devices have connected yet. Point a Nyxora agent at this server (cloud.json) to enroll.</div>';
    } else if (view === 'logs') {
      const [devs, logs] = await Promise.all([api('devices'), api('logs?limit=300&device=' + encodeURIComponent($('log-device').value || ''))]);
      const sel = $('log-device'), cur = sel.value;
      sel.innerHTML = '<option value="">All devices</option>' + devs.devices.map(d => `<option value="${h(d.device_id)}">${h(d.name || d.device_id)}</option>`).join('');
      sel.value = cur;
      $('log-table').innerHTML = logRows(logs.logs);
    }
    $('conn').textContent = 'live';
  } catch (e) { $('conn').textContent = 'reconnecting'; }
}
$('log-device').addEventListener('change', refresh);

function clock() { $('clock').textContent = new Date().toLocaleTimeString(); }
function enterConsole() {
  $('login').classList.add('hidden'); $('console').classList.remove('hidden');
  clock(); refresh();
  if (timer) clearInterval(timer);
  timer = setInterval(() => { clock(); refresh(); }, 4000);
}

if (token) enterConsole();
