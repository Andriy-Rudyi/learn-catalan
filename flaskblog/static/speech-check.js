/* "What did the program hear": under a recording of record-compare.js, a
 * button that recognises it in this browser (speech-worker.js) and marks the
 * words of the sample that were heard differently. Only on the pages whose
 * language has a model (flaskblog/phonetics/speech.py).
 *
 * window.speechCheck.offer(box, blob, sample) adds the button to the box of
 * the recording; after the first use on a page every new recording is checked
 * at once. window.speechCheck.compare(sample, heard) is the comparison.
 */
(function () {
  'use strict';

  var RATE = 16000;
  var SILENCE = 0.003;   // of 1; even a quiet room is louder
  // A tiny module with one SIMD instruction: the engine needs them.
  var SIMD = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0,
                             65, 0, 253, 15, 253, 98, 11]);

  // The letters and digits of a word: no case, no punctuation, no stress mark
  // of a Ukrainian word (the accents of other languages are part of a letter).
  function plain(word) {
    return word.normalize('NFC').toLowerCase().replace(/ß/g, 'ss').replace(/[^\p{L}\p{N}]/gu, '');
  }

  // [{text, ok}] for the words of the sample. Words are matched in order
  // (longest common subsequence); between two matches these are also right:
  // the same letters cut into other words ("sky-high", "skyhigh"), and a
  // number, which the program writes in digits ("nine", "9").
  function compare(sample, heard) {
    var said = sample.split(/\s+/).filter(plain).map(function (text) { return { text: text, plain: plain(text), ok: false }; });
    var got = heard.map(plain).filter(Boolean);
    var best = [];
    var i, j;
    for (i = said.length; i >= 0; i--) {
      best[i] = [];
      for (j = got.length; j >= 0; j--) {
        best[i][j] = i === said.length || j === got.length ? 0
          : said[i].plain === got[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
      }
    }
    var gap = [];      // the words since the last match, said and heard
    var others = [];
    function close() {
      var letters = others.join('');
      var same = letters && (letters === gap.map(function (word) { return word.plain; }).join('') || /^\p{N}+$/u.test(letters));
      if (same) { gap.forEach(function (word) { word.ok = true; }); }
      gap = [];
      others = [];
    }
    i = j = 0;
    while (i < said.length || j < got.length) {
      if (i < said.length && j < got.length && said[i].plain === got[j]) {
        close();
        said[i].ok = true;
        i++;
        j++;
      } else if (j === got.length || (i < said.length && best[i + 1][j] >= best[i][j + 1])) {
        gap.push(said[i++]);
      } else {
        others.push(got[j++]);
      }
    }
    close();
    return said.map(function (word) { return { text: word.text, ok: word.ok }; });
  }

  function supported() {
    try {
      return !!(window.Worker && window.WebAssembly && window.DecompressionStream && window.OfflineAudioContext &&
                window.crypto && window.crypto.subtle && WebAssembly.validate(SIMD));
    } catch (e) {
      return false;
    }
  }

  var node = document.getElementById('speech-config');
  var config = node && supported() ? JSON.parse(node.textContent) : null;
  var worker = null;
  var waiting = {};
  var number = 0;
  var used = false;    // pressed on this page: the next recordings are checked at once

  function fail(message) {
    Object.keys(waiting).forEach(function (id) { waiting[id].reject(new Error(message)); });
    waiting = {};
    if (worker) { worker.terminate(); }
    worker = null;
  }

  function call(name, args, onProgress) {
    if (!worker) {
      worker = new Worker(config.worker);
      worker.onmessage = function (event) {
        var data = event.data;
        var asked = waiting[data.id];
        if (!asked) { return; }
        if (data.progress) { asked.onProgress(data.progress); return; }
        delete waiting[data.id];
        if (data.error) { asked.reject(new Error(data.error)); } else { asked.resolve(data.result); }
      };
      worker.onerror = function (event) { fail(event.message || 'worker'); };
    }
    return new Promise(function (resolve, reject) {
      number += 1;
      waiting[number] = { resolve: resolve, reject: reject, onProgress: onProgress || function () {} };
      worker.postMessage({ id: number, name: name, args: args });
    });
  }

  // The recording as the models hear it: one channel, 16 kHz.
  function samples(blob) {
    return blob.arrayBuffer().then(function (bytes) {
      return new OfflineAudioContext(1, 1, RATE).decodeAudioData(bytes);
    }).then(function (sound) {
      var context = new OfflineAudioContext(1, Math.max(1, Math.ceil(sound.duration * RATE)), RATE);
      var source = context.createBufferSource();
      source.buffer = sound;
      source.connect(context.destination);
      source.start();
      return context.startRendering();
    }).then(function (sound) { return sound.getChannelData(0); });
  }

  function el(tag, className, text) {
    var made = document.createElement(tag);
    if (className) { made.className = className; }
    if (text !== undefined) { made.textContent = text; }
    return made;
  }

  function show(place, sample, heard) {
    var S = config.strings;
    place.textContent = '';
    if (!heard.length) { place.textContent = S.nothing; return; }
    var line = el('p', 'mb-1', S.heard + ' ');
    var quote = el('q', '', heard.join(' '));
    quote.lang = config.lang;
    line.appendChild(quote);
    place.appendChild(line);
    var words = compare(sample, heard);
    var wrong = words.filter(function (word) { return !word.ok; }).length;
    if (wrong) {
      var marked = el('p', 'mb-1');
      marked.lang = config.lang;
      words.forEach(function (word) {
        marked.appendChild(el(word.ok ? 'span' : 'mark', word.ok ? 'speech-ok' : 'speech-other', word.text));
        marked.appendChild(document.createTextNode(' '));
      });
      place.appendChild(marked);
    }
    place.appendChild(el('p', 'mb-0', wrong ? S.other : S.all));
    if (wrong) { place.appendChild(el('p', 'text-muted mb-0', S.mistakes)); }
  }

  // Nothing but silence: the microphone did not work, the model is not to blame.
  function silent(sound) {
    for (var n = 0; n < sound.length; n++) {
      if (Math.abs(sound[n]) > SILENCE) { return false; }
    }
    return true;
  }

  function check(place, blob, sample, again) {
    var S = config.strings;
    var quiet = false;
    used = true;
    place.textContent = S.wait;
    call('load', { files: config.files, mirrors: config.mirrors, wasm: config.wasm }, function (progress) {
      if (progress.loaded < progress.total) {
        place.textContent = S.loading.replace('{percent}', Math.floor(100 * progress.loaded / progress.total));
      } else {
        place.textContent = S.wait;
      }
    }).then(function () { return samples(blob); }).then(function (sound) {
      quiet = silent(sound);
      return quiet ? [] : call('hear', { lang: config.lang, samples: sound });
    }).then(function (heard) {
      if (quiet) { place.textContent = S.silence; return; }
      // Nothing heard in a voice: once more with the engine started afresh
      // (on an iPhone it heard only the first recording of a page).
      if (!heard.length && !again) {
        fail('restart');
        check(place, blob, sample, true);
        return;
      }
      show(place, sample, heard);
    }).catch(function () {
      used = false;    // the button again, to try once more
      place.textContent = S.failed + ' ';
      button(place, blob, sample);
    });
  }

  function button(place, blob, sample) {
    var press = el('button', 'btn btn-sm btn-outline-secondary', '👂 ' + config.strings.start);
    press.type = 'button';
    press.addEventListener('click', function () { check(place, blob, sample); });
    place.appendChild(press);
  }

  window.speechCheck = {
    compare: compare,
    offer: function (box, blob, sample) {
      if (!config) { return; }
      var place = el('div', 'speech-check small');
      box.appendChild(place);
      if (used) { check(place, blob, sample); return; }
      button(place, blob, sample);
      place.appendChild(el('p', 'text-muted mt-1 mb-0', config.strings.note));
    }
  };
})();
