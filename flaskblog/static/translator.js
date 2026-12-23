/* /translator: Catalan <-> Ukrainian, English, French (flaskblog/translator).
 *
 * Every sentence is asked for twice at once: the server knows the ones people
 * have translated, the set phrases and the dictionary; the neural model
 * (translator-model.js) translates the others here, in the browser. Until the
 * model is there, or where it cannot run, the server gives them word by word.
 *
 * The Catalan side (the text or its translation) is put in #reader-text,
 * where reader.js makes every word clickable. A sentence nobody has
 * translated can be corrected; the correction goes to the translation memory.
 * Everything goes on the page with textContent, never as HTML. The last
 * translations stay in this browser (localStorage).
 */
(function () {
  'use strict';

  var configNode = document.getElementById('translator-config');
  if (!configNode) { return; }
  var config = JSON.parse(configNode.textContent);
  var S = config.strings;
  var STORE = 'learn-catalan:translator:v1';
  var HISTORY = 20;

  var els = {
    form: document.getElementById('translator-form'),
    source: document.getElementById('translator-source'),
    target: document.getElementById('translator-target'),
    swap: document.getElementById('translator-swap'),
    text: document.getElementById('translator-text'),
    count: document.getElementById('translator-count'),
    say: document.getElementById('translator-say'),
    result: document.getElementById('translator-result'),
    sentences: document.getElementById('translator-sentences'),
    catalan: document.getElementById('reader-text'),
    copy: document.getElementById('translator-copy'),
    sayResult: document.getElementById('translator-say-result'),
    model: document.getElementById('translator-model'),
    historyBox: document.getElementById('translator-history-box'),
    history: document.getElementById('translator-history'),
    historyClear: document.getElementById('translator-history-clear')
  };
  var last = null;
  var current = 0;       // the translation being shown: older ones stop
  var failed = {};       // pair -> its model could not be loaded
  var model = window.LangWaveModel(Object.assign({ onProgress: showProgress }, config.model));

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = text; }
    return node;
  }

  // -- languages: one side is always Catalan ------------------------------------------------
  function fixPair(changed) {
    var source = els.source.value;
    var target = els.target.value;
    if (source === target || (source !== 'ca' && target !== 'ca')) {
      if (changed === els.source) {
        els.target.value = source === 'ca' ? (last && last.other) || 'en' : 'ca';
      } else {
        els.source.value = target === 'ca' ? (last && last.other) || 'en' : 'ca';
      }
    }
    updateSay();
    prepare();
  }

  function updateSay() {
    var catalan = els.source.value === 'ca';
    els.say.hidden = !catalan || !els.text.value.trim();
    els.say.setAttribute('data-say', catalan ? els.text.value : '');
    els.count.textContent = els.text.value.length + ' / ' + config.max;
  }

  els.source.addEventListener('change', function () { fixPair(els.source); });
  els.target.addEventListener('change', function () { fixPair(els.target); });
  els.text.addEventListener('input', updateSay);
  els.swap.addEventListener('click', function () {
    var source = els.source.value;
    els.source.value = els.target.value;
    els.target.value = source;
    if (last && last.translation) { els.text.value = last.translation; }
    updateSay();
    prepare();
  });

  // -- the model ----------------------------------------------------------------------------------
  function pair() { return els.source.value + '-' + els.target.value; }

  function megabytes(name) { return Math.round(model.bytes(name) / 1e6); }

  function box(name, text, button, act) {
    els.model.textContent = '';
    els.model.hidden = false;
    els.model.setAttribute('data-pair', name);
    els.model.appendChild(el('p', 'mb-2', text));
    if (button) {
      var node = el('button', 'btn btn-sm btn-info', button);
      node.type = 'button';
      node.addEventListener('click', act);
      els.model.appendChild(node);
    }
  }

  function showProgress(name, progress) {
    if (name !== pair() || els.model.hidden) { return; }
    var bar = els.model.querySelector('progress');
    if (!bar) {
      box(name, S.modelLoading.replace('{size}', megabytes(name)));
      bar = el('progress', 'translator-progress');
      bar.setAttribute('aria-label', S.modelLoading.replace('{size}', megabytes(name)));
      els.model.appendChild(bar);
    }
    bar.max = progress.total;
    bar.value = progress.loaded;
  }

  function startModel(name) {
    delete failed[name];
    if (els.model.getAttribute('data-pair') !== name || !els.model.querySelector('progress')) {
      els.model.textContent = '';
      els.model.hidden = false;
      showProgress(name, { loaded: 0, total: model.bytes(name) });
    }
    return model.load(name).then(function () {
      if (name === pair()) { els.model.hidden = true; }
    }, function (error) {
      failed[name] = true;
      if (name === pair()) {
        box(name, S.modelFailed, S.modelRetry, function () { startModel(name).then(again, function () {}); });
      }
      throw error;
    });
  }

  // The text on the page once more, with the model that has just come.
  function again() {
    if (last && last.source + '-' + last.target === pair()) { translateHere(last, current); }
  }

  function offer(name) {
    box(name, S.modelOffer.replace('{size}', megabytes(name)), S.modelStart, function () {
      startModel(name).then(again, function () {});
    });
  }

  // For the pair just chosen: a model already downloaded is made ready
  // before it is needed; where it is better to ask first, the offer is shown.
  function prepare() {
    var name = pair();
    els.model.hidden = true;
    if (!model.supported || failed[name] || model.ready(name)) { return; }
    model.kept(name).then(function (kept) {
      if (name !== pair() || model.ready(name)) { return; }
      if (kept && !model.crashed) {
        model.load(name).catch(function () { failed[name] = true; });
      } else if (model.shy) {
        offer(name);
      }
    });
  }

  // -- translating -------------------------------------------------------------------------------
  els.form.addEventListener('submit', function (event) {
    event.preventDefault();
    run(els.text.value, els.source.value, els.target.value, true);
  });
  els.text.addEventListener('keydown', function (event) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      run(els.text.value, els.source.value, els.target.value, true);
    }
  });

  // What the server knows about these sentences; *words*: the rest word by word.
  function ask(sentences, data, words) {
    return fetch(config.runUrl, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ text: sentences.join('\n'), sentences: sentences, source: data.source,
                             target: data.target, words: words })
    }).then(function (response) {
      if (!response.ok) { throw new Error(String(response.status)); }
      return response.json();
    }).then(function (found) { return found.sentences; });
  }

  // -- set phrases: engine.py's normalise, _set_phrases and _dressed, for an answer at once ------
  var phrases = null;

  function phraseKey(text) {
    return text.normalize('NFC').toLowerCase().replace(/’/g, "'").replace(/[^\p{L}\p{N}_\s'·-]/gu, ' ')
      .trim().replace(/\s+/g, ' ');
  }

  function phraseBook(source, target) {
    var name = source + '-' + target;
    phrases = phrases || {};
    if (!phrases[name]) {
      phrases[name] = new Map();
      config.phrases.forEach(function (row) {
        row[source].forEach(function (wording) {
          var key = phraseKey(wording);
          if (!phrases[name].has(key)) { phrases[name].set(key, row[target][0]); }
        });
      });
    }
    return phrases[name];
  }

  function setPhrase(sentence, source, target) {
    var text = phraseBook(source, target).get(phraseKey(sentence));
    if (!text) { return null; }
    var ending = /\s*([.!?…]*)\s*$/.exec(sentence)[1];
    if (target === 'fr' && /^[!?]/.test(ending)) { ending = '\u00a0' + ending; }
    var first = sentence.replace(/^[«"(¡¿ ]+/, '').charAt(0);
    if (/\p{Lu}/u.test(first)) {
      text = text.charAt(0).toUpperCase() + text.slice(1);
    } else if (/\p{Ll}/u.test(first) && !/^I\b/.test(text)) {
      text = text.charAt(0).toLowerCase() + text.slice(1);
    }
    return { source: sentence, target: text + ending, method: 'memory', origin: 'phrases' };
  }

  function run(text, source, target, remember) {
    text = (text || '').trim();
    if (!text) {
      els.text.focus();
      return;
    }
    var name = source + '-' + target;
    var job = ++current;
    var parts = window.LangWaveModel.sentences(text);
    var data = {
      text: text,
      remember: remember,
      source: source,
      target: target,
      other: source === 'ca' ? target : source,
      breaks: parts.breaks,
      sentences: parts.map(function (part) {
        return setPhrase(part, source, target) || { source: part, target: '', method: null };
      })
    };
    last = data;
    els.result.hidden = false;
    show(data);
    finish(data);          // nothing but set phrases: done

    var usable = model.supported && !failed[name];
    var here = usable && model.ready(name);
    if (usable && !here) {
      model.kept(name).then(function (kept) {
        if (job !== current) { return; }
        if (kept ? !model.crashed : !model.shy) {
          startModel(name).then(function () { translateHere(data, job); }, function () {});
        } else {
          offer(name);
        }
      });
    }
    server(data, job, !here);
    if (here) { translateHere(data, job); }
  }

  function server(data, job, words) {
    return ask(data.sentences.map(function (s) { return s.source; }), data, words).then(function (found) {
      if (job !== current) { return; }
      found.forEach(function (sentence, index) {
        var mine = data.sentences[index];
        if (mine.method === 'model' && sentence.method !== 'memory' && sentence.method !== 'dictionary') {
          mine.similar = sentence.similar;
        } else if (sentence.method || !mine.method) {
          data.sentences[index] = sentence;
        }
        redraw(data, index);
      });
      finish(data);
    }).catch(function (error) {
      // With the model at work the page can do without the server.
      if (job !== current || !words || data.sentences.every(function (s) { return s.method; })) { return; }
      els.sentences.textContent = '';
      els.sentences.appendChild(el('p', 'text-danger mb-0', error.message === '429' ? S.tooMany : S.error));
    });
  }

  // The sentences nobody has translated, one after another, each shown at once.
  function translateHere(data, job) {
    var name = data.source + '-' + data.target;
    var index = -1;
    function next() {
      index += 1;
      if (job !== current) { return null; }
      if (index >= data.sentences.length) {
        finish(data);
        return null;
      }
      var sentence = data.sentences[index];
      if (sentence.method === 'memory' || sentence.method === 'dictionary') { return next(); }
      return model.translate(name, sentence.source).then(function (text) {
        var now = data.sentences[index];
        if (job !== current || now.method === 'memory' || now.method === 'dictionary') { return next(); }
        data.sentences[index] = { source: now.source, target: text, method: 'model', similar: now.similar };
        redraw(data, index);
        return next();
      });
    }
    return Promise.resolve(next()).catch(function () {
      failed[name] = true;
      return job === current ? server(data, job, true) : null;
    });
  }

  function redraw(data, index) {
    if (els.sentences.children.length !== data.sentences.length) {
      show(data);          // the message of a failed request stood there
      return;
    }
    els.sentences.replaceChild(sentenceCard(data.sentences[index], data), els.sentences.children[index]);
  }

  function translationOf(data) {
    return data.sentences.map(function (s, index) {
      return s.target + (data.breaks[index] ? '\n' : ' ');
    }).join('').trim();
  }

  function show(data) {
    els.sentences.textContent = '';
    data.sentences.forEach(function (sentence) { els.sentences.appendChild(sentenceCard(sentence, data)); });
    els.catalan.hidden = true;
    els.sayResult.hidden = true;
  }

  // What needs the whole translation: the Catalan side, clickable word by
  // word, and the buttons.
  function finish(data) {
    if (!data.sentences.every(function (s) { return s.method; })) { return; }
    data.translation = translationOf(data);
    var lines = data.sentences.map(function (s) { return data.source === 'ca' ? s.source : s.target; });
    els.catalan.textContent = '';
    lines.forEach(function (line) {
      var p = el('p', 'translator-catalan-line');
      p.setAttribute('data-words', '');
      p.textContent = line;
      els.catalan.appendChild(p);
    });
    els.catalan.hidden = false;
    if (window.LearnCatalanReader) { window.LearnCatalanReader.rewrap(); }

    var targetCatalan = data.target === 'ca';
    els.sayResult.hidden = !targetCatalan;
    els.sayResult.setAttribute('data-say', targetCatalan ? data.translation : '');
    if (data.remember) { remember_(data.text, data); }
  }

  function badge(sentence) {
    if (!sentence.method) { return null; }
    if (sentence.method === 'memory') {
      return el('span', 'translator-badge is-memory', sentence.origin === 'phrases' ? S.phrases : S.memory);
    }
    if (sentence.method === 'dictionary') { return el('span', 'translator-badge is-memory', S.dictionary); }
    if (sentence.method === 'model') { return el('span', 'translator-badge is-model', S.model); }
    return el('span', 'translator-badge is-words', S.words);
  }

  // Word by word: unknown words marked, each gloss with its dictionary meaning.
  function glossLine(sentence, data, className) {
    var line = el('div', className);
    line.setAttribute('lang', data.target);
    sentence.tokens.forEach(function (token, index) {
      if (token.gloss === '') { return; }
      if (index > 0 && line.childNodes.length && !token.punct) { line.appendChild(document.createTextNode(' ')); }
      var text = token.gloss !== null && token.gloss !== undefined ? token.gloss : token.text;
      var piece;
      if (token.url) {
        piece = el('a', 'translator-gloss', text);
        piece.href = token.url;
      } else {
        piece = el('span', 'translator-gloss', text);
      }
      if (token.gloss === null || token.gloss === undefined) {
        piece.classList.add('is-unknown');
        piece.title = S.unknown;
      } else if (token.full || token.form) {
        piece.title = [token.lemma, token.form, token.full].filter(Boolean).join(' · ');
      }
      if (token.guess) { piece.classList.add('is-guess'); }
      line.appendChild(piece);
    });
    // Capital letter as the sentence has it.
    var first = line.firstChild;
    if (first && sentence.target) {
      first.textContent = sentence.target.charAt(0) + first.textContent.slice(1);
    }
    return line;
  }

  // Under the model's translation: how the sentence is made, on request.
  function wordsButton(sentence, data) {
    var button = el('button', 'btn btn-link btn-sm p-0 me-3', S.wordsShow);
    button.type = 'button';
    button.addEventListener('click', function () {
      button.disabled = true;
      ask([sentence.source], data, true).then(function (found) {
        if (!found[0] || !found[0].tokens) { return; }
        var line = glossLine(found[0], data, 'translator-words');
        line.setAttribute('aria-label', S.words);
        button.parentNode.parentNode.insertBefore(line, button.parentNode);
        button.remove();
      }).catch(function () { button.disabled = false; });
    });
    return button;
  }

  function sentenceCard(sentence, data) {
    var card = el('div', 'translator-sentence');
    var head = el('div', 'translator-sentence-head');
    head.appendChild(el('span', 'translator-source-text', sentence.source));
    var mark = badge(sentence);
    if (mark) { head.appendChild(mark); }
    card.appendChild(head);

    if (sentence.tokens) {
      card.appendChild(glossLine(sentence, data, 'translator-target-text'));
    } else {
      var line = el('div', 'translator-target-text', sentence.method ? null : '…');
      line.setAttribute('lang', data.target);
      if (sentence.url) {
        var word = el('a', 'translator-gloss', sentence.target);
        word.href = sentence.url;
        line.appendChild(word);
      } else if (sentence.method) {
        line.textContent = sentence.target;
      }
      card.appendChild(line);
    }

    if (sentence.similar) {
      var similar = el('div', 'translator-similar');
      similar.appendChild(el('span', 'text-muted', S.similar + ' '));
      similar.appendChild(el('span', null, sentence.similar.source));
      similar.appendChild(document.createTextNode(' → '));
      similar.appendChild(el('em', null, sentence.similar.target));
      card.appendChild(similar);
    }
    if (sentence.method && sentence.origin !== 'people') {
      var actions = improveBox(sentence, data);
      if (sentence.method === 'model') { actions.insertBefore(wordsButton(sentence, data), actions.firstChild); }
      card.appendChild(actions);
    }
    return card;
  }

  function improveBox(sentence, data) {
    var box = el('div', 'translator-improve');
    var open = el('button', 'btn btn-link btn-sm p-0', S.improve);
    open.type = 'button';
    box.appendChild(open);
    open.addEventListener('click', function () {
      if (!config.loggedIn) {
        box.textContent = '';
        var login = el('a', null, S.login);
        login.href = config.loginUrl;
        box.appendChild(login);
        return;
      }
      open.hidden = true;
      var input = el('textarea', 'form-control form-control-sm mb-2');
      input.rows = 2;
      input.maxLength = 1000;
      input.value = sentence.target;
      input.setAttribute('lang', data.target);
      var send = el('button', 'btn btn-sm btn-info me-2', S.send);
      send.type = 'button';
      var cancel = el('button', 'btn btn-sm btn-outline-secondary', S.cancel);
      cancel.type = 'button';
      box.appendChild(input);
      box.appendChild(send);
      box.appendChild(cancel);
      input.focus();
      cancel.addEventListener('click', function () {
        box.replaceWith(improveBox(sentence, data));
      });
      send.addEventListener('click', function () {
        var text = input.value.trim();
        if (!text) { return; }
        var body = new URLSearchParams();
        var token = document.getElementById('csrf_token');
        if (token) { body.append('csrf_token', token.value); }
        body.append('source', data.source);
        body.append('target', data.target);
        body.append('source_text', sentence.source);
        body.append('target_text', text);
        send.disabled = true;
        fetch(config.suggestUrl, { method: 'POST', body: body, credentials: 'same-origin' })
          .then(function (response) {
            if (!response.ok) { throw new Error(String(response.status)); }
            return response.json();
          })
          .then(function (result) {
            box.textContent = '';
            box.appendChild(el('span', 'text-success small', result.status === 'approved' ? S.saved : S.thanks));
          })
          .catch(function () { send.disabled = false; });
      });
    });
    return box;
  }

  els.copy.addEventListener('click', function () {
    if (!last || !last.translation || !navigator.clipboard) { return; }
    navigator.clipboard.writeText(last.translation).then(function () {
      var old = els.copy.textContent;
      els.copy.textContent = S.copied;
      setTimeout(function () { els.copy.textContent = old; }, 1500);
    }, function () {});
  });

  // -- history (this browser only) -----------------------------------------------------------
  function loadHistory() {
    try {
      var data = JSON.parse(window.localStorage.getItem(STORE) || '[]');
      return Array.isArray(data) ? data : [];
    } catch (e) {
      return [];
    }
  }

  function saveHistory(items) {
    try {
      window.localStorage.setItem(STORE, JSON.stringify(items.slice(0, HISTORY)));
    } catch (e) { /* private window: no history */ }
  }

  function remember_(text, data) {
    var items = loadHistory().filter(function (item) {
      return !(item.text === text && item.source === data.source && item.target === data.target);
    });
    items.unshift({ text: text, source: data.source, target: data.target, translation: translationOf(data) });
    saveHistory(items);
    renderHistory();
  }

  function renderHistory() {
    var items = loadHistory();
    els.history.textContent = '';
    els.historyBox.hidden = !items.length;
    items.forEach(function (item) {
      var li = el('li');
      var button = el('button', 'translator-history-item');
      button.type = 'button';
      button.appendChild(el('span', 'translator-history-langs', item.source + ' → ' + item.target));
      button.appendChild(el('span', 'translator-history-text', item.text));
      button.appendChild(el('span', 'translator-history-result', item.translation));
      button.addEventListener('click', function () {
        els.source.value = item.source;
        els.target.value = item.target;
        els.text.value = item.text;
        updateSay();
        prepare();
        run(item.text, item.source, item.target, false);
      });
      li.appendChild(button);
      els.history.appendChild(li);
    });
  }

  els.historyClear.addEventListener('click', function () {
    saveHistory([]);
    renderHistory();
  });

  renderHistory();
  updateSay();
  prepare();
})();
