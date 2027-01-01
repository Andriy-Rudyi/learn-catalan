/* The assistant: the chat (templates/partials/assistant_chat.html) on its own
   page, and in a panel over any other. The conversation lives in this tab
   (sessionStorage), goes on from page to page, and is sent with every question. */
(function () {
  'use strict';

// The chat in *root*. pageTitle(): the title of the page under the panel.
function start(root, pageTitle) {
  var chat = root.querySelector('.assistant-chat');
  if (!chat) { return; }
  var settings = JSON.parse(chat.getAttribute('data-settings'));
  var form = document.getElementById('assistant-form');
  var log = document.getElementById('assistant-log');
  var input = document.getElementById('assistant-text');
  var send = document.getElementById('assistant-send');
  var picker = document.getElementById('assistant-key');
  var clear = document.getElementById('assistant-clear');
  var intro = document.getElementById('assistant-intro');
  var starters = document.getElementById('assistant-starters');
  var problem = document.getElementById('assistant-error');
  var messages = [];
  var busy = false;

  try { messages = JSON.parse(sessionStorage.getItem(settings.store)) || []; } catch (e) {}

  function save() {
    try { sessionStorage.setItem(settings.store, JSON.stringify(messages)); } catch (e) {}
  }

  // A model's text is never put on the page as HTML: only text nodes in
  // elements made here.
  function inline(parent, text) {
    var pattern = /\*\*(.+?)\*\*|\*([^*\s](?:[^*]*[^*\s])?)\*/g;
    var from = 0, found;
    while ((found = pattern.exec(text))) {
      parent.appendChild(document.createTextNode(text.slice(from, found.index).replace(/\*\*/g, '')));
      var element = document.createElement(found[1] ? 'strong' : 'em');
      inline(element, found[1] || found[2]);
      parent.appendChild(element);
      from = pattern.lastIndex;
    }
    parent.appendChild(document.createTextNode(text.slice(from).replace(/\*\*/g, '')));
  }

  function formatted(parent, text) {
    var list = null, paragraph = null;
    text.split(/\r?\n/).forEach(function (line) {
      var item = /^\s*(?:[-*•]|(\d+)[.)])\s+(.*)$/.exec(line);
      if (item) {
        var tag = item[1] ? 'OL' : 'UL';
        if (!list || list.tagName !== tag) {
          list = document.createElement(tag);
          if (item[1]) { list.start = Number(item[1]); }
          parent.appendChild(list);
        }
        paragraph = null;
        inline(list.appendChild(document.createElement('li')), item[2]);
      } else if (!line.trim()) {
        paragraph = null;  // a list goes on after an empty line
      } else {
        list = null;
        if (paragraph) {
          paragraph.appendChild(document.createElement('br'));
        } else {
          paragraph = parent.appendChild(document.createElement('p'));
        }
        inline(paragraph, line);
      }
    });
  }

  function show(message) {
    var mine = message.role === 'user';
    var box = document.createElement('div');
    box.className = 'assistant-message ' + (mine ? 'assistant-mine' : 'assistant-theirs');
    var name = document.createElement('div');
    name.className = 'assistant-name';
    name.textContent = mine ? settings.you : settings.assistant;
    if (message.by) { name.title = message.by; }
    box.appendChild(name);
    var body = document.createElement('div');
    if (mine) {
      body.className = 'assistant-plain';
      body.textContent = message.text;
    } else {
      formatted(body, message.text);
    }
    box.appendChild(body);
    log.appendChild(box);
    return box;
  }

  function refresh() {
    intro.hidden = messages.length > 0;
    clear.hidden = !messages.length;
  }

  function fail(text) {
    problem.textContent = text;
    problem.hidden = !text;
  }

  function ask(text) {
    var question = {role: 'user', text: text};
    busy = send.disabled = clear.disabled = true;
    fail('');
    messages.push(question);
    var asked = show(question);
    var waiting = show({role: 'assistant', text: settings.wait});
    refresh();
    input.value = '';
    waiting.scrollIntoView({block: 'nearest'});
    // An odd number: the conversation sent starts with a question.
    var sent = messages.slice(-(settings.maxMessages - 1)).map(function (message) {
      return {role: message.role, text: message.text};
    });
    fetch(settings.url, {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({messages: sent, key: picker && picker.value ? Number(picker.value) : null,
        page: pageTitle ? pageTitle() : null})
    }).then(function (response) {
      return response.json().catch(function () { return {}; });
    }, function () { return {}; }).then(function (reply) {
      waiting.remove();
      if (reply.answer) {
        var message = {role: 'assistant', text: reply.answer, by: reply.by};
        messages.push(message);
        show(message).scrollIntoView({block: 'nearest'});
        save();
      } else {  // the question goes back to be sent again
        messages.pop();
        asked.remove();
        if (!input.value) { input.value = text; }
        fail(reply.error || settings.error);
      }
      busy = send.disabled = clear.disabled = false;
      refresh();
      input.focus();
    });
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var text = input.value.trim();
    if (text && !busy) { ask(text); }
  });
  input.addEventListener('keydown', function (event) {
    // Enter sends, Shift+Enter starts a line; on a phone Enter is a line.
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing &&
        !(window.matchMedia && window.matchMedia('(pointer: coarse)').matches)) {
      event.preventDefault();
      form.dispatchEvent(new Event('submit', {cancelable: true}));
    }
  });
  starters.addEventListener('click', function (event) {
    var button = event.target.closest('button');
    if (!button) { return; }
    input.value = button.getAttribute('data-text');
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  });
  clear.addEventListener('click', function () {
    if (busy || !window.confirm(settings.clear)) { return; }
    messages = [];
    save();
    log.textContent = '';
    fail('');
    refresh();
    input.focus();
  });

  messages.forEach(show);
  refresh();
  if (pageTitle && log.lastChild) { log.lastChild.scrollIntoView({block: 'nearest'}); }
}

  var button = document.getElementById('assistant-open');
  if (!button) {
    start(document);
    return;
  }

  // -- the panel over a page
  var panel = document.getElementById('assistant-panel');
  var body = document.getElementById('assistant-panel-body');
  var OPEN = 'assistant-open';
  var loaded = false;
  var selected = '';

  function remember(open) {
    try { sessionStorage.setItem(OPEN, open ? '1' : ''); } catch (e) {}
  }

  function title() {
    var heading = document.querySelector('.lc-main h1');
    if (!heading) { return document.title; }
    heading = heading.cloneNode(true);
    Array.prototype.forEach.call(heading.querySelectorAll('button, .beta-badge, .visually-hidden'),
      function (extra) { extra.remove(); });
    return heading.textContent.trim() || document.title;
  }

  // What is selected on the page, read before the press takes it away.
  button.addEventListener('pointerdown', function () {
    var selection = window.getSelection();
    var main = document.querySelector('.lc-main');
    selected = selection && main && main.contains(selection.anchorNode)
      ? selection.toString().trim().slice(0, 1000) : '';
  });

  function ready(byHand) {
    var input = document.getElementById('assistant-text');
    if (!input) { return; }
    if (selected && !input.value) { input.value = '«' + selected + '»\n'; }
    selected = '';
    if (byHand) { input.focus(); }
  }

  function open(byHand) {
    panel.hidden = false;
    button.hidden = true;
    button.setAttribute('aria-expanded', 'true');
    remember(true);
    if (loaded) { ready(byHand); return; }
    body.textContent = '…';
    fetch(button.getAttribute('data-panel'), {credentials: 'same-origin'}).then(function (response) {
      if (!response.ok) { throw new Error(response.status); }
      return response.text();
    }).then(function (html) {
      body.innerHTML = html;  // our own template
      loaded = true;
      start(body, title);
      ready(byHand);
    }).catch(function () { body.textContent = button.getAttribute('data-error'); });
  }

  function close() {
    panel.hidden = true;
    button.hidden = false;
    button.setAttribute('aria-expanded', 'false');
    remember(false);
    button.focus();
  }

  button.addEventListener('click', function () { open(true); });
  // On a small screen (main.css) it is out of the way while the page is read on.
  var last = window.pageYOffset;
  window.addEventListener('scroll', function () {
    var now = Math.max(0, window.pageYOffset);
    if (Math.abs(now - last) < 12 && now > 0) { return; }
    button.classList.toggle('is-away', now > last && now > 80);
    last = now;
  }, { passive: true });
  document.getElementById('assistant-close').addEventListener('click', close);
  panel.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') { close(); }
  });
  // Left open on the page before: it stays open, where it does not cover the page.
  try {
    if (sessionStorage.getItem(OPEN) === '1' && window.matchMedia('(min-width: 1200px)').matches) { open(false); }
  } catch (e) {}
})();
