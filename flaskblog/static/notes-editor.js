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
})();
