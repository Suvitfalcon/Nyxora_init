'use strict';
(function () {
  var f = document.getElementById('f'), err = document.getElementById('err'), go = document.getElementById('go');
  f.addEventListener('submit', async function (e) {
    e.preventDefault();
    go.disabled = true; err.textContent = '';
    try {
      var r = await fetch('/api/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: document.getElementById('u').value, password: document.getElementById('p').value })
      });
      var d = await r.json();
      if (!r.ok) { err.textContent = d.error || 'Sign-in failed.'; go.disabled = false; return; }
      try { sessionStorage.setItem('nyxora-session', d.token); } catch (e) {}
      location.replace('/');
    } catch (e2) {
      err.textContent = 'Could not reach the local agent. Make sure Nyxora is running.';
      go.disabled = false;
    }
  });
})();
