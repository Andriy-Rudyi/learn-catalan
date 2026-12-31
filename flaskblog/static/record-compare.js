/* "Record yourself and compare": <button class="btn-record" data-say="text"
 * data-lang="en"> inside an element with class "record-row" (Catalan without
 * data-lang, as in speak.js). Pressed, it records; pressed again, it stops
 * and shows under the row the sample (a .btn-speak button) next to the
 * learner's recording. The strings come from partials/record_compare.html.
 */
(function () {
  'use strict';

  if (!window.voiceRecorder.supported) {
    document.documentElement.classList.add('no-record');
    return;
  }
  var S = JSON.parse(document.getElementById('record-strings').textContent);
  var MAX_SECONDS = 60;   // a forgotten recording stops by itself
  var active = null;      // {button, recorder, timer} while recording
  var waiting = false;    // the browser is asking for the microphone

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  // The empty box under the button's row; an earlier recording goes.
  function boxOf(button) {
    var row = button.closest('.record-row');
    var box = row.nextElementSibling;
    if (!box || !box.classList.contains('record-result')) {
      box = el('div', 'record-result');
      box.setAttribute('role', 'status');
      row.parentNode.insertBefore(box, row.nextSibling);
    }
    var audio = box.querySelector('audio');
    if (audio) { audio.pause(); URL.revokeObjectURL(audio.src); }
    box.textContent = '';
    return box;
  }

  function mark(button, recording) {
    var label = button.querySelector('.btn-record-label');
    button.classList.toggle('recording', recording);
    button.querySelector('.btn-record-icon').textContent = recording ? '⏹' : '🎙';
    if (label) { label.textContent = recording ? S.stop : S.record; }
    button.setAttribute('aria-label', recording ? S.stop : S.record + ': ' + button.getAttribute('data-say'));
  }

  function show(button, blob) {
    var box = boxOf(button);
    if (!blob) { box.textContent = S.noMic; return; }
    var sample = el('button', 'btn-speak btn-speak-text', '🔊 ' + S.sample);
    sample.type = 'button';
    ['data-say', 'data-lang'].forEach(function (name) {
      if (button.hasAttribute(name)) { sample.setAttribute(name, button.getAttribute(name)); }
    });
    var audio = el('audio');
    audio.controls = true;
    audio.src = URL.createObjectURL(blob);
    audio.setAttribute('aria-label', S.yours);
    // The sample and the recording are not heard over each other.
    sample.addEventListener('click', function () { audio.pause(); });
    audio.addEventListener('play', function () {
      if (window.stopSpeaking) { window.stopSpeaking(); }
    });
    box.appendChild(sample);
    box.appendChild(el('span', 'small', S.yours + ':'));
    box.appendChild(audio);
    if (window.speechCheck) { window.speechCheck.offer(box, blob, button.getAttribute('data-say')); }
  }

  function stop() {
    if (!active) { return; }
    var done = active;
    active = null;
    window.clearTimeout(done.timer);
    mark(done.button, false);
    if (done.recorder.state !== 'inactive') { done.recorder.stop(); }
  }

  document.addEventListener('click', function (event) {
    var button = event.target.closest ? event.target.closest('.btn-record') : null;
    if (!button || waiting) { return; }
    var same = active && active.button === button;
    stop();
    if (same) { return; }
    // Otherwise the microphone would hear the sample.
    if (window.stopSpeaking) { window.stopSpeaking(); }
    document.querySelectorAll('.record-result audio').forEach(function (audio) { audio.pause(); });
    // The earlier recording goes before the microphone is on: taking a player
    // away while recording could silence the microphone of an iPhone.
    boxOf(button);
    waiting = true;
    window.voiceRecorder.start(function (blob) {
      if (active && active.button === button) { stop(); }   // the microphone was unplugged
      show(button, blob);
    }).then(function (recorder) {
      waiting = false;
      active = { button: button, recorder: recorder, timer: window.setTimeout(stop, MAX_SECONDS * 1000) };
      mark(button, true);
    }, function () {
      waiting = false;
      boxOf(button).textContent = S.noMic;
    });
  });
})();
