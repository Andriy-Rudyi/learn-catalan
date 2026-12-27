/* "My notes": the note is written in Jodit (static/vendor/jodit-4.22.3),
 * with tables, text colours, highlights, headings and lists. The editor
 * keeps the hidden field "body_html" up to date; the server cleans what it
 * gets (flaskblog/notes/rich.py), so the editor only offers the colours
 * and the tags the server keeps. Without JavaScript the field stays a
 * plain text box holding the HTML.
 */
(function () {
  'use strict';

  var configNode = document.getElementById('notes-editor-config');
  var field = document.getElementById('note-body');
  if (!configNode || !field || !window.Jodit) { return; }
  var config = JSON.parse(configNode.textContent);

  var language = config.language;
  var i18n = {};
  i18n[language] = config.strings;

  var editor = window.Jodit.make(field, {
    language: language,
    i18n: i18n,
    height: 'auto',
    minHeight: 360,
    toolbarAdaptive: false,
    toolbarSticky: true,
    statusbar: false,
    askBeforePasteHTML: false,
    askBeforePasteFromWord: false,
    // Pasted from Word or a page: kept as it is, colours and tables included;
    // the server keeps of it what a note may hold when it is saved.
    defaultActionOnPaste: 'insert_as_html',
    defaultActionOnPasteFromWord: 'insert_as_html',
    showCharsCounter: false,
    showWordsCounter: false,
    showXPathInStatusbar: false,
    spellcheck: true,
    placeholder: config.placeholder,
    buttons: ['bold', 'italic', 'underline', 'strikethrough', '|', 'brush', '|', 'paragraph',
              'ul', 'ol', '|', 'table', '|', 'align', '|', 'eraser', 'undo', 'redo'],
    controls: {
      paragraph: {
        list: window.Jodit.atom({p: 'Normal', h2: 'Heading 2', h3: 'Heading 3', blockquote: 'Quote'})
      },
      // Plain lists: the server keeps no list styles (a, i, circles).
      ul: {list: null},
      ol: {list: null}
    },
    colors: {text: config.colours, background: config.highlights},
    colorPickerDefaultTab: 'color',
    disablePlugins: ['about', 'ai-assistant', 'file', 'image', 'image-processor',
                     'image-properties', 'media', 'video', 'iframe', 'print', 'preview',
                     'source', 'speech-recognize', 'spellcheck', 'xpath', 'powered-by-jodit',
                     'drag-and-drop', 'drag-and-drop-element', 'stat', 'class-span',
                     'font', 'line-height', 'copy-format'],
    link: {processVideoLink: false},
    uploader: {insertImageAsBase64URI: false},
    beautifyHTML: false,
    cleanHTML: {fillEmptyParagraph: false}
  });
  // Jodit's dark theme follows the site's, which can be switched on the page.
  var root = document.documentElement;
  function theme() {
    editor.container.classList.toggle('jodit_theme_dark', root.getAttribute('data-bs-theme') === 'dark');
  }
  theme();
  new MutationObserver(theme).observe(root, {attributes: true, attributeFilter: ['data-bs-theme']});
  field.form.addEventListener('submit', function () {
    field.value = editor.value;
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
      field.form.appendChild(input);
      settle(row);
      return;
    }
    var places = find(written);
    if (!places) { missing.hidden = false; return; }
    if (action === 'show') { select(places); return; }
    replace(places, written, suggested);
    settle(row);
  });
})();
