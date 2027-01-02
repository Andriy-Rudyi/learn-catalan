/* /text: click a word of a Catalan text for its form, translation and
 * synonyms in that same form (flaskblog/reader). A synonym can replace the
 * word; every replacement is kept in a history you can go back through.
 * An expression of the dictionary the word belongs to is shown before it,
 * and a few words selected together are translated as a whole. All of them
 * can be added to "My dictionary" from the panel.
 *
 * The reading pages (/reading/...) use the same panel in "read" mode: the
 * text is already on the page, its words are clickable, nothing is replaced.
 *
 * A PDF of the reader's own (flaskblog/reader/pdf.py) is such a text page by
 * page, with the words the dictionary lacks underlined and listed.
 *
 * Everything the server sends is put on the page with textContent, never as
 * HTML. The text and its history stay in this browser (localStorage) so a
 * reload does not lose them.
 */
(function () {
  'use strict';

  var configNode = document.getElementById('reader-config');
  if (!configNode) { return; }
  var config = JSON.parse(configNode.textContent);
  var S = config.strings;
  var READ_ONLY = config.mode === 'read';
  // The language sections (flaskblog/langsites) keep their own text and
  // have no synonyms; their words are spoken in their own language.
  var STORE = config.store || 'learn-catalan:text:v1';
  var SYNONYMS = config.synonyms !== false;
  var sourceNode = document.getElementById('reader-source');
  var MAX = (sourceNode && parseInt(sourceNode.getAttribute('maxlength'), 10)) || 20000;

  var els = {
    input: document.getElementById('reader-input'),
    source: document.getElementById('reader-source'),
    start: document.getElementById('reader-start'),
    example: document.getElementById('reader-example'),
    view: document.getElementById('reader-view'),
    text: document.getElementById('reader-text'),
    edit: document.getElementById('reader-edit'),
    undo: document.getElementById('reader-undo'),
    copy: document.getElementById('reader-copy'),
    empty: document.getElementById('reader-panel-empty'),
    body: document.getElementById('reader-panel-body'),
    panel: document.getElementById('reader-panel'),
    close: document.getElementById('reader-panel-close'),
    historyBox: document.getElementById('reader-history-box'),
    history: document.getElementById('reader-history')
  };

  // history[0] is the text as pasted; each later step = {text, from, to}.
  var LONG = 70;     // characters of a selection shown in two lines
  var MAX_HERE = 2000;   // characters translated in the browser at once
  var CONTEXT = 8;   // words sent on each side of a click (reader/phrases.py)
  var state = { history: [], active: -1, request: 0, selected: null };
  var cache = {};
  var picker = null;   // the notes mode of a book (book-notes.js) takes the words clicked
  var foot = null;     // see LearnCatalanReader.foot

  // A PDF: {name, notes, missing: [[word, times]], pages: [text], at: the page shown}.
  var pdf = null;
  var missing = {};    // its words the dictionary lacks

  // -- helpers -------------------------------------------------------------------
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = text; }
    return node;
  }

  function current() {
    var last = state.history[state.history.length - 1];
    return last ? last.text : '';
  }

  function save() {
    if (pdf) { pdf.pages[pdf.at] = current(); }
    try {
      window.localStorage.setItem(STORE, JSON.stringify({ history: state.history, pdf: pdf || undefined }));
    } catch (e) { /* private window or storage off: the page still works */ }
  }

  function load() {
    try {
      var raw = window.localStorage.getItem(STORE);
      var data = raw ? JSON.parse(raw) : null;
      if (data && Array.isArray(data.history) && data.history.length &&
          typeof data.history[0].text === 'string') {
        return data;
      }
    } catch (e) { /* ignore */ }
    return null;
  }

  // Words are the runs of non-space characters; the spaces are kept as they are.
  function chunks(text) {
    return text.split(/(\s+)/).filter(function (chunk) { return chunk !== ''; });
  }

  // The cleaned word inside a chunk ("l'home," holds "home"): replace only that.
  function replaceIn(chunk, core, replacement) {
    var at = chunk.toLowerCase().indexOf(core.toLowerCase());
    if (at < 0 || !core) { return replacement; }
    return chunk.slice(0, at) + replacement + chunk.slice(at + core.length);
  }

  // -- the text ------------------------------------------------------------------------
  function render() {
    var text = current();
    els.text.textContent = '';
    var index = 0;
    chunks(text).forEach(function (chunk) {
      if (/^\s+$/.test(chunk)) {
        els.text.appendChild(document.createTextNode(chunk));
        return;
      }
      var span = el('span', 'reader-word', chunk);
      span.setAttribute('data-i', String(index));
      if (index === state.active) { span.classList.add('is-active'); }
      if (pdf && missing[wordKey(chunk)]) { span.classList.add('is-missing'); }
      els.text.appendChild(span);
      index += 1;
    });
    els.undo.disabled = state.history.length < 2;
    renderHistory();
  }

  function words() {
    return els.text.querySelectorAll('.reader-word');
  }

  function renderHistory() {
    els.history.textContent = '';
    if (state.history.length < 2) {
      els.historyBox.hidden = true;
      return;
    }
    els.historyBox.hidden = false;
    state.history.forEach(function (step, position) {
      var item = el('li');
      if (position === 0) {
        item.appendChild(el('span', 'text-muted', S.original));
      } else {
        item.appendChild(el('del', null, step.from));
        item.appendChild(document.createTextNode(' → '));
        item.appendChild(el('ins', null, step.to));
      }
      if (position < state.history.length - 1) {
        var back = el('button', 'btn btn-link btn-sm reader-history-back', S.restore);
        back.type = 'button';
        back.addEventListener('click', function () {
          state.history = state.history.slice(0, position + 1);
          state.active = -1;
          save();
          render();
          showEmpty();
        });
        item.appendChild(back);
      }
      els.history.appendChild(item);
    });
  }

  function start(text) {
    text = (text || '').replace(/\r\n?/g, '\n');
    if (!text.trim()) { return; }
    if (text.length > MAX) {
      window.alert(S.tooLong);
      return;
    }
    usePdf(null);
    showText(text);
    els.input.hidden = true;
    els.view.hidden = false;
    els.text.focus();
  }

  // A text, or a page of a PDF, from its beginning.
  function showText(text) {
    state.history = [{ text: text }];
    state.active = -1;
    save();
    render();
    showEmpty();
  }

  // -- a PDF of the reader's own ---------------------------------------------------
  // What stands around a word: as EDGES in flaskblog/reader/pdf.py.
  var EDGES = '[\\s!-/:-@\\[-`{-~\\u00a0-\\u00b6\\u00b8-\\u00bf\\u2000-\\u206f\\u3000-\\u303f0-9]+';
  var EDGE = new RegExp('^' + EDGES + '|' + EDGES + '$', 'g');

  function wordKey(chunk) {
    return chunk.replace(EDGE, '').replace(/’/g, "'").toLowerCase();
  }

  function byId(id) { return document.getElementById(id); }

  // The file is shown over the text, and its pages are turned under it.
  function usePdf(data) {
    pdf = data;
    missing = Object.create(null);
    if (!byId('reader-pdf-box')) { return; }
    byId('reader-pdf-box').hidden = !pdf;
    byId('reader-pages').hidden = !pdf || pdf.pages.length < 2;
    if (!pdf) { return; }
    byId('reader-pdf-name').textContent = pdf.name;
    var notes = byId('reader-pdf-notes');
    notes.textContent = '';
    pdf.notes.forEach(function (note) { notes.appendChild(el('p', 'mb-1', note)); });
    byId('reader-pdf-missing').hidden = !pdf.missing.length;
    byId('reader-pdf-count').textContent = pdf.missing.length;
    byId('reader-page').max = pdf.pages.length;
    byId('reader-page').value = pdf.at + 1;
    byId('reader-page-total').textContent = pdf.pages.length;
    var list = byId('reader-pdf-words');
    list.textContent = '';
    pdf.missing.forEach(function (found) {
      missing[found[0]] = true;
      var button = el('button', 'reader-chip');
      button.type = 'button';
      button.appendChild(el('span', 'reader-chip-text', found[0]));
      if (found[1] > 1) { button.appendChild(el('span', 'reader-chip-register', '×' + found[1])); }
      if (config.pdf && config.pdf.strings) { button.title = config.pdf.strings.goTo.replace('{word}', found[0]); }
      button.addEventListener('click', function () { goTo(found[0]); });
      list.appendChild(button);
    });
  }

  function turnTo(at) {
    if (!pdf || isNaN(at)) { return; }
    at = Math.max(0, Math.min(pdf.pages.length - 1, at));
    if (at !== pdf.at) {
      pdf.at = at;
      showText(pdf.pages[at]);
    }
    byId('reader-page').value = at + 1;
    byId('reader-page-back').disabled = at === 0;
    byId('reader-page-next').disabled = at === pdf.pages.length - 1;
  }

  // The next place of a word, from the one shown on; round to the first one.
  function goTo(word) {
    function places(text) {
      var found = [];
      text.split(/\s+/).filter(Boolean).forEach(function (chunk, index) {
        if (wordKey(chunk) === word) { found.push(index); }
      });
      return found;
    }
    var here = places(pdf.pages[pdf.at]).filter(function (index) { return index > state.active; });
    for (var step = 1; !here.length && step <= pdf.pages.length; step += 1) {
      var at = (pdf.at + step) % pdf.pages.length;
      here = places(pdf.pages[at]);
      if (here.length) { turnTo(at); }
    }
    if (!here.length) { return; }
    var span = words()[here[0]];
    if (!isSheet() && span.scrollIntoView) { span.scrollIntoView({ block: 'center' }); }
    select(here[0]);
  }

  function openPdf(data) {
    data.at = 0;
    pdf = null;                // the page of the file before is not written over this one's
    usePdf(data);
    showText(data.pages[0]);
    turnTo(0);
    els.input.hidden = true;
    els.view.hidden = false;
  }

  function wirePdf() {
    var P = config.pdf && config.pdf.strings;
    var input = byId('reader-pdf');
    var status = byId('reader-pdf-status');
    if (byId('reader-pages')) {
      byId('reader-page-back').addEventListener('click', function () { turnTo(pdf.at - 1); });
      byId('reader-page-next').addEventListener('click', function () { turnTo(pdf.at + 1); });
      byId('reader-page').addEventListener('change', function () { turnTo(parseInt(this.value, 10) - 1); });
      byId('reader-pages').addEventListener('submit', function (event) {
        event.preventDefault();
        turnTo(parseInt(byId('reader-page').value, 10) - 1);
      });
    }
    if (!P || !input) { return; }

    function say(text, wrong) {
      status.textContent = text;
      status.className = wrong ? 'text-danger mb-0' : 'mb-0';
    }
    function post(file, again) {
      var form = new FormData();
      form.append('csrf_token', config.pdf.token);
      form.append('pdf', file);
      return fetch(config.pdf.url, { method: 'POST', body: form, credentials: 'same-origin',
                                     headers: { 'X-Requested-With': 'fetch', Accept: 'application/json' } })
        .then(function (response) { return response.json(); })
        .then(function (answer) {
          if (answer.token && !again) {          // the page was open for too long
            config.pdf.token = answer.token;
            return post(file, true);
          }
          return answer;
        });
    }
    input.addEventListener('change', function () {
      var file = input.files && input.files[0];
      if (!file) { return; }
      if (file.size > config.pdf.maxBytes) {
        say(P.tooBig, true);
        input.value = '';
        return;
      }
      say(P.reading);
      input.disabled = true;
      post(file).then(function (answer) {
        if (!answer.pages) {
          say(answer.error || P.failed, true);
          return;
        }
        say('');
        openPdf(answer);
      }).catch(function () { say(P.failed, true); })
        .then(function () {
          input.disabled = false;
          input.value = '';
        });
    });
  }

  function showEmpty() {
    state.selected = null;
    mark(0, 0);
    els.body.textContent = '';
    els.empty.hidden = false;
    closeSheet();
  }

  // -- the panel as a bottom sheet on narrow screens (see main.css) ---------------
  var sheetQuery = window.matchMedia ? window.matchMedia('(max-width: 991.98px)') : null;

  function isSheet() {
    return !!(sheetQuery && sheetQuery.matches);
  }

  function openSheet(span) {
    if (!isSheet() || !els.panel) { return; }
    els.panel.classList.add('is-open');
    document.body.classList.add('reader-sheet-open');
    // Keep the tapped word in sight above the sheet: near the top third.
    if (span && span.getBoundingClientRect) {
      var top = span.getBoundingClientRect().top;
      var wanted = window.innerHeight * 0.25;
      if (top > window.innerHeight * 0.4 || top < 110) {
        window.scrollBy({ top: top - wanted, behavior: 'smooth' });
      }
    }
  }

  function closeSheet() {
    if (!els.panel) { return; }
    els.panel.classList.remove('is-open');
    document.body.classList.remove('reader-sheet-open');
  }

  // -- a few words: an expression, or a selection ---------------------------------
  function mark(from, count) {
    words().forEach(function (span, index) {
      span.classList.toggle('is-phrase', index >= from && index < from + count);
    });
  }

  // The words next to a click (or to index..last), within its paragraph or speech.
  function context(list, index, last) {
    function place(span) {
      var node = span.closest('.play-lines, [data-words]');
      return node && node.parentNode.closest('.play-lines') || node;
    }
    var here = place(list[index]);
    function side(edge, step) {
      var found = [];
      for (var i = edge + step; list[i] && found.length < CONTEXT && place(list[i]) === here; i += step) {
        found.push(list[i].textContent);
      }
      return found;
    }
    return { before: side(index, -1).reverse().join(' '),
             after: side(last === undefined ? index : last, 1).join(' ') };
  }

  // "Mr." and an initial do not end a sentence.
  var END = /[.!?…]["'»”’)\]]*$/;
  var SHORT = /^["'(]*(?:Mrs?|Dr|St|[A-Z])\.$/;

  // The places of the first and last words of the sentence word *index* is in.
  function sentence(index) {
    var list = words();
    // Whether the text goes on from word i to the next one: the same
    // paragraph (a pasted text has them on lines of their own), no full stop.
    function goesOn(i) {
      var span = list[i];
      var next = list[i + 1];
      if (!span || !next || next.parentNode !== span.parentNode) { return false; }
      if (span.nextSibling && span.nextSibling.nodeType === 3 && !READ_ONLY &&
          span.nextSibling.nodeValue.indexOf('\n') >= 0) { return false; }
      return !END.test(span.textContent) || SHORT.test(span.textContent);
    }
    var first = index;
    var last = index;
    while (first > 0 && goesOn(first - 1)) { first -= 1; }
    while (goesOn(last)) { last += 1; }
    return { first: first, last: last };
  }

  // What stands around words from..to in their sentence, for "My dictionary":
  // the sentence, or as much of a long one as fits; empty when they are all of it.
  function example(from, to) {
    var list = words();
    if (!list[from] || !list[to]) { return ''; }
    var first = sentence(from).first;
    var last = sentence(to).last;
    if (first === from && last === to) { return ''; }
    function text(start, end) {
      return (start > first ? '… ' : '') + Array.prototype.slice.call(list, start, end + 1)
        .map(function (span) { return span.textContent; }).join(' ') + (end < last ? ' …' : '');
    }
    var start = first;
    var end = last;
    while (text(start, end).length > saving.maxExample && (start < from || end > to)) {
      if (from - start > end - to) { start += 1; } else { end -= 1; }
    }
    return text(start, end).length > saving.maxExample ? '' : text(start, end);
  }

  // Words from..to (both included), by mouse, touch or Shift and the arrows.
  function selectPhrase(from, to) {
    var list = words();
    var text = Array.prototype.slice.call(list, from, to + 1)
      .map(function (span) { return span.textContent; }).join(' ');
    state.selected = { from: from, to: to };
    list.forEach(function (span) { span.classList.remove('is-active'); });
    mark(from, to - from + 1);
    openSheet(list[from]);
    if (picker) {
      picker(from, to);
      return;
    }
    if (text.length > S.phraseMax) {
      state.request += 1;
      // Too much for the server, not for the book or the model.
      if ((neural || (config.book && !config.book.original)) && text.length <= MAX_HERE) {
        showPhrase({ text: text, translation: null, method: 'words', phrases: [], tooLong: true }, null, from, to);
        return;
      }
      message(S.phraseTooLong, 'text-muted');
      return;
    }
    ask(config.phraseUrl + '?q=' + encodeURIComponent(text), function (data) {
      showPhrase(data, context(list, from, to), from, to);
    });
  }

  function showPhrase(data, near, from, to) {
    els.body.textContent = '';
    var title = head(data.text, 'reader-panel-word is-long');
    if (data.text.length > LONG) { foldable(title.firstChild); }
    els.body.appendChild(title);
    if (data.method !== 'dictionary') {
      var line = el('div', 'reader-phrase-translation', data.translation);
      var made = el('div', 'reader-reading-form',
                    data.method === 'memory' ? S.memory : data.translation ? S.words : data.tooLong ? '' : S.phraseNothing);
      els.body.appendChild(line);
      els.body.appendChild(made);
      if (saving) {
        els.body.appendChild(data.text.length > saving.maxTerm
          ? el('p', 'small text-muted mt-2 mb-0', saving.strings.tooLong)
          : ownBox(data, tidy(data.text), { from: from, to: to },
                   function () { return data.ai ? data.ai.translation : line.textContent; }));
      } else {
        loginLink();
      }
      if (data.method === 'words') { translateWell(data, line, made, from, to); }
    }
    if (config.ai && (config.ai.url || !neural) && data.method === 'words' && !data.tooLong) { els.body.appendChild(aiBox(data, near)); }
    if (!data.phrases.length) { return; }
    if (data.method !== 'dictionary') { els.body.appendChild(heading(S.phrases)); }
    data.phrases.forEach(function (phrase) { els.body.appendChild(readingCard(phrase, phrasePlace(phrase, from))); });
    if (data.method === 'dictionary') { loginLink(); }
  }

  // The reader has just seen the words: two lines of them, all at a touch.
  function foldable(node) {
    node.classList.add('is-folded');
    node.setAttribute('role', 'button');
    node.setAttribute('aria-expanded', 'false');
    node.tabIndex = 0;
    function turn(event) {
      if (event.type === 'keydown') {
        if (event.key !== 'Enter' && event.key !== ' ') { return; }
        event.preventDefault();
      }
      node.setAttribute('aria-expanded', String(!node.classList.toggle('is-folded')));
    }
    node.addEventListener('click', turn);
    node.addEventListener('keydown', turn);
  }

  // -- the neural model in the browser (translator-model.js) ------------------------------------
  // The selection word by word is there at once; the model's sentence takes its
  // place. The model is downloaded only when the reader asks for it.
  var neural = null;
  var neuralNote = null;     // where the download now shows how it goes
  if (config.model && window.LangWaveModel) {
    neural = window.LangWaveModel(Object.assign({
      onProgress: function (pair, progress) {
        var bar = neuralNote && neuralNote.querySelector('progress');
        if (bar) {
          bar.max = progress.total;
          bar.value = progress.loaded;
        }
      }
    }, config.model));
    if (!neural.supported) { neural = null; }
  }

  // The book itself, if it is there in the page's language (or in English,
  // for the model), else the model.
  function translateWell(data, line, made, from, to) {
    var box = el('div', 'reader-neural');
    els.body.appendChild(box);
    var around = el('div');
    els.body.appendChild(around);
    function better(text, label) {
      line.textContent = text;
      made.textContent = label;
      box.textContent = '';
      offerTranslation(data, text);
      if (!data.translation) { return; }
      var plain = el('details', 'small text-muted');
      plain.appendChild(el('summary', null, S.wordByWord));
      plain.appendChild(document.createTextNode(data.translation));
      box.appendChild(plain);
    }
    // The sentence a few words were taken from.
    function whole(text, label) {
      around.className = 'reader-around';
      around.appendChild(heading(config.book.around));
      around.appendChild(el('div', null, text));
      around.appendChild(el('div', 'reader-reading-form', label));
    }
    bookSentences(from, to).then(function (book) {
      if (book && !config.book.original) {
        var text = book.rows.map(function (row) { return row.text; }).join(' ');
        if (book.all) {
          better(text, config.book.label);
          return;
        }
        whole(text, config.book.label);
      }
      if (neural) { neuralBox(data, box, better, whole, book && config.book.original ? book : null); }
    });
  }

  // The chapter in the other language: asked for as soon as something is being
  // selected, so that it is here when the selection rests.
  var chapter = null;
  function loadChapter() {
    if (!config.book) { return Promise.resolve(null); }
    chapter = chapter || fetch(config.book.url, { credentials: 'same-origin' }).then(function (response) {
      if (!response.ok) { throw new Error(String(response.status)); }
      return response.json();
    }).catch(function () {
      chapter = null;
      return null;
    });
    return chapter;
  }

  // The sentences of the book words from..to are in: {rows: [{here, text}],
  // all: whether (nearly) all their words are selected}, or null.
  function bookSentences(from, to) {
    return loadChapter().then(function (paragraphs) {
      if (!paragraphs) { return null; }
      var list = Array.prototype.map.call(words(), function (span) { return span.textContent; });
      var rows = [];
      var count = 0;
      var start = 0;
      paragraphs.forEach(function (sentences) {
        sentences.forEach(function (sentence) {
          var end = start + sentence[0];
          if (start <= to && end > from) {
            rows.push({ here: list.slice(start, end).join(' '), text: sentence[1] });
            count += sentence[0];
          }
          start = end;
        });
      });
      if (!rows.length || !rows.every(function (row) { return row.text; })) { return null; }
      return { rows: rows, all: (to - from + 1) / count >= 0.85 };
    });
  }

  function neuralBox(data, box, better, whole, original) {
    var M = config.model.strings;
    var pair = config.model.pair;

    function inTurn(parts) {
      return Promise.all(parts.map(function (part) {
        return neural.translate(pair, part[0], part[1]);
      })).then(function (made) { return made.join(' '); });
    }
    function fromOriginal() {
      var parts = [];
      original.rows.forEach(function (row) {
        window.LangWaveModel.sentences(row.text).forEach(function (sentence) { parts.push([row.here, sentence]); });
      });
      return inTurn(parts);
    }
    function translate() {
      if (original && original.all) {
        return fromOriginal().then(function (text) { better(text, config.book.label); });
      }
      return inTurn(window.LangWaveModel.sentences(data.text).map(function (part) { return [part]; }))
        .then(function (text) {
          better(text, M.model);
          return original && fromOriginal().then(function (sentence) { whole(sentence, config.book.label); });
        });
    }
    function size(text) { return text.replace('{size}', Math.round(neural.bytes(pair) / 1e6)); }
    function offer(text, label) {
      box.textContent = '';
      box.appendChild(el('p', 'small text-muted mb-1', text));
      var button = el('button', 'btn btn-sm btn-info', label);
      button.type = 'button';
      button.addEventListener('click', function () {
        box.textContent = '';
        box.appendChild(el('p', 'small text-muted mb-1', size(M.modelLoading)));
        var bar = el('progress', 'translator-progress');
        bar.setAttribute('aria-label', size(M.modelLoading));
        box.appendChild(bar);
        neuralNote = box;
        translate().catch(function () { offer(M.modelFailed, M.modelRetry); });
      });
      box.appendChild(button);
    }

    (neural.ready(pair) ? Promise.resolve(true) : neural.kept(pair)).then(function (kept) {
      if (kept && !neural.crashed) {
        translate().catch(function () { offer(M.modelFailed, M.modelRetry); });
      } else {
        offer(size(M.modelOffer), M.modelStart);
      }
    });
  }

  // A real translation instead of word by word, with the visitor's own AI key:
  // asked for only when the button is pressed.
  function aiBox(data, near) {
    var ai = config.ai;
    var box = el('div', 'reader-ai');
    if (!ai.url) {
      box.appendChild(link(ai.link, ai.linkText));
      return box;
    }
    function done(found) {
      box.textContent = '';
      box.appendChild(el('div', 'reader-phrase-translation', found.translation));
      box.appendChild(el('div', 'reader-reading-form', S.aiBy.replace('{name}', found.name)));
    }
    if (data.ai) {
      done(data.ai);
      return box;
    }
    var button = el('button', 'btn btn-sm btn-outline-info', S.aiAsk);
    button.type = 'button';
    var note = el('div', 'reader-reading-form', ai.note);
    button.addEventListener('click', function () {
      button.disabled = true;
      button.textContent = S.aiWait;
      fetch(ai.url, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ text: data.text, before: near.before, after: near.after, source: ai.source })
      })
        .then(function (response) {
          return response.json().catch(function () { return {}; });
        })
        .then(function (found) {
          if (found.translation) {
            data.ai = found;
            done(found);
            offerTranslation(data, found.translation);
            return;
          }
          failed(found.error);
        })
        .catch(function () { failed(); });
    });
    function failed(error) {
      button.disabled = false;
      button.textContent = S.aiAsk;
      note.className = 'small text-danger';
      note.textContent = error || S.aiError;
    }
    box.appendChild(button);
    box.appendChild(note);
    return box;
  }

  // The words the browser's own selection touches, or null.
  function selectedWords() {
    var selection = window.getSelection ? window.getSelection() : null;
    if (!selection || !selection.rangeCount || selection.isCollapsed) { return null; }
    var range = selection.getRangeAt(0);
    if (!els.text.contains(range.commonAncestorContainer)) { return null; }
    var from = -1;
    var to = -1;
    words().forEach(function (span, index) {
      var inside = document.createRange();
      inside.selectNodeContents(span);
      // Touching the edge of a word is not selecting it.
      if (range.compareBoundaryPoints(Range.END_TO_START, inside) < 0 &&
          range.compareBoundaryPoints(Range.START_TO_END, inside) > 0) {
        if (from < 0) { from = index; }
        to = index;
      }
    });
    return to > from ? { from: from, to: to } : null;
  }

  function watchSelection() {
    var timer = null;
    var pressed = false;
    function later(delay) {
      window.clearTimeout(timer);
      timer = window.setTimeout(function () {
        var found = pressed ? null : selectedWords();
        var last = state.selected;
        if (found && !(last && last.from === found.from && last.to === found.to)) {
          state.active = found.from;
          selectPhrase(found.from, found.to);
        }
      }, delay);
    }
    document.addEventListener('mousedown', function () { pressed = true; });
    document.addEventListener('mouseup', function () { pressed = false; later(10); });
    // Touch: the handles send no other event; wait until they rest.
    document.addEventListener('selectionchange', function () {
      if (!window.getSelection().isCollapsed) { loadChapter(); }
      later(600);
    });
  }

  // -- one word ------------------------------------------------------------------------------
  function select(index) {
    var list = words();
    if (!list.length) { return; }
    index = Math.max(0, Math.min(list.length - 1, index));
    state.active = index;
    // The browser's selection would bring the last passage back.
    if (state.selected && window.getSelection) { window.getSelection().removeAllRanges(); }
    state.selected = null;
    mark(0, 0);
    list.forEach(function (span) { span.classList.remove('is-active'); });
    var span = list[index];
    span.classList.add('is-active');
    if (isSheet()) {
      openSheet(span);
    } else if (span.scrollIntoView) {
      span.scrollIntoView({ block: 'nearest' });
    }
    if (picker) {
      picker(index, index);
      return;
    }
    var previous = index > 0 ? list[index - 1].textContent : '';
    var near = context(list, index);
    ask(config.wordUrl + '?w=' + encodeURIComponent(span.textContent) + '&prev=' + encodeURIComponent(previous) +
        '&before=' + encodeURIComponent(near.before) + '&after=' + encodeURIComponent(near.after),
        function (data) {
          show(data, index);
          if (foot) { els.body.appendChild(foot(index)); }
        });
  }

  function message(text, className) {
    els.empty.hidden = true;
    els.body.textContent = '';
    els.body.appendChild(el('p', className + ' mb-0', text));
  }

  // The server's answer, once for each address; only the last one asked for is shown.
  function ask(url, done) {
    var ticket = ++state.request;
    message(S.loading, 'text-muted');
    if (cache[url]) {
      done(cache[url]);
      return;
    }
    fetch(url, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) {
        if (!response.ok) { throw new Error(String(response.status)); }
        return response.json();
      })
      .then(function (data) {
        cache[url] = data;
        if (ticket === state.request) { done(data); }
      })
      .catch(function () {
        if (ticket === state.request) { message(S.error, 'text-danger'); }
      });
  }

  function heading(text) {
    var title = el('div', 'reader-panel-title', text);
    title.setAttribute('role', 'heading');
    title.setAttribute('aria-level', '2');
    return title;
  }

  // A word or a selection, with its "listen" button.
  function head(text, className) {
    var box = el('div', 'reader-panel-head');
    box.appendChild(el('span', className, text || '–'));
    if (text) {
      var listen = el('button', 'btn-speak btn-speak-sm', '🔊');
      listen.type = 'button';
      listen.setAttribute('data-say', text);
      if (config.speechLang) { listen.setAttribute('data-lang', config.speechLang); }
      listen.setAttribute('aria-label', S.listen + ': ' + text);
      listen.title = S.listen;
      box.appendChild(listen);
    }
    return box;
  }

  // Where an expression stands, when the words it was found in begin at *start*.
  function phrasePlace(phrase, start) {
    return { from: start + phrase.start, to: start + phrase.start + phrase.length - 1 };
  }

  function show(data, index) {
    var phrases = data.phrases || [];
    var here = { from: index, to: index };
    els.body.textContent = '';
    if (phrases.length) {
      // The expression first: it often means something its words do not.
      mark(index - data.focus + phrases[0].start, phrases[0].length);
      var box = el('div', 'reader-phrases');
      box.appendChild(heading(S.phrase));
      phrases.forEach(function (phrase) {
        box.appendChild(readingCard(phrase, phrasePlace(phrase, index - data.focus)));
      });
      els.body.appendChild(box);
    }
    els.body.appendChild(head(data.word, 'reader-panel-word'));
    if (data.transcription) {
      var sound = el('div', 'reader-panel-sound',
                     (data.transcription.certain ? '' : '≈ ') + '[' + data.transcription.ipa + ']' +
                     (data.transcription.cyrillic ? ' · ' + data.transcription.cyrillic : ''));
      if (!data.transcription.certain) { sound.title = S.approximate; }
      els.body.appendChild(sound);
    }

    if (!data.readings.length && !data.groups.length) {
      els.body.appendChild(el('p', 'text-muted mb-0', S.nothing));
      if (saving && data.word) { els.body.appendChild(ownBox(data, data.word, here)); }
      loginLink();
      return;
    }

    data.readings.forEach(function (reading) { els.body.appendChild(readingCard(reading, here)); });
    loginLink();
    if (!SYNONYMS) { return; }

    els.body.appendChild(heading(S.synonyms));
    if (!data.groups.length) {
      els.body.appendChild(el('p', 'text-muted small', S.noSynonyms));
      return;
    }
    data.groups.forEach(function (group) {
      var box = el('div', 'reader-group');
      // The thesaurus's note on the meaning ("anatomia"), and the word the
      // group belongs to when the click had several readings.
      var label = [];
      if (data.readings.length > 1) { label.push(group.lemma); }
      if (group.gloss) { label.push(group.gloss); }
      if (label.length) { box.appendChild(el('div', 'reader-group-label', label.join(' · '))); }
      var list = el('div', 'reader-chips');
      group.items.forEach(function (item) { list.appendChild(chip(item, data.word, index)); });
      box.appendChild(list);
      els.body.appendChild(box);
    });
  }

  // *place*: the words {from, to} of the text the card is about.
  function readingCard(reading, place) {
    var card = el('div', 'reader-reading');
    var title = el('div', 'reader-reading-title');
    title.appendChild(el('strong', null, reading.lemma));
    if (reading.part_of_speech) { title.appendChild(el('span', 'text-muted small', reading.part_of_speech)); }
    card.appendChild(title);
    if (reading.form) { card.appendChild(el('div', 'reader-reading-form', reading.form)); }
    if (reading.translation) { card.appendChild(el('div', 'reader-reading-translation', reading.translation)); }
    var links = el('div', 'reader-reading-links');
    if (reading.url) { links.appendChild(link(reading.url, S.dictionary)); }
    if (reading.conjugation_url) { links.appendChild(link(reading.conjugation_url, S.conjugation)); }
    if (reading.save_url) { links.appendChild(saveButton(reading, place)); }
    if (links.childNodes.length) { card.appendChild(links); }
    if (saving && !reading.save_url) {
      card.appendChild(ownBox(reading, reading.lemma, place, function () { return reading.translation; }));
    }
    return card;
  }

  function link(href, text) {
    var a = el('a', 'btn btn-sm btn-outline-secondary', text);
    a.href = href;
    return a;
  }

  // -- "My dictionary" -----------------------------------------------------------------------
  // What a word of the reader's own is saved with; null for a guest, who is
  // offered to log in (loginLink).
  var saving = config.saving && config.saving.url ? config.saving : null;
  var offered = null;      // the open form's translation: {item, field, text}

  function loginLink() {
    if (config.saving && config.saving.link) {
      var row = el('p', 'small mt-2 mb-0');
      var a = el('a', null, config.saving.linkText);
      a.href = config.saving.link;
      row.appendChild(a);
      els.body.appendChild(row);
    }
  }

  // Sends a form; an expired token is changed for the new one once.
  function send(url, values, again) {
    var body = new URLSearchParams();
    Object.keys(values).forEach(function (key) { body.append(key, values[key]); });
    body.append('csrf_token', saving ? saving.token : '');
    return fetch(url, { method: 'POST', body: body, credentials: 'same-origin',
                        headers: { 'X-Requested-With': 'fetch', Accept: 'application/json' } })
      .then(function (response) { return response.json(); })
      .then(function (answer) {
        if (answer.token && !again && saving) {
          saving.token = answer.token;
          return send(url, values, true);
        }
        return answer;
      });
  }

  function addButton(saved, pressed) {
    var button = el('button', 'btn btn-sm btn-outline-info', saved ? S.saved : S.save);
    button.type = 'button';
    button.disabled = !!saved;
    button.addEventListener('click', pressed);
    return button;
  }

  // A word of the dictionary, with its translation there.
  function saveButton(reading, place) {
    var button = addButton(reading.saved, function () {
      button.disabled = true;
      var values = { example: saving ? example(place.from, place.to) : '' };
      send(reading.save_url, Object.assign(values, reading.save_data))
        .then(function (answer) {
          if (!answer.ok) { throw new Error('not saved'); }
          button.textContent = S.saved;
          reading.saved = true;
        })
        .catch(function () {
          button.disabled = false;
          button.textContent = saving ? saving.strings.failed : S.error;
        });
    });
    return button;
  }

  // A passage without the quotation marks and commas at its edges.
  function tidy(text) {
    return text.replace(/^[\s"'«“„‘(\[—–-]+/, '').replace(/[\s"»”)\],;:—–-]+$/, '') || text;
  }

  // Anything else, with the reader's own translation: a button that opens a
  // form filled in with what the panel shows. *item* remembers it was saved;
  // *place* is where it stands in the text.
  function ownBox(item, term, place, translation) {
    var T = saving.strings;
    var box = el('div', 'reader-own');
    function closed() {
      box.textContent = '';
      offered = null;
      box.appendChild(addButton(item.saved, open));
    }
    function field(name, label, value, max) {
      var row = el('label', 'reader-own-field', label);
      var area = el('textarea', 'form-control');
      area.name = name;
      area.required = true;
      area.maxLength = max;
      area.rows = Math.max(1, Math.min(4, Math.ceil(value.length / 32)));
      area.value = value.slice(0, max);
      area.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          submit.click();
        }
      });
      row.appendChild(area);
      form.appendChild(row);
      return area;
    }
    var form;
    var submit;
    function open() {
      box.textContent = '';
      form = el('form', 'reader-own-form');
      submit = el('button', 'btn btn-sm btn-info', T.add);
      submit.type = 'submit';
      var words = field('term', T.term, term, saving.maxTerm);
      if (config.speechLang) { words.lang = config.speechLang; }
      var meaning = field('translation', T.translation, (translation && translation()) || '', saving.maxTranslation);
      offered = { item: item, field: meaning, text: meaning.value };
      var status = el('p', 'small text-danger mb-0 mt-2');
      status.setAttribute('role', 'status');
      form.appendChild(status);
      var row = el('div', 'reader-reading-links');
      row.appendChild(submit);
      var cancel = el('button', 'btn btn-sm btn-outline-secondary', T.cancel);
      cancel.type = 'button';
      cancel.addEventListener('click', closed);
      row.appendChild(cancel);
      form.appendChild(row);
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        submit.disabled = true;
        status.textContent = '';
        send(saving.url, { term: words.value, translation: meaning.value,
                           example: example(place.from, place.to) })
          .then(function (answer) {
            if (answer.ok && answer.added) {
              item.saved = true;
              closed();
              return;
            }
            // Already there: what was written now is not saved, and stays here.
            submit.disabled = false;
            status.textContent = answer.error || T.failed;
          })
          .catch(function () {
            submit.disabled = false;
            status.textContent = T.failed;
          });
      });
      box.appendChild(form);
      (meaning.value ? submit : meaning).focus();     // no keyboard over a form already filled in
    }
    closed();
    return box;
  }

  // A better translation of *item* has come: into its open form too, unless
  // the reader has already written there.
  function offerTranslation(item, text) {
    if (offered && offered.item === item && offered.field.value === offered.text) {
      offered.field.value = offered.text = text.slice(0, saving.maxTranslation);
    }
  }

  function chip(item, core, index) {
    if (READ_ONLY) {
      // The text is the author's: show the synonyms, don't swap them in.
      var tag = el('span', 'reader-chip is-static');
      tag.appendChild(el('span', 'reader-chip-text', item.text));
      if (item.register) { tag.appendChild(el('span', 'reader-chip-register', item.register)); }
      if (item.translation) { tag.appendChild(el('span', 'reader-chip-translation', item.translation)); }
      return tag;
    }
    var button = el('button', 'reader-chip');
    button.type = 'button';
    button.appendChild(el('span', 'reader-chip-text', item.text));
    if (item.register) { button.appendChild(el('span', 'reader-chip-register', item.register)); }
    if (item.translation) { button.appendChild(el('span', 'reader-chip-translation', item.translation)); }
    button.title = S.replace.replace('{text}', item.text);
    button.setAttribute('aria-label', button.title);

    // Hover or focus: see it in the sentence first.
    function preview(on) {
      var span = words()[index];
      if (!span) { return; }
      var chunk = chunks(current()).filter(function (c) { return !/^\s+$/.test(c); })[index];
      span.textContent = on ? replaceIn(chunk, core, item.text) : chunk;
      span.classList.toggle('is-preview', on);
    }
    button.addEventListener('mouseenter', function () { preview(true); });
    button.addEventListener('mouseleave', function () { preview(false); });
    button.addEventListener('focus', function () { preview(true); });
    button.addEventListener('blur', function () { preview(false); });
    button.addEventListener('click', function () { replace(index, core, item.text); });
    return button;
  }

  function replace(index, core, replacement) {
    var parts = chunks(current());
    var seen = -1;
    var before = null;
    for (var i = 0; i < parts.length; i++) {
      if (/^\s+$/.test(parts[i])) { continue; }
      seen += 1;
      if (seen === index) {
        before = parts[i];
        parts[i] = replaceIn(parts[i], core, replacement);
        break;
      }
    }
    if (before === null) { return; }
    state.history.push({ text: parts.join(''), from: before, to: parts[i] });
    save();
    render();
    select(index);
  }

  // -- read mode: wrap the words already on the page --------------------------------------
  function wrapWords() {
    var index = 0;
    els.text.querySelectorAll('[data-words]').forEach(function (node) {
      var text = node.textContent;
      node.textContent = '';
      chunks(text).forEach(function (chunk) {
        if (/^\s+$/.test(chunk)) {
          node.appendChild(document.createTextNode(chunk));
          return;
        }
        var span = el('span', 'reader-word', chunk);
        span.setAttribute('data-i', String(index));
        node.appendChild(span);
        index += 1;
      });
    });
  }

  // -- controls --------------------------------------------------------------------------------
  function wireTextControls() {
  els.start.addEventListener('click', function () { start(els.source.value); });
  els.example.addEventListener('click', function () {
    els.source.value = config.example;
    start(config.example);
  });
  els.edit.addEventListener('click', function () {
    els.source.value = current().slice(0, MAX);
    els.view.hidden = true;
    els.input.hidden = false;
    showEmpty();
    els.source.focus();
  });
  els.undo.addEventListener('click', function () {
    if (state.history.length < 2) { return; }
    state.history.pop();
    save();
    render();
    if (state.active >= 0) { select(state.active); }
  });
  els.copy.addEventListener('click', function () {
    var text = current();
    var done = function () {
      var old = els.copy.textContent;
      els.copy.textContent = S.copied;
      setTimeout(function () { els.copy.textContent = old; }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {});
    }
  });
  }

  if (READ_ONLY) {
    wrapWords();
    // Pages that put Catalan text on the page later (the translator) wrap it again.
    window.LearnCatalanReader = {
      rewrap: function () {
        state.active = -1;
        wrapWords();
        showEmpty();
      },
      // For book-notes.js: the words, their marking, and the panel to write in.
      words: words,
      mark: mark,
      sentence: sentence,
      open: openSheet,
      panel: function () {
        state.request += 1;   // a word still being looked up is not shown
        els.empty.hidden = true;
        els.body.textContent = '';
        return els.body;
      },
      // For reading-progress.js: what stands under the card of a word.
      foot: function (made) { foot = made; },
      pick: function (taken) {
        picker = taken;
        state.request += 1;
        showEmpty();
      }
    };
  } else {
    wireTextControls();
    wirePdf();
  }

  if (config.phraseUrl) { watchSelection(); }

  // Shift and an arrow: the selection grows or shrinks by a word at its far end.
  function extend(step, count) {
    if (state.active < 0) { select(0); }
    var last = state.selected;
    var end = last ? (last.from < state.active ? last.from : last.to) : state.active;
    end = Math.max(0, Math.min(count - 1, end + step));
    if (end === state.active) {
      select(end);
    } else {
      selectPhrase(Math.min(end, state.active), Math.max(end, state.active));
    }
  }

  els.text.addEventListener('click', function (event) {
    var span = event.target.closest ? event.target.closest('.reader-word') : null;
    if (span) { select(parseInt(span.getAttribute('data-i'), 10)); }
  });
  els.text.addEventListener('keydown', function (event) {
    var count = words().length;
    if (!count) { return; }
    if (event.shiftKey && config.phraseUrl && (event.key === 'ArrowRight' || event.key === 'ArrowLeft')) {
      event.preventDefault();
      extend(event.key === 'ArrowRight' ? 1 : -1, count);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      select(state.active < 0 ? 0 : state.active + 1);
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      select(state.active < 0 ? 0 : state.active - 1);
    } else if (event.key === 'Enter' && state.active >= 0) {
      event.preventDefault();
      var first = els.body.querySelector('.reader-chip, textarea');
      if (first) { first.focus(); }
    }
  });
  els.body.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      closeSheet();
      els.text.focus();
    }
  });
  if (els.close) {
    els.close.addEventListener('click', function () {
      closeSheet();
      els.text.focus({ preventScroll: true });
    });
  }
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && els.panel && els.panel.classList.contains('is-open')) { closeSheet(); }
  });

  // A text from an earlier visit comes back where it was left.
  var saved = READ_ONLY ? null : load();
  if (saved) {
    state.history = saved.history;
    if (saved.pdf) {
      usePdf(saved.pdf);
      turnTo(pdf.at);
    }
    els.input.hidden = true;
    els.view.hidden = false;
    render();
  }
})();
