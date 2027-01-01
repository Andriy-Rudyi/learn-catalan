/* The talk under a chapter of those who read it together
 * (flaskblog/reader/messages.py). It is asked for when it comes near the
 * screen, because what has been asked for counts as seen, and again when the
 * chapter is finished (reading-progress.js): the messages then open. */
(function () {
  'use strict';
  var box = document.getElementById('messages');
  if (!box || !window.fetch) { return; }
  var FAILED = box.getAttribute('data-failed');
  var SURE = box.getAttribute('data-sure');
  var loaded = false;

  function fail(text) {
    var line = box.querySelector('[role="alert"]');
    if (!line) { return; }
    line.textContent = text || FAILED;
    line.hidden = false;
  }

  // What is being written stays when the talk is shown anew.
  function put(html, sent) {
    var kept = {};
    Array.prototype.forEach.call(box.querySelectorAll('.talk-form'), function (form) {
      if (form.elements.pair.value !== sent) { kept[form.elements.pair.value] = form.elements.text.value; }
    });
    box.innerHTML = html;  // our own template
    loaded = true;
    Array.prototype.forEach.call(box.querySelectorAll('.talk-form'), function (form) {
      form.elements.text.value = kept[form.elements.pair.value] || '';
    });
  }

  function load() {
    window.fetch(box.getAttribute('data-url'), { credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (answer) { if (answer.ok) { put(answer.html); } })
      .catch(function () { /* the chapter can be read without it */ });
  }

  function send(url, body, button, sent, retried) {
    button.disabled = true;
    window.fetch(url, {
      method: 'POST', body: body, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' }
    }).then(function (response) { return response.json(); }).then(function (answer) {
      button.disabled = false;
      if (!answer.ok && answer.token && !retried) {   // the page was open for too long
        body.set('csrf_token', answer.token);
        send(url, body, button, sent, true);
      } else if (answer.ok) {
        put(answer.html, sent);
      } else {
        fail(answer.error);
      }
    }).catch(function () {
      button.disabled = false;
      fail();
    });
  }

  box.addEventListener('submit', function (event) {
    event.preventDefault();
    var form = event.target;
    if (form.elements.text.value.trim()) {
      send(form.getAttribute('action'), new FormData(form), form.querySelector('button'), form.elements.pair.value);
    }
  });
  box.addEventListener('click', function (event) {
    var button = event.target.closest('[data-delete]');
    if (!button || !window.confirm(SURE)) { return; }
    var body = new FormData();
    body.append('csrf_token', box.querySelector('[name="csrf_token"]').value);
    send(button.getAttribute('data-delete'), body, button);
  });
  document.addEventListener('reading-finished', function () {
    if (loaded && box.querySelector('.talk-closed')) { load(); }
  });

  if (window.IntersectionObserver) {
    var observer = new IntersectionObserver(function (entries) {
      if (entries.some(function (entry) { return entry.isIntersecting; })) {
        observer.disconnect();
        load();
      }
    });
    observer.observe(box);
  } else {
    load();
  }
})();
