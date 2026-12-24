/* The neural translator, as the pages see it: window.LangWaveModel(config)
 * around translator-worker.js. Everything runs in this browser; the models
 * (flaskblog/translator/models.py) are downloaded once.
 *
 *   model.supported            can this browser run it
 *   model.bytes(pair)          what is downloaded for a pair ("ca-uk")
 *   model.kept(pair)           a promise: already in the browser's cache?
 *   model.load(pair), model.ready(pair); config.onProgress(pair, {loaded, total})
 *   model.translate(pair, text)  a promise of the translation, with the
 *                              site's own hints (translator-hints.js)
 *   model.translate(pair, text, english)  the same with the sentence's own
 *                              English, when the site has it
 *   model.shy                  better ask before starting (a phone, a
 *                              data-saving connection, a crash last time)
 */
(function () {
  'use strict';

  var CACHE = 'langwave-translator-models';
  var CRASH = 'learn-catalan:translator:starting';
  // A tiny module with one SIMD instruction: the engine needs them.
  var SIMD = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0,
                             65, 0, 253, 15, 253, 98, 11]);

  // The engine ends a sentence at the full stop of these ("Містере. Пуч живе"):
  // it gets them without it, in the text and in its English.
  var TITLES = /(^|[\s(«"“'’])(Sr|Sra|Srta|Srs|Dr|Dra|Mr|Mrs|Ms|St|núm|pàg|вул|просп)\.(?=\s+\S)/g;
  var INITIALS = /(?<!\p{L})(?:\p{Lu}\.){2,}(?=\s+\S)/gu;

  function undotted(text) {
    return text.replace(TITLES, '$1$2').replace(INITIALS, function (letters) { return letters.replace(/\./g, ''); });
  }

  function supported() {
    try {
      return !!(window.Worker && window.WebAssembly && window.DecompressionStream && window.caches &&
                window.crypto && window.crypto.subtle && WebAssembly.validate(SIMD));
    } catch (e) {
      return false;
    }
  }

  function flag(value) {
    try {
      if (value === undefined) { return window.localStorage.getItem(CRASH) === '1'; }
      if (value) { window.localStorage.setItem(CRASH, '1'); } else { window.localStorage.removeItem(CRASH); }
    } catch (e) { /* no storage: nothing to remember */ }
    return false;
  }

  window.LangWaveModel = function (config) {
    var worker = null;
    var waiting = {};
    var number = 0;
    var loading = {};      // pair -> the promise of its models
    var queue = Promise.resolve();  // one pair at a time: a load can push another's models out
    var ready = null;      // the pair whose models are surely in memory
    var phone = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
    var connection = navigator.connection || {};
    var crashed = flag();
    var known = [];
    Object.keys(config.files).forEach(function (direction) {
      config.files[direction].forEach(function (file) { known.push(file.sha256); });
    });

    function fail(message) {
      Object.keys(waiting).forEach(function (id) { waiting[id].reject(new Error(message)); });
      waiting = {};
      loading = {};
      ready = null;
      if (worker) { worker.terminate(); }
      worker = null;
    }

    function call(name, args, onProgress) {
      if (!worker) {
        worker = new Worker(config.worker);
        worker.onmessage = function (event) {
          var data = event.data;
          var call_ = waiting[data.id];
          if (!call_) { return; }
          if (data.progress) {
            if (call_.onProgress) { call_.onProgress(data.progress); }
            return;
          }
          delete waiting[data.id];
          if (data.error) { call_.reject(new Error(data.error)); } else { call_.resolve(data.result); }
        };
        worker.onerror = function (event) { fail(event.message || 'worker'); };
      }
      return new Promise(function (resolve, reject) {
        number += 1;
        waiting[number] = { resolve: resolve, reject: reject, onProgress: onProgress };
        worker.postMessage({ id: number, name: name, args: args });
      });
    }

    function files(pair) {
      return config.routes[pair].reduce(function (all, direction) { return all.concat(config.files[direction]); }, []);
    }

    // What the site knows and the model does not. Without it the model still works.
    var hints = null;
    function loadHints() {
      if (!hints) {
        hints = window.LangWaveHints && config.hints
          ? fetch(config.hints).then(function (response) {
            if (!response.ok) { throw new Error('HTTP ' + response.status); }
            return response.json();
          }).then(window.LangWaveHints).catch(function () { return null; })
          : Promise.resolve(null);
      }
      return hints;
    }

    function step(from, to, text) {
      return call('translate', { route: [from + '-' + to], text: undotted(text) }).then(function (made) {
        // An engine that breaks in some browser gives nothing: that is no translation.
        if (!made.trim() && /\p{L}/u.test(text)) { throw new Error('empty translation'); }
        return made;
      });
    }

    // From English on, with the words that keep the person and the gender.
    function fromEnglish(known, text, english, from, to) {
      if (to === 'en') { return Promise.resolve(english); }
      var address = known && known.address(text, from, to, english);
      if (!address) { return step('en', to, english); }
      return step('en', to, known.addressed(address, english, text)).then(function (made) {
        var plain = known.strip(address, made, text);
        if (!plain) { return step('en', to, english); }
        var other = known.again(address, plain);
        if (!other) { return plain; }
        return step('en', to, known.addressed(other, english, text)).then(function (second) {
          second = known.strip(other, second, text);
          return second && !known.again(address, second) ? second : plain;
        });
      });
    }

    function throughEnglish(known, text, from, to) {
      if (from === 'en') { return step('en', to, text); }
      return step(from, 'en', text).then(function (english) {
        return fromEnglish(known, text, english, from, to).then(function (made) {
          if (!known || from !== 'ca') { return made; }
          var results = { en: english };
          results[to] = made;
          var better = known.words(text, results);
          if (!better) { return made; }
          return step('ca', 'en', better.text).then(function (again) {
            return known.taken(better, again, text) ? fromEnglish(known, text, again, from, to) : made;
          });
        });
      });
    }

    function load(pair) {
      if (ready === pair) { return Promise.resolve(true); }
      if (!loading[pair]) {
        loadHints();
        loading[pair] = queue.then(function () {
          ready = null;
          // Taken away when all went well or the page is left: still there
          // next time, the tab died of it (too little memory).
          flag(true);
          return call('load', {
            route: config.routes[pair], files: config.files, mirrors: config.mirrors,
            engine: { glue: config.glue, wasm: config.wasm }, keep: phone ? 2 : 4
          }, function (progress) { config.onProgress(pair, progress); });
        }).then(function () {
          // The first translation takes the engine's memory: done here, unseen.
          return call('translate', { route: config.routes[pair], text: 'Ok.' });
        }).then(function () {
          ready = pair;
          delete loading[pair];
          flag(false);
          call('tidy', { known: known }).catch(function () {});
          return true;
        }, function (error) {
          delete loading[pair];
          flag(false);
          throw error;
        });
        queue = loading[pair].catch(function () {});
      }
      return loading[pair];
    }

    window.addEventListener('pagehide', function () { flag(false); });

    return {
      supported: supported(),
      shy: phone || connection.saveData || connection.type === 'cellular' || crashed,
      crashed: crashed,
      bytes: function (pair) { return files(pair).reduce(function (sum, file) { return sum + file.size; }, 0); },
      kept: function (pair) {
        return window.caches.open(CACHE).then(function (store) {
          return Promise.all(files(pair).map(function (file) {
            return store.match('/translator/models/' + file.sha256);
          }));
        }).then(function (found) { return found.every(Boolean); }, function () { return false; });
      },
      ready: function (pair) { return ready === pair; },
      load: load,
      translate: function (pair, text, english) {
        return load(pair).then(loadHints).then(function (known) {
          var languages = pair.split('-');
          return english
            ? fromEnglish(known, text, english, languages[0], languages[1])
            : throughEnglish(known, text, languages[0], languages[1]);
        });
      }
    };
  };

  // The text cut into sentences: at the marks that end one, not after an
  // abbreviation or an initial, nor before a small letter ("p. ex. això",
  // "3.5"); a new line always begins another. ``breaks``: which of them end a line.
  var ENDS = /[.!?…]+["'»”’)\]]*(?=\s)|\n+/g;
  var SHORT = /(?:^|[\s(«"“'’])(?:Sr|Sra|Srta|Srs|Dr|Dra|Mr|Mrs|Ms|Mme|Mlle|St|Sta|núm|pàg|cap|tel|av|ex|p|c|ім|вул|просп|див|напр|р|ст|т|д|о|п|\p{Lu})\.$/u;
  window.LangWaveModel.sentences = function (text) {
    var parts = [];
    parts.breaks = [];
    var start = 0;
    var match;
    text = String(text || '').normalize('NFC').replace(/\r\n?/g, '\n');
    function push(end) {
      var part = text.slice(start, end).trim();
      if (part) {
        parts.push(part);
        parts.breaks.push(/^\s*\n/.test(text.slice(end)) || /\n$/.test(text.slice(start, end)));
      }
      start = end;
    }
    ENDS.lastIndex = 0;
    while ((match = ENDS.exec(text))) {
      var end = match.index + match[0].length;
      if (match[0].charAt(0) !== '\n') {
        var next = /^[^\S\n]*(.)/.exec(text.slice(end));
        if ((next && /\p{Ll}/u.test(next[1])) || SHORT.test(text.slice(start, end))) { continue; }
      }
      push(end);
    }
    push(text.length);
    return parts;
  };
})();
