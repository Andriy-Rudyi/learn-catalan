/* The messages of the page, small cards in the bottom right corner, and the bell
   in the header: words of "My dictionary" wait to be repeated, and messages of
   those one reads a book with; for the editors, words the dictionaries lack (layout.html).
   Without JavaScript the messages simply stay. */
(function () {
  'use strict';
  var box = document.getElementById('popups');
  if (!box) { return; }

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

  box.addEventListener('click', function (event) {
    if (event.target.closest('[data-popup-close]')) { close(event.target.closest('.popup')); }
  });

  // The bell is there while something waits, and lies over nothing.
  var bell = document.getElementById('word-bell');
  if (!bell || !window.fetch) { return; }
  var ASK_AGAIN = 10 * 60 * 1000;      // at the earliest
  var LONGEST_TIMER = 24 * 60 * 60 * 1000;
  var timer = null;

  function part(parent, className, text) {
    var span = document.createElement('span');
    span.className = className;
    span.textContent = text;
    parent.appendChild(span);
    return span;
  }

  // One group of the list: [{code, name, text, count, url}]; how many in all.
  function fill(id, items) {
    var list = document.getElementById(id);
    if (!list) { return 0; }             // the editors' group, for anyone else
    var total = 0;
    Array.prototype.forEach.call(list.querySelectorAll('a'), function (link) { link.remove(); });
    items.forEach(function (item) {
      var link = document.createElement('a');
      link.className = 'dropdown-item lc-bell-item';
      link.href = item.url;
      part(link, 'lc-bell-code', item.code.toUpperCase()).setAttribute('aria-hidden', 'true');
      var text = part(link, 'lc-bell-text', '');
      part(text, 'lc-bell-language', item.name);
      text.appendChild(document.createTextNode(' '));
      part(text, 'lc-bell-words', item.text);
      part(link, 'lc-bell-go', '').setAttribute('aria-hidden', 'true');
      list.appendChild(link);
      total += item.count;
    });
    list.hidden = !total;
    return total;
  }

  function show(data) {
    var total = fill('word-bell-messages', data.messages || []) + fill('word-bell-suggested', data.suggested || []) +
      fill('word-bell-words', data.items);
    document.getElementById('word-bell-count').textContent = total > 99 ? '99+' : total;
    bell.hidden = !total;
  }

  function ask() {
    // A page in the background asks when the person comes back to it.
    if (document.hidden) {
      document.addEventListener('visibilitychange', ask, { once: true });
      return;
    }
    fetch(bell.getAttribute('data-reminder'), { credentials: 'same-origin' })
      .then(function (response) { return response.ok ? response.json() : { items: [] }; })
      .then(function (data) {
        show(data);
        if (data.ask_in !== null && data.ask_in !== undefined) {
          window.clearTimeout(timer);
          timer = window.setTimeout(ask, Math.min(Math.max(data.ask_in * 1000, ASK_AGAIN), LONGEST_TIMER));
        }
      })
      .catch(function () { /* a reminder is not worth an error */ });
  }
  ask();
})();
