/* The small forms in lessons and lists, "suggest" and "report a mistake"
   (partials/suggest_box.html, partials/report_box.html): sent without leaving
   the page, so that the answers typed into the exercises stay. */
document.querySelectorAll('.suggest-box').forEach(function (box) {
  'use strict';
  if (box.hasAttribute('data-ready')) { return; }  // each form brings this script
  box.setAttribute('data-ready', '');
  if (window.location.hash === '#' + box.id) {  // back from logging in
    box.open = true;
    box.scrollIntoView();
  }
  var form = box.querySelector('form');
  if (!form || !window.fetch || !window.FormData) { return; }
  var status = form.querySelector('[role="status"]');
  var button = form.querySelector('button');

  function say(text, good) {
    status.textContent = text;
    status.classList.toggle('text-success', good);
    status.classList.toggle('text-danger', !good);
  }

  function send(again) {
    return fetch(form.action, {
      method: 'POST', body: new FormData(form), credentials: 'same-origin',
      headers: { Accept: 'application/json' }
    }).then(function (response) { return response.json(); }).then(function (answer) {
      if (answer.token && !again) {
        form.elements.csrf_token.value = answer.token;
        return send(true);
      }
      say(answer.message, answer.ok);
      if (answer.ok) {
        form.elements.title.value = '';
        if (form.elements.link) { form.elements.link.value = ''; }
      }
    });
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    button.disabled = true;
    say('', true);
    send(false).catch(function () { say(status.getAttribute('data-failed'), false); })
      .then(function () { button.disabled = false; });
  });
});
