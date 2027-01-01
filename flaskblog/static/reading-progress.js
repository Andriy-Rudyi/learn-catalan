/* How much of a chapter or scene has been read (flaskblog/reader/progress.py,
 * partials/reading_place.html). Works on top of reader.js, which makes a span
 * of every word.
 *
 * A word counts as read once it, or a later one, has been on the screen for as
 * long as it takes to skim a screen: flicking through the pages is not reading.
 * The furthest word is sent now and then and when the page is left. A page
 * opened at a note (?note=, ?explain=) or at the talk under the text
 * (#messages) was not read up to there, so nothing
 * counts on that visit but the buttons.
 *
 * The reader can also set the place by hand, back too: under the card of a word,
 * or to the very beginning. Counting goes on from there once that word has left
 * the top of the screen, or what is under it would count at once.
 */
(function () {
  'use strict';

  var node = document.getElementById('reading-progress-config');
  var reader = window.LearnCatalanReader;
  if (!node || !reader || !window.fetch) { return; }
  var setup = JSON.parse(node.textContent);
  var S = setup.strings;
  var words = reader.words();
  var button = document.getElementById('reading-place-mark');
  var error = document.getElementById('reading-place-error');
  var resume = document.getElementById('reading-resume');
  var again = document.getElementById('reading-again');
  var furthest = setup.word;   // words read, as counted here
  var sent = setup.word;       // ...and as the site knows
  var finished = setup.finished;
  var counting = !finished && !/[?&](note|notes|explain)=/.test(window.location.search) &&
    !/^#messages(&|$)/.test(window.location.hash);
  var busy = false;
  var running = Promise.resolve();   // the last request
  var hold = 0;                // the place set by hand, still on the screen
  var seen = [];               // the last word on the screen, once a second
  var SEND_EVERY = 15000;
  var lastSent = 0;

  function show(percent, book) {
    document.getElementById('reading-place-part').textContent =
      finished ? S.done : S.part.replace('{percent}', percent);
    document.getElementById('reading-place-book').textContent = book + '%';
    button.textContent = finished ? S.unmark : S.mark;
    button.hidden = false;
    again.hidden = !percent;
    if (finished && resume) { resume.hidden = true; }
  }

  // The number of words down to the bottom of the screen (0: the text is below it).
  function onScreen() {
    var low = 0, high = words.length, bottom = window.innerHeight;
    while (low < high) {
      var middle = (low + high) >> 1;
      if (words[middle].getBoundingClientRect().bottom <= bottom) { low = middle + 1; } else { high = middle; }
    }
    return low;
  }

  function first() {
    var low = 0, high = words.length;
    while (low < high) {
      var middle = (low + high) >> 1;
      if (words[middle].getBoundingClientRect().top < 0) { low = middle + 1; } else { high = middle; }
    }
    return low;
  }

  function send(data, leaving, retried) {
    var body = new FormData();
    body.append('csrf_token', setup.token);
    body.append('part', setup.part);
    Object.keys(data).forEach(function (key) { body.append(key, data[key]); });
    busy = true;
    lastSent = Date.now();
    running = window.fetch(setup.url, {
      method: 'POST', body: body, credentials: 'same-origin', keepalive: !!leaving,
      headers: { 'X-Requested-With': 'fetch' }
    }).then(function (response) {
      // Logged out meanwhile: the answer is the login page, not JSON.
      return response.json();
    }).then(function (answer) {
      busy = false;
      if (!answer.ok && answer.token && !retried) {   // the page was open for too long
        setup.token = answer.token;
        return send(data, leaving, true);
      }
      if (!answer.ok) { throw new Error('refused'); }
      if (data.word) { sent = Math.max(sent, data.word); }
      // Marked by hand while a place was on its way: the mark is the newer one.
      if (data.word && finished !== answer.finished && !counting) { return true; }
      if (answer.finished && !finished) { document.dispatchEvent(new CustomEvent('reading-finished')); }
      finished = answer.finished;
      if (finished) { counting = false; }
      error.hidden = true;
      show(answer.percent, answer.book);
      return answer;
    }).catch(function () {
      busy = false;
      if (data.finished !== undefined) {
        error.textContent = S.failed;
        error.hidden = false;
      }
      return null;
    });
    return running;
  }

  // The place is after *count* words, whatever was counted before (0: not begun).
  function setPlace(count) {
    counting = false;
    // After a place still on its way, which would be further than this one.
    return running.then(function () { return send({ place: count }); }).then(function (answer) {
      if (!answer) { return null; }
      furthest = sent = count;
      hold = Math.max(1, count);
      seen = [];
      counting = !finished;
      if (resume) { resume.hidden = true; }
      return answer;
    });
  }

  function startAgain() {
    if (!window.confirm(S.again)) { return; }
    setPlace(0).then(function (answer) {
      if (!answer) { window.alert(S.failed); return; }
      if (words.length) { words[0].scrollIntoView({ block: 'center' }); }
    });
  }

  reader.foot(function (index) {
    var box = document.createElement('div');
    box.className = 'reading-stop';
    var stop = document.createElement('button');
    stop.type = 'button';
    stop.className = 'btn btn-sm btn-outline-secondary';
    stop.textContent = S.stop;
    stop.addEventListener('click', function () {
      stop.disabled = true;
      setPlace(index + 1).then(function (answer) {
        stop.disabled = false;
        box.lastChild.textContent = answer ? S.stopped.replace('{percent}', answer.percent) : S.failed;
        box.lastChild.className = 'small mb-0 ' + (answer ? 'text-success' : 'text-danger');
        stop.hidden = !!answer;
      });
    });
    var said = document.createElement('p');
    said.className = 'small mb-0';
    said.setAttribute('role', 'status');
    box.appendChild(stop);
    box.appendChild(said);
    return box;
  });

  function flush(leaving) {
    if (counting && furthest > sent && (leaving || !busy)) { send({ word: furthest }, leaving); }
  }

  function look() {
    if (!counting || document.hidden) { seen = []; return; }
    if (hold) {
      if (words[hold - 1].getBoundingClientRect().bottom > 0) { return; }
      hold = 0;
    }
    var last = onScreen();
    var stay = Math.min(20, Math.max(5, Math.round((last - first()) / 15)));   // seconds
    seen.push(last);
    if (seen.length > stay) { seen = seen.slice(-stay); }
    if (seen.length < stay) { return; }
    furthest = Math.max(furthest, Math.min.apply(null, seen));
    if (furthest > sent && !busy && (furthest >= words.length || Date.now() - lastSent > SEND_EVERY)) { flush(); }
  }

  button.addEventListener('click', function () {
    // Marked as not read: what is on the screen must not mark it again at once.
    counting = false;
    send({ finished: finished ? 0 : 1 });
  });

  Array.prototype.forEach.call(document.querySelectorAll('.reading-again'), function (node) {
    node.addEventListener('click', startAgain);
  });

  function goOn() {
    var word = words[Math.min(setup.word, words.length) - 1];
    if (word) { word.scrollIntoView({ block: 'center' }); }
  }
  var link = document.getElementById('reading-resume-go');
  if (link) {
    link.addEventListener('click', function (event) {
      event.preventDefault();
      goOn();
    });
  }
  // (Telegram adds its own data after "&".)
  if (/^#continue(&|$)/.test(window.location.hash)) {
    if (!finished) { goOn(); }
    if (window.history.replaceState) {   // so that a reload opens the place on the screen
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }

  show(setup.percent, setup.book);
  if (words.length) { window.setInterval(look, 1000); }
  document.addEventListener('visibilitychange', function () { if (document.hidden) { flush(true); } });
  window.addEventListener('pagehide', function () { flush(true); });
})();
