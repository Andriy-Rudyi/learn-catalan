/* /reading-reminder: the days shown for the chosen frequency, the time zone of
 * this device, and the switch of its notifications (flaskblog/reminders/). */
(function () {
  'use strict';

  var form = document.getElementById('reminder-form');
  var often = form.elements.frequency;
  function show() {
    document.getElementById('reminder-days').hidden = often.value !== 'weekly' && often.value !== 'biweekly';
    document.getElementById('reminder-month').hidden = often.value !== 'monthly';
  }
  often.addEventListener('change', show);
  show();
  try {
    form.elements.timezone.value = Intl.DateTimeFormat().resolvedOptions().timeZone || form.elements.timezone.value;
  } catch (e) { /* an old browser: the zone the site knows */ }

  var setup = JSON.parse(document.getElementById('push-setup').textContent);
  var S = setup.strings;
  var state = document.getElementById('push-state');
  var button = document.getElementById('push-switch');
  var current = null;   // this browser's subscription

  function say(text, pressed) {
    state.textContent = text;
    button.hidden = !pressed;
    if (pressed) { button.textContent = pressed; }
  }

  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
    var apple = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
      (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    say(apple ? S.iphone : S.unsupported);
    return;
  }

  function bytes(text) {
    var raw = window.atob(text.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((text.length + 3) % 4));
    var found = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i += 1) { found[i] = raw.charCodeAt(i); }
    return found;
  }

  function tell(endpoint, off, again) {
    var body = new FormData();
    body.append('csrf_token', setup.token);
    body.append('endpoint', endpoint);
    if (off) { body.append('off', '1'); }
    return window.fetch(setup.url, {
      method: 'POST', body: body, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' }
    }).then(function (response) { return response.json(); }).then(function (answer) {
      if (!answer.ok && answer.token && !again) {
        setup.token = answer.token;
        return tell(endpoint, off, true);
      }
      if (!answer.ok) { throw new Error('refused'); }
    });
  }

  function render() {
    if (current) { say(S.isOn, S.off); }
    else if (Notification.permission === 'denied') { say(S.denied); }
    else { say(S.isOff, S.on); }
    button.disabled = false;
    var test = document.getElementById('reminder-test');
    var nowhere = document.getElementById('reminder-nowhere');
    if (test && current) { test.hidden = false; }
    if (nowhere && current) { nowhere.hidden = true; }
  }

  function sameKey(subscription) {
    var key = subscription.options && subscription.options.applicationServerKey;
    if (!key) { return true; }
    var ours = bytes(setup.key), theirs = new Uint8Array(key);
    return ours.length === theirs.length && ours.every(function (value, i) { return value === theirs[i]; });
  }

  function subscribe() {
    return navigator.serviceWorker.register(setup.worker, { scope: '/' })
      .then(function () { return navigator.serviceWorker.ready; })
      .then(function (registration) {
        return registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes(setup.key) });
      })
      .then(function (subscription) {
        return tell(subscription.endpoint).then(function () { current = subscription; });
      });
  }

  button.addEventListener('click', function () {
    button.disabled = true;
    var change = current
      ? tell(current.endpoint, true).then(function () { return current.unsubscribe(); })
        .then(function () { current = null; })
      // The question of the browser comes only from a click.
      : Promise.resolve(Notification.requestPermission()).then(function (answer) {
        return answer === 'granted' ? subscribe() : null;
      });
    change.then(render, function () {
      render();
      state.textContent = S.failed;
    });
  });

  navigator.serviceWorker.getRegistration('/').then(function (registration) {
    return registration ? registration.pushManager.getSubscription() : null;
  }).then(function (subscription) {
    if (!subscription) { return null; }
    // Told again: the account may be another one, the site's key may have changed.
    if (sameKey(subscription)) {
      return tell(subscription.endpoint).then(function () { current = subscription; });
    }
    return subscription.unsubscribe().then(subscribe);
  }).then(render, render);
})();
