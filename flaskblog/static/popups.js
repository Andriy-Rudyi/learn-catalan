/* Small cards in the bottom right corner (layout.html): the messages of the
   page, and the reminder that words of "My dictionary" wait to be repeated.
   Without JavaScript the messages simply stay. */
(function () {
  'use strict';
  var box = document.getElementById('popups');
  if (!box) { return; }

  var QUIET = 4 * 60 * 60 * 1000;      // after the reminder is closed or followed
  var ASK_AGAIN = 10 * 60 * 1000;      // at the earliest
  var LONGEST_TIMER = 24 * 60 * 60 * 1000;

  function close(card) {
    if (card.classList.contains('popup-leaving')) { return; }
    card.classList.add('popup-leaving');
    window.setTimeout(function () { card.remove(); }, 200);
  }

  // A "success" leaves by itself, but not while it is being read (pointer or
  // focus on it); a longer text stays longer.
  function leaveLater(card) {
    var time = 5000 + 60 * card.textContent.trim().length;
    var timer = null;
    function start() {
      window.clearTimeout(timer);
      timer = window.setTimeout(function () { close(card); }, time);
    }
    function stop() { window.clearTimeout(timer); }
    card.addEventListener('mouseenter', stop);
    card.addEventListener('mouseleave', start);
    card.addEventListener('focusin', stop);
    card.addEventListener('focusout', start);
    start();
  }
  Array.prototype.forEach.call(box.querySelectorAll('.popup-success'), leaveLater);

  // The reminder. Closed or followed, it is quiet for a while (each person's
  // own time, for a shared computer).
  var url = box.getAttribute('data-reminder');
  var key = 'reminder-quiet-until-' + box.getAttribute('data-user');

  function quietFor() {
    try { return Number(localStorage.getItem(key) || 0) - Date.now(); } catch (e) { return 0; }
  }
  function beQuiet() {
    try { localStorage.setItem(key, String(Date.now() + QUIET)); } catch (e) { /* until the next page */ }
  }
  var timer = null;
  function askIn(time) {
    window.clearTimeout(timer);
    timer = window.setTimeout(ask, Math.min(Math.max(time, ASK_AGAIN), LONGEST_TIMER));
  }

  function show(items) {
    var old = box.querySelector('.popup-reminder');
    if (old) { old.remove(); }
    if (!items.length) { return; }
    var card = document.getElementById('popup-reminder').content.firstElementChild.cloneNode(true);
    items.forEach(function (item) {
      var link = document.createElement('a');
      link.className = 'popup-link';
      link.href = item.url;
      link.textContent = item.language + ': ' + item.words;
      link.addEventListener('click', beQuiet);
      card.querySelector('.popup-body').appendChild(link);
    });
    box.appendChild(card);
  }

  function ask() {
    var quiet = quietFor();
    if (quiet > 0) { askIn(quiet); return; }
    // A page in the background asks when the person comes back to it.
    if (document.hidden) {
      document.addEventListener('visibilitychange', ask, { once: true });
      return;
    }
    fetch(url, { credentials: 'same-origin' })
      .then(function (response) { return response.ok ? response.json() : { items: [] }; })
      .then(function (data) {
        show(data.items);
        if (data.ask_in !== null && data.ask_in !== undefined) { askIn(data.ask_in * 1000); }
      })
      .catch(function () { /* a reminder is not worth an error */ });
  }

  box.addEventListener('click', function (event) {
    if (!event.target.closest('[data-popup-close]')) { return; }
    var card = event.target.closest('.popup');
    if (card.classList.contains('popup-reminder')) {
      beQuiet();
      askIn(QUIET);
    }
    close(card);
  });

  if (url && window.fetch) { ask(); }
})();
