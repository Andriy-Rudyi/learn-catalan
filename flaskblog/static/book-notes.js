/* The switch over the text of a book (partials/reading_modes.html):
 *
 * - "analysis": the numbers of the notes everybody sees (flaskblog/reader/
 *   analysis.py) stand in the text; a number opens its note in the panel, a
 *   word is translated as usual;
 * - "words": the text alone, a word clicked is translated (reader.js);
 * - "notes": the words clicked or selected become the quotation of the
 *   reader's own note (flaskblog/notes/books.py), written in the panel. The
 *   passages that have a note are marked; clicking one opens its note.
 *
 * Works on top of reader.js (window.LearnCatalanReader). Everything is put
 * on the page with textContent, never as HTML.
 */
(function () {
  'use strict';

  var reader = window.LearnCatalanReader;
  var configNode = document.getElementById('book-notes-config');
  if (!reader || !configNode) { return; }
  var setup = JSON.parse(configNode.textContent);
  var S = setup.strings;
  var config = setup.notes || {};   // the reader's own notes; empty when nobody is logged in
  var items = config.items || [];
  var token = config.token;
  var mode = 'words';
  // The note being written: {note: the saved one or null, first, last, text};
  // first is null for a note to the whole chapter.
  var draft = null;
  var text = document.getElementById('reader-text');
  var buttons = document.querySelectorAll('.reading-modes [data-mode]');

  function el(tag, className, content) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (content !== undefined && content !== null) { node.textContent = content; }
    return node;
  }

  function button(className, content, pressed) {
    var node = el('button', className, content);
    node.type = 'button';
    node.addEventListener('click', pressed);
    return node;
  }

  function dirty() {
    return !!draft && draft.text.trim() !== (draft.note ? draft.note.text : '');
  }

  // -- the passage -----------------------------------------------------------------
  // "Mr." and an initial do not end a sentence.
  var END = /[.!?…]["')\]]*$/;
  var SHORT = /^["'(]*(?:Mrs?|Dr|St|[A-Z])\.$/;

  function ends(span) {
    return END.test(span.textContent) && !SHORT.test(span.textContent);
  }

  function sentence(index) {
    var list = reader.words();
    var place = list[index].parentNode;
    var first = index;
    var last = index;
    while (first > 0 && list[first - 1].parentNode === place && !ends(list[first - 1])) { first -= 1; }
    while (list[last + 1] && list[last + 1].parentNode === place && !ends(list[last])) { last += 1; }
    return { first: first, last: last };
  }

  function quoteOf(first, last) {
    return Array.prototype.slice.call(reader.words(), first, last + 1)
      .map(function (span) { return span.textContent; }).join(' ');
  }

  // The shortest passage with a note the word is in.
  function noteAt(index) {
    return items.filter(function (item) {
      return item.first !== null && item.first <= index && index <= item.last;
    }).sort(function (a, b) { return (a.last - a.first) - (b.last - b.first); })[0];
  }

  function paint() {
    var list = reader.words();
    list.forEach(function (span) { span.classList.remove('has-note'); });
    if (mode !== 'notes') { return; }
    items.forEach(function (item) {
      for (var i = item.first; item.first !== null && i <= item.last; i += 1) { list[i].classList.add('has-note'); }
    });
  }

  function markDraft() {
    if (draft && draft.first !== null) {
      reader.mark(draft.first, draft.last - draft.first + 1);
    } else {
      reader.mark(0, 0);
    }
  }

  // reader.js: the words from..to were clicked (one) or selected.
  function pick(from, to) {
    var found = from === to ? noteAt(from) : null;
    if (dirty() && (draft.note || found)) {
      show(S.unsaved);
      return;
    }
    if (found) {
      edit(found);
      return;
    }
    var place = from === to ? sentence(from) : { first: from, last: to };
    // What is already written stays: only the passage changes.
    draft = { note: null, first: place.first, last: place.last, text: draft && !draft.note ? draft.text : '' };
    show(place.last - place.first >= config.maxWords ? S.tooLong : '');
  }

  function edit(note) {
    draft = { note: note, first: note.first, last: note.last, text: note.text };
    show();
  }

  // -- the panel ----------------------------------------------------------------------
  function show(message, good) {
    var body = reader.panel();
    markDraft();
    if (draft) {
      body.appendChild(form(message));
    } else {
      if (message) { body.appendChild(el('p', 'small ' + (good ? 'text-success' : 'text-danger'), message)); }
      body.appendChild(el('p', 'text-muted', S.hint));
      body.appendChild(button('btn btn-sm btn-outline-info', S.whole, function () {
        draft = { note: null, first: null, last: null, text: '' };
        show();
        focus();
      }));
    }
    if (items.length && !draft) {
      var title = el('div', 'reader-panel-title', S.list + ': ' + items.length);
      title.setAttribute('role', 'heading');
      title.setAttribute('aria-level', '2');
      body.appendChild(title);
      items.forEach(function (item) { body.appendChild(card(item)); });
    }
    var all = el('a', 'small d-block mt-3', S.all);
    all.href = config.allUrl;
    body.appendChild(all);
  }

  function focus() {
    var area = document.getElementById('book-note-text');
    if (area) { area.focus(); }
  }

  function card(item) {
    var node = button('book-note-card', null, function () {
      edit(item);
      goTo(item);
    });
    if (item.quote) {
      var quote = el('span', 'book-note-quote is-short', item.quote);
      quote.lang = setup.lang;
      node.appendChild(quote);
    }
    node.appendChild(el('span', 'book-note-text', item.text));
    return node;
  }

  function goTo(item) {
    var span = item.first === null ? null : reader.words()[item.first];
    if (span) { span.scrollIntoView({ block: 'center' }); }
    reader.open(span);
  }

  function form(message) {
    var node = el('form', 'book-note-form');
    var quote = draft.note ? draft.note.quote : draft.first === null ? null : quoteOf(draft.first, draft.last);
    if (quote) {
      var box = el('blockquote', 'book-note-quote', quote);
      box.lang = setup.lang;
      node.appendChild(box);
    } else {
      node.appendChild(el('p', 'small text-muted mb-2', S.whole));
    }
    var area = el('textarea', 'form-control');
    area.id = 'book-note-text';
    area.rows = 5;
    area.maxLength = config.maxLength;
    area.placeholder = S.placeholder;
    area.setAttribute('aria-label', S.placeholder);
    area.value = draft.text;
    area.addEventListener('input', function () { draft.text = area.value; });
    area.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        save(node);
      }
    });
    node.appendChild(area);
    var status = el('p', 'small text-danger mb-0 mt-2 book-note-status', message || '');
    status.setAttribute('role', 'status');
    node.appendChild(status);
    var row = el('div', 'book-note-actions');
    var submit = el('button', 'btn btn-sm btn-info', S.save);
    submit.type = 'submit';
    row.appendChild(submit);
    row.appendChild(button('btn btn-sm btn-outline-secondary', S.cancel, function () {
      draft = null;
      show();
    }));
    if (draft.note) {
      row.appendChild(button('btn btn-sm btn-outline-danger', S.remove, function () { remove(node); }));
    }
    node.appendChild(row);
    node.addEventListener('submit', function (event) {
      event.preventDefault();
      save(node);
    });
    return node;
  }

  // -- the server ------------------------------------------------------------------------
  // Sends a form; an expired token is changed for the new one once.
  function send(url, values, again) {
    var body = new URLSearchParams();
    Object.keys(values).forEach(function (key) {
      if (values[key] !== null) { body.append(key, values[key]); }
    });
    body.append('csrf_token', token);
    return fetch(url, { method: 'POST', body: body, credentials: 'same-origin',
                        headers: { 'X-Requested-With': 'fetch', Accept: 'application/json' } })
      .then(function (response) { return response.json(); })
      .then(function (answer) {
        if (answer.token && !again) {
          token = answer.token;
          return send(url, values, true);
        }
        return answer;
      });
  }

  function busy(node, waiting, message) {
    node.querySelectorAll('button, textarea').forEach(function (field) { field.disabled = waiting; });
    node.querySelector('.book-note-status').textContent = message;
  }

  function save(node) {
    var now = draft;
    if (!now.text.trim()) {
      focus();
      return;
    }
    busy(node, true, S.saving);
    send(now.note ? now.note.url : config.url,
         now.note ? { text: now.text } : { text: now.text, part: config.part, first: now.first, last: now.last })
      .then(function (answer) {
        if (!answer.ok) {
          busy(node, false, answer.error || S.failed);
          return;
        }
        items = items.filter(function (item) { return item.id !== answer.note.id; }).concat(answer.note);
        items.sort(function (a, b) {
          return (a.first === null ? -1 : a.first) - (b.first === null ? -1 : b.first) || a.id - b.id;
        });
        done(now, S.saved);
      })
      .catch(function () { busy(node, false, S.failed); });
  }

  function remove(node) {
    var now = draft;
    if (!window.confirm(S.confirm)) { return; }
    busy(node, true, '');
    send(now.note.deleteUrl, {})
      .then(function (answer) {
        if (!answer.ok) { throw new Error('not removed'); }
        items = items.filter(function (item) { return item.id !== now.note.id; });
        done(now, '');
      })
      .catch(function () { busy(node, false, S.notRemoved); });
  }

  // The mode may have been switched, or another passage picked, while waiting.
  function done(now, message) {
    paint();
    if (draft !== now) { return; }
    draft = null;
    if (mode === 'notes') { show(message, true); }
  }

  // -- the analysis -------------------------------------------------------------------------
  function putNumbers() {
    var list = reader.words();
    setup.analysis.forEach(function (note) {
      var span = list[note.last];
      var mark = el('a', 'analysis-mark', note.number);
      mark.id = 'mark-' + note.number;
      mark.href = '#analysis-' + note.number;
      mark.setAttribute('aria-label', S.explanation.replace('{number}', note.number));
      mark.addEventListener('click', function (event) {
        event.preventDefault();
        explain(note);
      });
      // In the text Enter is the word's (reader.js).
      mark.addEventListener('keydown', function (event) { event.stopPropagation(); });
      span.parentNode.insertBefore(mark, span.nextSibling);
    });
  }

  // A part of a note that opens at a touch. The English of the notes stays
  // open, or closed, in every note once the reader has chosen.
  var ENGLISH = 'langwave:reading:english';

  function inEnglish() {
    try { return window.localStorage.getItem(ENGLISH) === '1'; } catch (e) { return false; }
  }

  function fold(className, title, words) {
    var node = el('details', className);
    node.appendChild(el('summary', null, title));
    var line = el('p', null, words);
    line.lang = 'en';
    node.appendChild(line);
    keepOpen(node);
    return node;
  }

  function keepOpen(node) {
    if (!node.classList.contains('in-english')) { return; }
    node.open = inEnglish();
    node.querySelector('summary').addEventListener('click', function () {
      try { window.localStorage.setItem(ENGLISH, node.open ? '0' : '1'); } catch (e) { /* ignore */ }
    });
  }

  document.querySelectorAll('.analysis-list .in-english').forEach(keepOpen);

  function explain(note, go) {
    var list = reader.words();
    var body = reader.panel();
    list.forEach(function (span) { span.classList.remove('is-active'); });
    reader.mark(note.first, note.last - note.first + 1);
    var title = el('div', 'reader-panel-title', S.explanation.replace('{number}', note.number));
    title.setAttribute('role', 'heading');
    title.setAttribute('aria-level', '2');
    body.appendChild(title);
    var quote = el('blockquote', 'book-note-quote', note.quote);
    quote.lang = setup.lang;
    body.appendChild(quote);
    var words = el('p', 'book-note-text', note.text);
    words.lang = note.lang;
    body.appendChild(words);
    if (note.english) { body.appendChild(fold('in-english', S.english, note.english)); }
    if (note.essay) { body.appendChild(fold('analysis-essay', S.essay, note.essay)); }
    // The tags are those of the list under the text.
    var tags = document.querySelector('#analysis-' + note.number + ' .analysis-tags');
    if (tags) { body.appendChild(tags.cloneNode(true)); }
    var row = el('div', 'book-note-actions');
    [[-1, '← ' + S.previous], [1, S.next + ' →']].forEach(function (step) {
      var other = setup.analysis[note.number - 1 + step[0]];
      if (!other) { return; }
      row.appendChild(button('btn btn-sm btn-outline-secondary', step[1], function () { explain(other, true); }));
    });
    body.appendChild(row);
    if (go) { list[note.first].scrollIntoView({ block: 'center' }); }
    reader.open(list[note.first]);
  }

  // The list under the text: a quotation leads back to its place.
  document.querySelectorAll('[data-mark]').forEach(function (link) {
    link.addEventListener('click', function (event) {
      event.preventDefault();
      if (turn('analysis', true)) { explain(setup.analysis[link.getAttribute('data-mark') - 1], true); }
    });
  });

  // -- the modes ---------------------------------------------------------------------------
  // Returns whether the mode is on: a note being written is not thrown away.
  function turn(wanted, byHand) {
    if (wanted === mode) { return true; }
    if (dirty()) {
      show(S.unsaved);
      reader.open(null);
      return false;
    }
    mode = wanted;
    draft = null;
    buttons.forEach(function (node) {
      node.setAttribute('aria-pressed', String(node.getAttribute('data-mode') === mode));
    });
    text.classList.toggle('has-numbers', mode === 'analysis');
    reader.pick(mode === 'notes' ? pick : null);
    paint();
    if (mode === 'notes') { show(); }
    if (mode === 'analysis') { reader.panel().appendChild(el('p', 'text-muted mb-0', S.analysisHint)); }
    if (byHand) {
      if (mode === 'notes') { reader.open(null); }
      try {
        window.localStorage.setItem(setup.store, mode);
      } catch (e) { /* storage off: the mode is chosen again in each chapter */ }
    }
    return true;
  }

  function has(name) {
    return Array.prototype.some.call(buttons, function (node) { return node.getAttribute('data-mode') === name; });
  }

  buttons.forEach(function (node) {
    node.addEventListener('click', function () { turn(node.getAttribute('data-mode'), true); });
  });
  window.addEventListener('beforeunload', function (event) {
    if (dirty()) {
      event.preventDefault();
      event.returnValue = '';
    }
  });

  // ?notes=1 opens the reader's notes, ?note=12 that note, ?explain=3 that
  // number of the analysis (from the exam page); else the mode of
  // the last chapter, or the analysis where there is one.
  putNumbers();
  var asked = /[?&]note=(\d+)/.exec(window.location.search);
  var first = null;
  try { first = window.localStorage.getItem(setup.store); } catch (e) { /* ignore */ }
  if (asked || /[?&]notes=1/.test(window.location.search)) { first = 'notes'; }
  var number = /[?&]explain=(\d+)/.exec(window.location.search);
  if (number) { first = 'analysis'; }
  if (!first || !has(first)) { first = has('analysis') ? 'analysis' : 'words'; }
  turn(first);
  if (number && setup.analysis[number[1] - 1]) { explain(setup.analysis[number[1] - 1], true); }
  var wanted = asked && items.filter(function (item) { return item.id === Number(asked[1]); })[0];
  if (wanted) {
    edit(wanted);
    goTo(wanted);
  }
})();
