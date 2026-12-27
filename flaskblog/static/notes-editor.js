/* "My notes": the note is written in Jodit (static/vendor/jodit-4.22.3),
 * with tables, text colours, highlights, headings and lists. The server
 * cleans what it gets (flaskblog/notes/rich.py), so the editor only offers
 * the colours and the tags the server keeps, and what is pasted is brought
 * to them at once. The note saves itself a moment after a change, and on
 * the button or Ctrl+S. Without JavaScript the field stays a plain text box
 * holding the HTML, and the form is sent as any other.
 */
(function () {
  'use strict';

  var configNode = document.getElementById('notes-editor-config');
  var field = document.getElementById('note-body');
  if (!configNode || !field || !window.Jodit) { return; }
  var config = JSON.parse(configNode.textContent);
  var words = config.words;
  var form = field.form;
  var Jodit = window.Jodit;
  var root = document.documentElement;
  var each = function (list, what) { Array.prototype.forEach.call(list, what); };

  // -- what is pasted ---------------------------------------------------------
  // Word, a page or another editor bring their own fonts, sizes, black ink
  // and tables without lines: only what a note holds is kept (the same rules
  // as rich.py, which has the last word when the note is saved).

  var pen = document.createElement('canvas').getContext('2d');

  // [r, g, b] of a CSS colour, or null for none and for the page's own black or white.
  function ink(value) {
    if (!value) { return null; }
    pen.fillStyle = '#000';
    pen.fillStyle = value;
    if (pen.fillStyle.charAt(0) !== '#') { return null; }  // see-through
    var rgb = [1, 3, 5].map(function (at) { return parseInt(pen.fillStyle.substr(at, 2), 16); });
    return Math.max.apply(null, rgb) < 70 || Math.min.apply(null, rgb) > 225 ? null : rgb;
  }

  function nearest(value, palette) {
    var rgb = ink(value);
    if (!rgb) { return ''; }
    var far = function (colour) {
      return [1, 3, 5].reduce(function (sum, at, i) {
        return sum + Math.pow(parseInt(colour.substr(at, 2), 16) - rgb[i], 2);
      }, 0);
    };
    return palette.reduce(function (best, colour) { return far(colour) < far(best) ? colour : best; });
  }

  function wrap(node, tag) {
    var inner = node.ownerDocument.createElement(tag);
    while (node.firstChild) { inner.appendChild(node.firstChild); }
    node.appendChild(inner);
  }

  function unwrap(node) {
    while (node.firstChild) { node.parentNode.insertBefore(node.firstChild, node); }
    node.remove();
  }

  function tidy(html) {
    var page = new DOMParser().parseFromString(html, 'text/html');
    each(page.querySelectorAll('style, script, meta, link, title, xml'), function (node) { node.remove(); });
    each(page.body.querySelectorAll('*'), function (node) {
      var tag = node.nodeName.toLowerCase(), css = node.style || {}, cell = tag === 'td' || tag === 'th';
      var weight = css.fontWeight, line = css.textDecorationLine || css.textDecoration || '';
      var kept = {
        'color': nearest(css.color || (tag === 'font' && node.getAttribute('color')), config.colours),
        'background-color': nearest(css.backgroundColor || (cell && node.getAttribute('bgcolor')), config.highlights),
        'text-align': /^(left|center|right|justify)$/.test(css.textAlign) ? css.textAlign : '',
        'vertical-align': cell && /^(top|middle|bottom)$/.test(css.verticalAlign) ? css.verticalAlign : '',
        'width': (cell || tag === 'table') && /^[\d.]+(%|px)$/.test(css.width) ? css.width : ''
      };
      var known = config.tags.indexOf(tag) !== -1;
      if ((tag === 'b' || tag === 'strong') && /^(normal|400)$/.test(weight)) { known = false; }
      if (tag === 'span' || tag === 'font') {
        if (weight === 'bold' || weight >= 600) { wrap(node, 'strong'); }
        if (css.fontStyle === 'italic') { wrap(node, 'em'); }
        if (/underline/.test(line)) { wrap(node, 'u'); }
        if (/line-through/.test(line)) { wrap(node, 's'); }
        known = tag === 'span';
      }
      if (!known) {
        if (kept.color && node.firstChild) {
          wrap(node, 'span');
          node.firstChild.style.color = kept.color;
        }
        unwrap(node);
        return;
      }
      each(Array.prototype.slice.call(node.attributes), function (attribute) {
        if (!/^(colspan|rowspan|start)$/.test(attribute.name)) { node.removeAttribute(attribute.name); }
      });
      Object.keys(kept).forEach(function (name) { if (kept[name]) { node.style.setProperty(name, kept[name]); } });
    });
    return page.body.innerHTML.replace(/<!--[\s\S]*?-->/g, '');
  }

  // -- the tools ----------------------------------------------------------------

  var table = function () { return editor.getInstance('Table', editor.o); };

  // A colour for the text selected or, with only the caret in a table, for the cells.
  function paint(property, colour) {
    var selection = window.getSelection();
    var cells = selection.rangeCount && !selection.isCollapsed ? [] : kept;
    if (cells.length) {
      cells.forEach(function (cell) {
        each([cell].concat(Array.prototype.slice.call(cell.querySelectorAll('[style]'))), function (node) {
          node.style.setProperty(property, node === cell ? colour : '');
          if (!node.getAttribute('style')) { node.removeAttribute('style'); }
        });
      });
      editor.synchronizeValues();
    } else {
      editor.execCommand(property === 'color' ? 'forecolor' : 'background', false, colour);
    }
  }

  function palette(property, colours, name) {
    return {
      icon: property === 'color' ? 'note-colour' : 'note-highlight',
      tooltip: name,
      popup: function (jodit, current, close) {
        var box = document.createElement('div');
        box.className = 'note-palette';
        colours.concat('').forEach(function (colour) {
          var button = document.createElement('button');
          button.type = 'button';
          button.title = colour ? name : words.none;
          button.setAttribute('aria-label', button.title + (colour ? ' ' + colour : ''));
          button.style.backgroundColor = colour;
          if (!colour) { button.className = 'note-no-colour'; }
          button.addEventListener('mousedown', function (event) { event.preventDefault(); });
          button.addEventListener('click', function () {
            paint(property, colour);
            close();
          });
          box.appendChild(button);
        });
        return box;
      }
    };
  }

  function icon(drawing) {
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + drawing + '</svg>';
  }
  Jodit.modules.Icon.set('note-colour', icon('<path d="m6 16 6-13 6 13M8 12h8"/><path stroke="#e53935" stroke-width="3" d="M5 21h14"/>'));
  Jodit.modules.Icon.set('note-highlight', icon('<path d="m9 11-5 5v3h5l2-2M22 7l-8.5 8.5L9 11l8.5-8.5z"/><path stroke="#f9c80e" stroke-width="3" d="M14 21h8"/>'));

  // On a phone the tools are one row to slide along: the most needed first.
  var small = window.matchMedia('(max-width: 575.98px)').matches;
  var i18n = {};
  i18n[config.language] = config.strings;

  var editor = Jodit.make(field, {
    language: config.language,
    i18n: i18n,
    height: 'auto',
    minHeight: 360,
    toolbar: '#note-tools',
    toolbarAdaptive: false,
    toolbarSticky: false,  // the bar around it is (notes-editor.css)
    toolbarInlineDisableFor: ['cells', 'table'],  // the table's row of tools instead
    allowResizeTags: new Set(),
    table: {selectionCellStyle: 'box-shadow: inset 0 0 0 2px #3390ec !important;'},
    statusbar: false,
    askBeforePasteHTML: false,
    askBeforePasteFromWord: false,
    defaultActionOnPaste: 'insert_as_html',
    defaultActionOnPasteFromWord: 'insert_as_html',
    showCharsCounter: false,
    showWordsCounter: false,
    showXPathInStatusbar: false,
    spellcheck: true,
    placeholder: config.placeholder,
    buttons: small ?
      ['paragraph', 'bold', 'colour', 'highlight', 'ul', 'table', 'undo', '|', 'redo', 'ol', 'italic', 'underline',
       'strikethrough', 'align', 'eraser'] :
      ['undo', 'redo', '|', 'paragraph', 'bold', 'italic', 'underline', 'strikethrough', '|', 'colour', 'highlight',
       '|', 'ul', 'ol', 'table', '|', 'align', 'eraser'],
    controls: {
      paragraph: {
        list: Jodit.atom({p: 'Normal', h2: 'Heading 2', h3: 'Heading 3', blockquote: 'Quote'})
      },
      colour: palette('color', config.colours, words.colour),
      highlight: palette('background-color', config.highlights, words.highlight),
      table: {data: {cols: 6, rows: 6, classList: {}}},
      // Plain lists: the server keeps no list styles (a, i, circles).
      ul: {list: null},
      ol: {list: null}
    },
    disablePlugins: ['about', 'ai-assistant', 'file', 'image', 'image-processor',
                     'image-properties', 'media', 'video', 'iframe', 'print', 'preview',
                     'source', 'speech-recognize', 'spellcheck', 'xpath', 'powered-by-jodit',
                     'drag-and-drop', 'drag-and-drop-element', 'stat', 'class-span',
                     'font', 'line-height', 'copy-format'],
    link: {processVideoLink: false},
    uploader: {insertImageAsBase64URI: false},
    beautifyHTML: false,
    cleanHTML: {fillEmptyParagraph: false},
    events: {
      beforePasteInsert: function (html) {
        return typeof html === 'string' && /<[a-z!]/i.test(html) ? tidy(html) : undefined;
      }
    }
  });

  // Jodit's dark theme follows the site's, which can be switched on the page.
  function theme() {
    editor.container.classList.toggle('jodit_theme_dark', root.getAttribute('data-bs-theme') === 'dark');
  }
  theme();
  new MutationObserver(theme).observe(root, {attributes: true, attributeFilter: ['data-bs-theme']});

  // A note that ends with a table has a line under it to write on.
  function lineAtTheEnd() {
    var last = editor.editor.lastElementChild;
    if (last && last.nodeName === 'TABLE') {
      var line = document.createElement('p');
      line.innerHTML = '<br>';
      editor.editor.appendChild(line);
    }
  }
  lineAtTheEnd();

  // -- the table's tools ----------------------------------------------------------

  var tools = document.getElementById('note-table-tools');
  // The cells the tools work on: Jodit forgets those selected together as
  // soon as anything outside the text is pressed.
  var kept = [];
  document.getElementById('note-bar').addEventListener(window.PointerEvent ? 'pointerdown' : 'mousedown', function () {
    var cells = chosen();
    if (cells.length) { kept = cells; }
  }, true);

  function caretCell() {
    var selection = window.getSelection();
    var node = selection.rangeCount ? selection.getRangeAt(0).startContainer : null;
    if (!node || !editor.editor.contains(node)) { return null; }
    return (node.nodeType === 1 ? node : node.parentNode).closest('td, th');
  }

  function chosen() {
    var cells = table().getAllSelectedCells().filter(function (cell) { return editor.editor.contains(cell); });
    var caret = caretCell();
    if (caret && cells.indexOf(caret) === -1 && window.getSelection().isCollapsed) { return [caret]; }
    return cells.length ? cells : caret ? [caret] : [];
  }

  function showTools() {
    if (!tools.hidden && tools.contains(document.activeElement)) { return; }
    var cells = chosen();
    tools.hidden = !cells.length;
    if (!cells.length) { return; }
    tools.querySelector('[data-table="tablemerge"]').disabled = cells.length < 2;
    tools.querySelector('[data-table="header"]').classList.toggle('active', hasHeader(cells[0].closest('table')));
  }
  // The tools lie over the note: a cell they would hide comes out from under them.
  function uncover() {
    var cell = tools.hidden ? null : chosen()[0];
    var hidden = cell ? tools.getBoundingClientRect().bottom + 6 - cell.getBoundingClientRect().top : 0;
    if (hidden > 0 && hidden < 200) { window.scrollBy(0, -hidden); }
  }
  document.addEventListener('selectionchange', function () {
    if (window.getSelection().rangeCount && editor.editor.contains(document.activeElement)) { showTools(); }
  });
  editor.events.on('click mouseup touchend keyup', function () {
    setTimeout(function () {
      kept = chosen();
      showTools();
    }, 0);
  });
  editor.events.on('click keyup', function () { setTimeout(uncover, 0); });

  function hasHeader(grid) {
    return grid.rows.length > 0 && Array.prototype.every.call(grid.rows[0].cells, function (cell) {
      return cell.nodeName === 'TH';
    });
  }

  function toggleHeader(grid) {
    var name = hasHeader(grid) ? 'td' : 'th';
    each(Array.prototype.slice.call(grid.rows[0].cells), function (cell) {
      var other = document.createElement(name);
      each(cell.attributes, function (attribute) { other.setAttribute(attribute.name, attribute.value); });
      while (cell.firstChild) { other.appendChild(cell.firstChild); }
      cell.parentNode.replaceChild(other, cell);
    });
    if (name === 'td' && grid.tHead) { unwrapHead(grid); }
  }

  function unwrapHead(grid) {
    var body = grid.tBodies[0] || grid.appendChild(document.createElement('tbody'));
    while (grid.tHead.lastChild) { body.insertBefore(grid.tHead.lastChild, body.firstChild); }
    grid.deleteTHead();
  }

  tools.addEventListener('mousedown', function (event) { event.preventDefault(); });  // the caret stays
  tools.addEventListener('click', function (event) {
    var button = event.target.closest('[data-table]');
    if (!button) { return; }
    var action = button.getAttribute('data-table');
    var cells = kept.filter(function (cell) { return editor.editor.contains(cell); });
    if (!cells.length) { return; }
    var grid = cells[0].closest('table'), at = [cells[0].parentNode.rowIndex, cells[0].cellIndex];
    if (action === 'header') {
      toggleHeader(grid);
    } else if (/^(top|middle|bottom)$/.test(action)) {
      cells.forEach(function (cell) { cell.style.verticalAlign = action; });
    } else {
      // Jodit works on the cells it has selected, not on the caret's.
      table().getAllSelectedCells().forEach(function (cell) { table().removeSelection(cell); });
      cells.forEach(function (cell) { table().addSelection(cell); });
      editor.execCommand(action);
    }
    editor.synchronizeValues();
    lineAtTheEnd();
    // The caret goes on from where it was: into the new row or column.
    if (editor.editor.contains(grid) && grid.rows.length) {
      if (action === 'tableaddrowafter') { at = [at[0] + cells[0].rowSpan, 0]; }
      if (action === 'tableaddcolumnafter') { at[1] += 1; }
      var row = grid.rows[Math.min(at[0], grid.rows.length - 1)];
      var cell = row.cells[Math.min(at[1], row.cells.length - 1)];
      if (cell) { editor.s.setCursorIn(cell, true); }
    }
    kept = chosen();
    showTools();
  });

  // -- saving -------------------------------------------------------------------------

  var titleField = document.getElementById('note-title');
  var button = document.getElementById('note-save'), label = document.getElementById('note-save-text');
  var status = document.getElementById('note-status'), problem = document.getElementById('note-problem');
  var DELAY = 1500, RETRY = 15000, KEEPALIVE = 60000;
  var saved = '', touched = false, running = null, failed = false, stopped = false, timer = null;

  function content() {
    return JSON.stringify([titleField.value.trim(), editor.value,
                           form.querySelectorAll('input[name=dismissed]').length]);
  }
  function dirty() { return touched && content() !== saved; }
  function written() { return Boolean(titleField.value.trim() || editor.editor.textContent.replace(/[\s\u200B\uFEFF]/g, '')); }
  saved = content();

  function show(state, text) {
    button.setAttribute('data-state', state);
    label.textContent = state === 'saving' ? words.saving : state === 'saved' ? words.saved : words.save;
    if (text) { status.textContent = text; }
  }

  function trouble(text) {
    problem.textContent = text || '';
    problem.hidden = !text;
  }

  function later(delay) {
    clearTimeout(timer);
    timer = setTimeout(function () { if (dirty() && written() && !stopped) { save(true); } }, delay);
  }

  function changed() {
    if (content() === saved) { return; }
    touched = true;
    show('unsaved', words.unsaved);
    if (!stopped) { later(DELAY); }
  }

  function clock() {
    var now = new Date();
    return ('0' + now.getHours()).slice(-2) + ':' + ('0' + now.getMinutes()).slice(-2);
  }

  function send(auto, last) {
    field.value = editor.value;
    var data = new FormData(form);
    if (auto) { data.append('auto', '1'); }
    return fetch(form.action, {
      method: 'POST', body: data, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'},
      keepalive: Boolean(last) && field.value.length * 2 < KEEPALIVE
    }).then(function (response) {
      // Logged out, the answer is the login page: saved is only what the note's own answer says.
      if (!/json/.test(response.headers.get('content-type') || '')) {
        return {ok: false, errors: [response.redirected ? words.loggedOut : words.offline]};
      }
      return response.json().then(function (answer) {
        answer.status = response.status;
        return answer;
      });
    }, function () { return {ok: false, errors: [words.offline]}; });
  }

  // One request at a time, so that a new note is not made twice. Resolves to whether it is saved.
  function save(auto, last) {
    clearTimeout(timer);
    if (running) { return running.then(function () { return dirty() ? save(auto) : !failed; }); }
    var sent = content();
    show('saving');
    running = send(auto, last).then(function (answer) {
      if (answer.token) {  // the form's token was too old
        each(document.querySelectorAll('input[name=csrf_token]'), function (input) { input.value = answer.token; });
        return send(auto, last);
      }
      return answer;
    }).then(function (answer) {
      running = null;
      failed = !answer.ok;
      if (failed) {
        show('failed', words.unsaved);
        trouble((answer.errors || [words.offline]).join(' '));
        stopped = answer.status === 409;  // changed elsewhere: only the button decides
        if (!answer.status) { later(RETRY); }
        return false;
      }
      saved = sent;
      stopped = false;
      trouble('');
      form.elements.version.value = answer.version;
      if (form.action !== new URL(answer.url, window.location.href).href) {  // a new note has its own page now
        form.action = answer.url;
        window.history.replaceState(null, '', answer.url);
        var remove = document.getElementById('note-delete');
        remove.action = answer.delete_url;
        remove.hidden = false;
      }
      titleField.placeholder = answer.title;
      if (dirty()) { changed(); } else { show('saved', words.savedAt.replace('{time}', clock())); }
      return true;
    });
    return running;
  }

  editor.events.on('change', changed);
  titleField.addEventListener('input', changed);
  titleField.addEventListener('keydown', function (event) {
    if (event.key === 'Enter') {  // on to the text, not to saving
      event.preventDefault();
      editor.focus();
    }
  });
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    if (!written()) { titleField.focus(); return; }
    save(false);
  });
  document.addEventListener('keydown', function (event) {
    if ((event.ctrlKey || event.metaKey) && event.code === 'KeyS') {
      event.preventDefault();
      if (written()) { save(false); }
    }
  });

  // Leaving: what is not saved yet is saved first.
  document.getElementById('note-back').addEventListener('click', function (event) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || !((dirty() || running) && written())) { return; }
    event.preventDefault();
    var to = this.href;
    save(true).then(function (ok) { if (ok) { window.location.href = to; } });
  });
  var wordsForm = document.getElementById('note-words');
  if (wordsForm) {
    wordsForm.addEventListener('submit', function (event) {
      if (!dirty()) { return; }
      event.preventDefault();
      save(true).then(function (ok) { if (ok) { wordsForm.submit(); } });
    });
  }
  document.getElementById('note-delete').addEventListener('submit', function (event) {
    if (event.defaultPrevented) { return; }
    clearTimeout(timer);
    touched = false;
  });
  // A phone closes a page without a word: saved when the page is put away.
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden' && dirty() && written() && !running && !stopped) { save(true, true); }
  });
  window.addEventListener('beforeunload', function (event) {
    if (dirty() && written() && (failed || stopped || running || field.value.length * 2 >= KEEPALIVE)) {
      event.preventDefault();
      event.returnValue = '';
    }
  });
  window.addEventListener('pageshow', function (event) {
    if (event.persisted && !dirty()) { window.location.reload(); }  // it may have changed since
  });

  // The corrections suggested for a note read from a photo: show the place,
  // accept one (the words are replaced in the text), or dismiss it.
  var mistakes = document.getElementById('note-mistakes');
  if (!mistakes) { return; }
  var missing = document.getElementById('note-mistake-missing');
  var BLOCKS = /^(P|DIV|H[1-4]|LI|UL|OL|BLOCKQUOTE|TABLE|THEAD|TBODY|TR|TH|TD|BR|HR)$/;

  // The text of the note, spaces made one, with the place of each letter.
  function letters() {
    var text = '', places = [];
    (function walk(node) {
      if (node.nodeType === 3) {
        for (var i = 0; i < node.data.length; i += 1) {
          var letter = node.data[i];
          if (letter === '\uFEFF' || letter === '\u200B') { continue; }
          if (/\s/.test(letter)) {
            if (/\s$/.test(text)) { continue; }
            letter = ' ';
          }
          text += letter;
          places.push([node, i]);
        }
        return;
      }
      var block = BLOCKS.test(node.nodeName);
      if (block) { text += '\n'; places.push(null); }
      Array.prototype.forEach.call(node.childNodes, walk);
      if (block) { text += '\n'; places.push(null); }
    })(editor.editor);
    return {text: text, places: places};
  }

  function isLetter(letter) { return Boolean(letter) && /[\p{L}\p{N}_]/u.test(letter); }

  // The places of the letters of *words*, a whole word in the text, or null.
  function find(words) {
    var all = letters();
    for (var at = all.text.indexOf(words); at !== -1; at = all.text.indexOf(words, at + 1)) {
      if (!isLetter(all.text[at - 1]) && !isLetter(all.text[at + words.length])) {
        return all.places.slice(at, at + words.length);
      }
    }
    return null;
  }

  function select(places) {
    var range = editor.ed.createRange();
    var last = places[places.length - 1];
    range.setStart(places[0][0], places[0][1]);
    range.setEnd(last[0], last[1] + 1);
    editor.s.selectRange(range);
    (last[0].parentElement || editor.editor).scrollIntoView({block: 'center', behavior: 'smooth'});
  }

  // Only the letters that differ are replaced, so the colours around stay.
  function replace(places, written, suggested) {
    var start = 0, end = 0;
    while (start < written.length && start < suggested.length && written[start] === suggested[start]) { start += 1; }
    while (end < written.length - start && end < suggested.length - start &&
           written[written.length - 1 - end] === suggested[suggested.length - 1 - end]) { end += 1; }
    var added = suggested.slice(start, suggested.length - end);
    var removed = places.slice(start, places.length - end);
    var before = removed.length ? removed[0] : [places[start - 1][0], places[start - 1][1] + 1];
    for (var i = removed.length - 1; i >= 0; i -= 1) { removed[i][0].deleteData(removed[i][1], 1); }
    before[0].insertData(before[1], added);
    editor.synchronizeValues();
  }

  function settle(row) {
    row.remove();
    if (!mistakes.querySelector('.note-mistake')) { mistakes.hidden = true; }
  }

  mistakes.addEventListener('click', function (event) {
    var button = event.target.closest('[data-mistake]');
    if (!button) { return; }
    var row = button.closest('.note-mistake');
    var written = row.getAttribute('data-written'), suggested = row.getAttribute('data-suggested');
    var action = button.getAttribute('data-mistake');
    missing.hidden = true;
    if (action === 'dismiss') {
      var input = document.createElement('input');
      input.type = 'hidden';
      input.name = 'dismissed';
      input.value = written;
      form.appendChild(input);
      settle(row);
      changed();
      return;
    }
    var places = find(written);
    if (!places) { missing.hidden = false; return; }
    if (action === 'show') { select(places); return; }
    replace(places, written, suggested);
    settle(row);
  });
})();
