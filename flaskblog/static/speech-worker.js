/* The speech recogniser's worker: TinyASR, Telegram's recogniser for the
 * device itself (vendor/tinyasr-10), with the models of
 * flaskblog/phonetics/speech.py.
 *
 * It answers {id, name, args} with {id, result} or {id, error}, and tells how
 * a download goes with {id, progress}. As in translator-worker.js, a file is
 * downloaded once, checked against its SHA-256 and kept in the browser's cache.
 */
(function () {
'use strict';

var CACHE = 'langwave-speech-models';
var RATE = 16000;        // samples a second, what the models hear
var STEP = 5 * RATE;     // given to the engine at a time
// Silence before and after: a word cut close was often not heard at all
// ("leg", "eye"); with it, 9 short words of 10 are.
var QUIET = RATE / 2;
var ERROR_SIZE = 512;
var engine = null;       // a promise: the engine's functions, once it runs
var asr = null;
var model = null;        // {name, pointer}: one at a time, each takes some 120 MB

// -- files ---------------------------------------------------------------------------------
function unpacked(buffer) {
  var head = new Uint8Array(buffer, 0, 2);
  // A server may have unpacked it on the way (Content-Encoding).
  if (head[0] !== 0x1f || head[1] !== 0x8b) { return Promise.resolve(buffer); }
  return new Response(new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

function hex(digest) {
  return Array.from(new Uint8Array(digest), function (byte) { return byte.toString(16).padStart(2, '0'); }).join('');
}

function cache() {
  // Not in every private window: then the files are downloaded each time.
  return self.caches ? self.caches.open(CACHE).catch(function () { return null; }) : Promise.resolve(null);
}

function cacheKey(file) { return '/speech/models/' + file.sha256; }

function download(url, onBytes) {
  return fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer' }).then(function (response) {
    if (!response.ok) { throw new Error('HTTP ' + response.status); }
    var reader = response.body.getReader();
    var chunks = [];
    var got = 0;
    function next() {
      return reader.read().then(function (step) {
        if (step.done) { return new Blob(chunks).arrayBuffer(); }
        chunks.push(step.value);
        got += step.value.length;
        onBytes(got);
        return next();
      });
    }
    return next();
  });
}

function fromMirrors(file, mirrors, onBytes) {
  return mirrors.reduce(function (before, mirror) {
    return before.catch(function () {
      var url = mirror.replace('{name}', file.name);
      return download(url, onBytes).then(function (packed) {
        return unpacked(packed).then(function (bytes) {
          return crypto.subtle.digest('SHA-256', bytes).then(function (digest) {
            if (hex(digest) !== file.sha256) { throw new Error('wrong contents: ' + url); }
            return { packed: packed, bytes: bytes };
          });
        });
      });
    });
  }, Promise.reject(new Error('no mirror')));
}

function load(file, mirrors, onBytes) {
  return cache().then(function (store) {
    return (store ? store.match(cacheKey(file)) : Promise.resolve(null)).then(function (kept) {
      if (kept) {
        onBytes(file.size);
        return kept.arrayBuffer().then(unpacked);
      }
      // The site's own model comes from the site, the others from TinyASR's repository.
      return fromMirrors(file, file.url ? [file.url] : mirrors, onBytes).then(function (found) {
        // A full disk must not stop the recognition.
        var saved = store ? store.put(cacheKey(file), new Response(found.packed)).catch(function () {}) : null;
        return Promise.resolve(saved).then(function () { return found.bytes; });
      });
    });
  });
}

// -- the engine: C functions, whose texts and sound go through its memory ----------------------
function start(url) {
  if (!engine) {
    engine = fetch(url).then(function (response) {
      if (!response.ok) { throw new Error('HTTP ' + response.status); }
      return response.arrayBuffer();
    }).then(unpacked).then(function (bytes) {
      return WebAssembly.instantiate(bytes, { env: { now: function () { return performance.now() / 1000; } } });
    }).then(function (made) { asr = made.instance.exports; });
    engine.catch(function () { engine = null; });
  }
  return engine;
}

function textAt(pointer) {
  var memory = new Uint8Array(asr.memory.buffer);
  return new TextDecoder().decode(memory.slice(pointer, memory.indexOf(0, pointer)));
}

// use(pointer) with these bytes in the engine's memory.
function lend(bytes, use) {
  var pointer = asr.tinyasr_alloc(bytes.byteLength);
  new Uint8Array(asr.memory.buffer).set(bytes, pointer);
  try { return use(pointer, bytes.byteLength); } finally { asr.tinyasr_dealloc(pointer, bytes.byteLength); }
}

// make(place for the reason, its size) gives a pointer, or 0 and the reason.
// It keeps the pointer in a variable on purpose: "return asr.f()" is a tail
// call, which Safari 27.2 gets wrong (see translator-worker.js).
function made(make) {
  return lend(new Uint8Array(ERROR_SIZE), function (reason, size) {
    var pointer = make(reason, size);
    if (!pointer) { throw new Error(textAt(reason) || 'the engine refused'); }
    return pointer;
  });
}

var calls = {
  load: function (args, progress) {
    if (model && model.name === args.files[0].name) { return Promise.resolve(); }
    var total = args.files.reduce(function (sum, file) { return sum + file.size; }, 0);
    var got = args.files.map(function () { return 0; });
    return Promise.all([start(args.wasm)].concat(args.files.map(function (file, number) {
      return load(file, args.mirrors, function (bytes) {
        got[number] = Math.min(bytes, file.size);
        progress({ loaded: got.reduce(function (sum, part) { return sum + part; }, 0), total: total });
      });
    }))).then(function (ready) {
      if (model) { asr.tinyasr_free(model.pointer); }
      model = null;
      var pointer = lend(new Uint8Array(ready[1]), function (speech, speechSize) {
        return lend(new Uint8Array(ready[2]), function (pauses, pausesSize) {
          return made(function (reason, size) {
            var loaded = asr.tinyasr_load(speech, speechSize, pauses, pausesSize, reason, size);
            return loaded;
          });
        });
      });
      model = { name: args.files[0].name, pointer: pointer };
    });
  },

  // The words heard in the samples (Float32Array, one channel, 16 kHz).
  hear: function (args) {
    var words = [];
    var samples = new Float32Array(args.samples.length + 2 * QUIET);
    samples.set(args.samples, QUIET);
    var file = lend(new TextEncoder().encode(args.lang + '\0'), function (lang) {
      return made(function (reason, size) {
        var opened = asr.tinyasr_file_new(model.pointer, lang, 0, reason, size);
        return opened;
      });
    });
    function collect() {
      for (var found = asr.tinyasr_file_next(file); found; found = asr.tinyasr_file_next(file)) {
        JSON.parse(textAt(found)).forEach(function (word) { words.push(word.text); });
      }
    }
    try {
      for (var at = 0; at < samples.length; at += STEP) {
        var part = samples.slice(at, at + STEP);
        lend(new Uint8Array(part.buffer), function (sound) { asr.tinyasr_file_push(file, sound, part.length); });
        collect();
      }
      asr.tinyasr_file_finish(file);
      collect();
    } finally {
      asr.tinyasr_file_free(file);
    }
    return words;
  }
};

self.onmessage = function (event) {
  var id = event.data.id;
  Promise.resolve().then(function () {
    return calls[event.data.name](event.data.args, function (progress) {
      self.postMessage({ id: id, progress: progress });
    });
  }).then(function (result) {
    self.postMessage({ id: id, result: result });
  }, function (error) {
    self.postMessage({ id: id, error: String(error && error.message || error) });
  });
};
})();
