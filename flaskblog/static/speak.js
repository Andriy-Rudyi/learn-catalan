/* "Listen" buttons: <button class="btn-speak" data-say="text">, with
 * data-lang="en" (es, fr, de, uk...) for a word of another language section;
 * Catalan by default. data-rate="0.6" reads slower or faster than usual.
 *
 * What the site itself says was recorded (scripts/voice_clips.py): one MP3 a
 * text at window.CLIPS, its name made from the text. A text without a
 * recording is read by the browser's own voice. So are, on a device that has
 * a voice, a dialogue (data-dialogue: two speakers, the recordings have one)
 * and what the visitor typed (data-typed).
 *
 * Without a recording and without a Catalan voice we do not fall back to
 * another language (a Spanish voice reading Catalan teaches the wrong
 * sounds); instead we explain how to install one.
 */
(function () {
  var synth = 'speechSynthesis' in window ? window.speechSynthesis : null;
  var CLIPS = 'Audio' in window ? window.CLIPS || '' : '';
  if (!synth && !CLIPS) {
    // Also hides buttons added later (the text page draws its own).
    document.documentElement.classList.add('no-speech');
    return;
  }
  var WAIT = 5000;      // ms for a recording to start, then the device reads
  var DEVICE_RATE = 0.85;
  var audio = CLIPS ? new Audio() : null;
  var missing = {};     // recordings that did not load
  var press = 0;        // the last press: what an earlier one started is void
  var spoken = [];      // the utterances: Chrome forgets those nobody holds

  // lang is a language ("en") or a language and region ("en-US": the English
  // trainer is American English); a voice of that region comes first.
  function voiceFor(lang) {
    if (!synth) { return null; }
    var voices = synth.getVoices();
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
  if (synth) { synth.getVoices(); }

  // SHA-1, written out: the browser's own answers later, and a phone lets a
  // page make a sound only straight from the press.
  function sha1(text) {
    var bytes = unescape(encodeURIComponent(text));
    var size = bytes.length;
    var words = [];
    for (var i = 0; i < size; i++) { words[i >> 2] |= bytes.charCodeAt(i) << (24 - i % 4 * 8); }
    words[size >> 2] |= 0x80 << (24 - size % 4 * 8);
    var last = ((size + 8) >> 6) * 16 + 15;
    words[last] = size * 8;
    var hash = [0x67452301, 0xefcdab89 | 0, 0x98badcfe | 0, 0x10325476, 0xc3d2e1f0 | 0];
    var turn = function (value, by) { return (value << by) | (value >>> (32 - by)); };
    for (var block = 0; block <= last; block += 16) {
      var w = [];
      var a = hash[0], b = hash[1], c = hash[2], d = hash[3], e = hash[4];
      for (var t = 0; t < 80; t++) {
        w[t] = t < 16 ? words[block + t] | 0 : turn(w[t - 3] ^ w[t - 8] ^ w[t - 14] ^ w[t - 16], 1);
        var mix = t < 20 ? ((b & c) | (~b & d)) + 0x5a827999
          : t < 40 ? (b ^ c ^ d) + 0x6ed9eba1
          : t < 60 ? ((b & c) | (b & d) | (c & d)) + 0x8f1bbcdc
          : (b ^ c ^ d) + 0xca62c1d6;
        var next = (turn(a, 5) + mix + e + w[t]) | 0;
        e = d; d = c; c = turn(b, 30); b = a; a = next;
      }
      hash = [hash[0] + a | 0, hash[1] + b | 0, hash[2] + c | 0, hash[3] + d | 0, hash[4] + e | 0];
    }
    return hash.map(function (part) { return ('0000000' + (part >>> 0).toString(16)).slice(-8); }).join('');
  }

  // name_of() in scripts/voice_clips.py; voice is a language, or "ca2".
  function clipOf(voice, text) {
    return voice + '/' + sha1(voice + '\n' + text).slice(0, 20) + '.mp3';
  }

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

  function stop() {
    press++;
    if (audio) { audio.pause(); }
    if (synth) { synth.cancel(); }
    document.querySelectorAll('.btn-speak.speaking').forEach(function (button) {
      button.classList.remove('speaking');
    });
  }
  // Also for the pages that record or play the learner's own voice.
  window.stopSpeaking = stop;

  // Plays a recording; then() when it ends, failed() once if it does not start.
  function play(clip, rate, then, failed) {
    var mine = press;
    var over = false;
    var timer = null;
    var end = function (next) {
      if (over || mine !== press) { return; }
      over = true;
      window.clearTimeout(timer);
      next();
    };
    var fail = function () {
      end(function () {
        missing[clip] = true;
        audio.pause();
        failed();
      });
    };
    timer = window.setTimeout(fail, WAIT);
    audio.onplaying = function () { if (mine === press) { window.clearTimeout(timer); } };
    audio.onended = function () { end(then); };
    audio.onerror = fail;
    audio.src = CLIPS + clip;
    audio.defaultPlaybackRate = rate;  // loading a file goes back to this one
    audio.playbackRate = rate;
    var started = audio.play();
    if (started && started.catch) { started.catch(fail); }
  }

  // One listener for every button, including ones added after the page loaded.
  document.addEventListener('click', function (event) {
    var button = event.target.closest ? event.target.closest('.btn-speak') : null;
    if (!button) { return; }
    var lang = button.getAttribute('data-lang') || 'ca';
    var voice = voiceFor(lang);
    var rate = Number(button.getAttribute('data-rate'));
    // A text of several lines (a dialogue to listen to) is read line by line:
    // browsers stop in the middle of a long one. Pressed again, it stops.
    var lines = button.getAttribute('data-say').split('\n')
      .map(function (line) { return line.trim(); })
      .filter(function (line) { return line; });
    if (!lines.length) { return; }
    var again = lines.length > 1 && button.classList.contains('speaking');
    stop();
    if (again) { return; }
    var finish = function () { button.classList.remove('speaking'); };
    button.classList.add('speaking');

    // The device reads the lines from this one on.
    var device = function (from) {
      // The hint explains how to install a Catalan voice; other languages have
      // a voice on almost every device, so the browser picks one.
      if (!synth || (!voice && lang === 'ca')) {
        finish();
        if (lang === 'ca') { showHint(); }
        return;
      }
      var mine = press;
      var done = function () { if (mine === press) { finish(); } };
      spoken = lines.slice(from).map(function (line, n) {
        var utterance = new SpeechSynthesisUtterance(line);
        if (voice) { utterance.voice = voice; }
        utterance.lang = voice ? voice.lang : lang;
        utterance.rate = rate || DEVICE_RATE;
        // The two speakers take turns, one higher, one lower.
        if (button.hasAttribute('data-dialogue')) { utterance.pitch = (from + n) % 2 ? 0.75 : 1.2; }
        if (from + n === lines.length - 1) { utterance.onend = done; }
        utterance.onerror = done;
        return utterance;
      });
      spoken.forEach(function (utterance) { synth.speak(utterance); });
    };

    if (!CLIPS || (voice && (button.hasAttribute('data-dialogue') || button.hasAttribute('data-typed')))) {
      device(0);
      return;
    }
    // Catalan was recorded by a woman and by a man: the same button pressed
    // again answers in the other voice.
    var said = lang.split('-')[0];
    if (said === 'ca') {
      button.speakTurn = !button.speakTurn;
      if (!button.speakTurn) { said = 'ca2'; }
    }
    var line = function (n) {
      if (n === lines.length) { finish(); return; }
      var clip = clipOf(said, lines[n]);
      if (missing[clip]) { device(n); return; }
      play(clip, rate || 1, function () { line(n + 1); }, function () { device(n); });
    };
    line(0);
  });
})();
