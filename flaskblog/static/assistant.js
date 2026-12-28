/* The assistant's page (templates/assistant.html). The conversation lives in
   this tab (sessionStorage) and goes to the server with every question. */
(function () {
  'use strict';
  var settings = window.ASSISTANT;
  var form = document.getElementById('assistant-form');
  if (!settings || !form) { return; }
  var log = document.getElementById('assistant-log');
  var input = document.getElementById('assistant-text');
  var send = document.getElementById('assistant-send');
  var picker = document.getElementById('assistant-key');
  var clear = document.getElementById('assistant-clear');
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
    var pattern = /\*\*([^*]+)\*\*|\*([^*\s][^*]*)\*|`([^`]+)`/g;
    var from = 0, found;
    while ((found = pattern.exec(text))) {
      parent.appendChild(document.createTextNode(text.slice(from, found.index)));
      var element = document.createElement(found[1] ? 'strong' : found[2] ? 'em' : 'code');
      element.textContent = found[1] || found[2] || found[3];
      parent.appendChild(element);
      from = pattern.lastIndex;
    }
    parent.appendChild(document.createTextNode(text.slice(from)));
  }

  function formatted(parent, text) {
    var list = null, paragraph = null;
    text.split(/\r?\n/).forEach(function (line) {
      var item = /^\s*(?:[-*•]|(\d+)[.)])\s+(.*)$/.exec(line);
      var heading = /^\s*#{1,6}\s+(.*)$/.exec(line);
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
      } else if (heading) {
        list = paragraph = null;
        inline(parent.appendChild(document.createElement('p'))
          .appendChild(document.createElement('strong')), heading[1]);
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
    name.textContent = mine ? settings.you : settings.assistant + (message.by ? ' (' + message.by + ')' : '');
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
    starters.hidden = messages.length > 0;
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
      body: JSON.stringify({messages: sent, key: picker && picker.value ? Number(picker.value) : null})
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
})();
