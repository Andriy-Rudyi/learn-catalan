/* "Listen" buttons: <button class="btn-speak" data-say="text">, with
 * data-lang="en" (es, fr, de, uk...) for a word of another language section;
 * Catalan by default. data-rate="0.6" reads slower or faster than usual (0.85).
 *
 * Uses the browser's own speech synthesis with a Catalan voice, so nothing is
 * sent to an outside service. Without a Catalan voice on the device we do not
 * fall back to another language (a Spanish voice reading Catalan teaches the
 * wrong sounds); instead we explain how to install one.
 */
(function () {
  if (!('speechSynthesis' in window)) {
    // Also hides buttons added later (the text page draws its own).
    document.documentElement.classList.add('no-speech');
    return;
  }

  // lang is a language ("en") or a language and region ("en-US": the English
  // trainer is American English); a voice of that region comes first.
  function voiceFor(lang) {
    var voices = window.speechSynthesis.getVoices();
    var wanted = lang.toLowerCase();
    var base = wanted.split('-')[0];
    var code = function (voice) { return (voice.lang || '').toLowerCase().replace('_', '-'); };
    var matching = voices.filter(function (voice) { return code(voice).split('-')[0] === base; });
    // The region asked for first, then voices installed on the device (they work offline).
    var rank = function (voice) { return (code(voice) === wanted ? 2 : 0) + (voice.localService ? 1 : 0); };
    matching.sort(function (a, b) { return rank(b) - rank(a); });
    return matching[0] || null;
  }

  // Chrome fills the voice list asynchronously; asking early starts loading.
  window.speechSynthesis.getVoices();

  function showHint() {
    var hint = document.getElementById('speak-hint');
    if (!hint) {
      hint = document.createElement('div');
      hint.id = 'speak-hint';
      hint.className = 'alert alert-warning alert-dismissible fade show speak-hint';
      hint.setAttribute('role', 'status');
      hint.innerHTML = (window.SPEAK_HINT || '') +
        '<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="×"></button>';
      document.body.appendChild(hint);
    }
  }

  // One listener for every button, including ones added after the page loaded.
  document.addEventListener('click', function (event) {
    var button = event.target.closest ? event.target.closest('.btn-speak') : null;
    if (!button) { return; }
    var lang = button.getAttribute('data-lang') || 'ca';
    var voice = voiceFor(lang);
    // The hint explains how to install a Catalan voice; other languages have
    // a voice on almost every device, so the browser picks one.
    if (!voice && lang === 'ca') { showHint(); return; }
    // A text of several lines (a dialogue to listen to) is read line by line:
    // browsers stop in the middle of a long one. Pressed again, it stops.
    var lines = button.getAttribute('data-say').split('\n')
      .filter(function (line) { return line.trim(); });
    if (!lines.length) { return; }
    var stop = lines.length > 1 && button.classList.contains('speaking');
    var finish = function () { button.classList.remove('speaking'); };
    window.speechSynthesis.cancel();
    finish();
    if (stop) { return; }
    button.classList.add('speaking');
    lines.forEach(function (line, n) {
      var utterance = new SpeechSynthesisUtterance(line);
      if (voice) { utterance.voice = voice; }
      utterance.lang = voice ? voice.lang : lang;
      utterance.rate = Number(button.getAttribute('data-rate')) || 0.85;
      // The two speakers take turns, one higher, one lower.
      if (button.hasAttribute('data-dialogue')) { utterance.pitch = n % 2 ? 0.75 : 1.2; }
      if (n === lines.length - 1) { utterance.onend = finish; }
      utterance.onerror = finish;
      window.speechSynthesis.speak(utterance);
    });
  });
})();
