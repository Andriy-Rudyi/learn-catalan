/* The neural translator's worker: Bergamot, Firefox's translation engine
 * (vendor/bergamot-0.4.9), with the models of flaskblog/translator/models.py.
 *
 * It answers {id, name, args} with {id, result} or {id, error}, and tells how
 * a download goes with {id, progress}. A model's files are downloaded once,
 * checked against their SHA-256 and kept in the browser's cache. The set-up
 * of the engine follows the package's own worker (MPL 2.0).
 */
/* global importScripts */
(function () {  // the engine's own script has the global scope
'use strict';

var CACHE = 'langwave-translator-models';
var Module = self.Module = {};
var engine = null;       // a promise: the engine, once it runs
var service = null;
var models = {};         // direction -> TranslationModel, the last used at the end
var GEMM = {
  int8_prepare_a: 'int8PrepareAFallback',
  int8_prepare_b: 'int8PrepareBFallback',
  int8_prepare_b_from_transposed: 'int8PrepareBFromTransposedFallback',
  int8_prepare_b_from_quantized_transposed: 'int8PrepareBFromQuantizedTransposedFallback',
  int8_prepare_bias: 'int8PrepareBiasFallback',
  int8_multiply_and_add_bias: 'int8MultiplyAndAddBiasFallback',
  int8_select_columns_of_b: 'int8SelectColumnsOfBFallback'
};
// One hypothesis (beam 1) is both the fastest and, measured, the best.
var OPTIONS = [
  'beam-size: 1', 'normalize: 1.0', 'word-penalty: 0', 'cpu-threads: 0',
  'gemm-precision: int8shiftAlphaAll', 'skip-cost: true', 'alignment: soft',
  'quiet: true', 'quiet-translation: true', 'max-length-break: 128',
  'mini-batch-words: 1024', 'workspace: 128', 'max-length-factor: 2.0'
].join('\n') + '\n';

// -- files ---------------------------------------------------------------------------------
function unpacked(buffer) {
  var head = new Uint8Array(buffer, 0, 2);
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

function cacheKey(file) { return '/translator/models/' + file.sha256; }

function download(url, onBytes) {
  return fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer' }).then(function (response) {
    if (!response.ok) { throw new Error('HTTP ' + response.status); }
    var reader = response.body.getReader();
    var chunks = [];
    function next() {
      return reader.read().then(function (step) {
        if (step.done) { return new Blob(chunks).arrayBuffer(); }
        chunks.push(step.value);
        onBytes(step.value.length);
        return next();
      });
    }
    return next();
  });
}

function fromMirrors(file, direction, mirrors, onProgress) {
  var got = 0;
  function attempt(number, last) {
    if (number >= mirrors.length) { return Promise.reject(last || new Error('no mirror')); }
    got = 0;
    var url = mirrors[number].replace('{direction}', direction).replace('{name}', file.name);
    return download(url, function (bytes) {
      got += bytes;
      onProgress(Math.min(got, file.size));
    }).then(function (packed) {
      return unpacked(packed).then(function (bytes) {
        return crypto.subtle.digest('SHA-256', bytes).then(function (digest) {
          if (hex(digest) !== file.sha256) { throw new Error('wrong contents: ' + url); }
          return { packed: packed, bytes: bytes };
        });
      });
    }).catch(function (error) { return attempt(number + 1, error); });
  }
  return attempt(0);
}

function load(file, direction, mirrors, onProgress) {
  return cache().then(function (store) {
    return (store ? store.match(cacheKey(file)) : Promise.resolve(null)).then(function (kept) {
      if (kept) {
        onProgress(file.size);
        return kept.arrayBuffer().then(unpacked);
      }
      return fromMirrors(file, direction, mirrors, onProgress).then(function (found) {
        // A full disk must not stop the translation.
        var saved = store ? store.put(cacheKey(file), new Response(found.packed)).catch(function () {}) : null;
        return Promise.resolve(saved).then(function () { return found.bytes; });
      });
    });
  });
}

// -- the engine ----------------------------------------------------------------------------
function start(urls) {
  if (!engine) {
    engine = new Promise(function (resolve, reject) {
      Module.instantiateWasm = function (info, accept) {
        var gemm = {};
        Object.keys(GEMM).forEach(function (name) {
          // In "try" on purpose. As a plain "return f()" of strict code it is a
          // tail call, and Safari 27.2 (every browser of an iPhone) then hands
          // the engine NaN for the numbers 0 and 1 (WebKit bug 329421): the
          // translations came out empty.
          gemm[name] = function () {
            try { return Module.asm[GEMM[name]].apply(null, arguments); } finally { /* no tail call */ }
          };
        });
        fetch(urls.wasm)
          .then(function (response) {
            if (!response.ok) { throw new Error('HTTP ' + response.status); }
            return response.arrayBuffer();
          })
          .then(unpacked)
          .then(function (bytes) {
            return WebAssembly.instantiate(bytes, Object.assign({}, info, { wasm_gemm: gemm }));
          })
          .then(function (made) { accept(made.instance); })
          .catch(reject);
        return {};
      };
      Module.onRuntimeInitialized = function () {
        service = new Module.BlockingService({ cacheSize: 0 });
        resolve();
      };
      importScripts(urls.glue);
    });
    engine.catch(function () { engine = null; });
  }
  return engine;
}

function aligned(buffer, alignment) {
  var memory = new Module.AlignedMemory(buffer.byteLength, alignment);
  memory.getByteArrayView().set(new Int8Array(buffer));
  return memory;
}

function build(direction, model, vocabulary) {
  var vocabularies = new Module.AlignedMemoryList();
  vocabularies.push_back(aligned(vocabulary, 64));
  // No shortlist (an empty one): see models.py.
  models[direction] = new Module.TranslationModel(OPTIONS, aligned(model, 256), aligned(new ArrayBuffer(0), 64),
                                                  vocabularies, null);
}

function used(direction) {
  var model = models[direction];
  delete models[direction];
  models[direction] = model;
}

var calls = {
  // Everything a route needs, downloaded and in memory. At most *keep*
  // models stay there (each takes some 200 MB while it works).
  load: function (args, progress) {
    var total = 0;
    var loaded = {};
    args.route.forEach(function (direction) {
      args.files[direction].forEach(function (file) { total += file.size; });
    });
    function report(name) {
      return function (bytes) {
        loaded[name] = bytes;
        progress({ loaded: Object.keys(loaded).reduce(function (sum, key) { return sum + loaded[key]; }, 0),
                   total: total });
      };
    }
    return start(args.engine).then(function () {
      return args.route.reduce(function (before, direction) {
        return before.then(function () {
          if (models[direction]) {
            used(direction);
            return null;
          }
          return Promise.all(args.files[direction].map(function (file) {
            return load(file, direction, args.mirrors, report(file.name));
          })).then(function (buffers) {
            Object.keys(models).slice(0, Math.max(0, Object.keys(models).length + 1 - args.keep))
              .forEach(function (old) {
                models[old].delete();
                delete models[old];
              });
            build(direction, buffers[0], buffers[1]);
          });
        });
      }, Promise.resolve());
    }).then(function () { return true; });
  },

  translate: function (args) {
    var input = new Module.VectorString();
    var options = new Module.VectorResponseOptions();
    input.push_back(args.text);
    options.push_back({ alignment: false, html: false, qualityScores: false });
    var route = args.route.map(function (direction) {
      if (!models[direction]) { throw new Error('not loaded: ' + direction); }
      return models[direction];
    });
    var responses = route.length > 1
      ? service.translateViaPivoting(route[0], route[1], input, options)
      : service.translate(route[0], input, options);
    var text = responses.get(0).getTranslatedText();
    responses.delete();
    input.delete();
    options.delete();
    return text;
  },

  // Files of models no longer in models.py go from the cache.
  tidy: function (args) {
    return cache().then(function (store) {
      if (!store) { return null; }
      return store.keys().then(function (requests) {
        return Promise.all(requests.filter(function (request) {
          return args.known.indexOf(request.url.split('/').pop()) < 0;
        }).map(function (request) { return store.delete(request); }));
      });
    }).then(function () { return true; });
  }
};

self.addEventListener('message', function (event) {
  var data = event.data;
  new Promise(function (resolve) {
    resolve(calls[data.name](data.args, function (progress) {
      self.postMessage({ id: data.id, progress: progress });
    }));
  }).then(
    function (result) { self.postMessage({ id: data.id, result: result }); },
    function (error) { self.postMessage({ id: data.id, error: String(error && error.message || error) }); });
});
})();
