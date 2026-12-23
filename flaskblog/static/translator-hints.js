/* What the site knows and the neural model does not: window.LangWaveHints(data),
 * data being translator-hints.json (flaskblog/translator/hints.py).
 *
 * The models go through English, which loses who speaks and to whom, and guess
 * the less common words. Both are put right in the sentence the model gets:
 *
 *   hints.words(source, results)  the Catalan sentence with a word the model
 *     got wrong given in English ("vaig slept deu hores"), or null
 *   hints.taken(found, english, source)  whether the model used that word
 *   hints.address(source, from, to, english)  words put before the English
 *     sentence ("Hey buddy, ") that make the next model say "ти"
 *   hints.addressed(call, english, source), hints.strip(call, text, source)
 *   hints.again(call, text)  another call to try when the first one did not work
 *
 * No page and no network here, so the tests can run it anywhere.
 */
(function (root) {
  'use strict';

  var PAST = 2;
  var PARTICIPLE = 3;
  var LETTERS = /\p{L}+(?:·\p{L}+)*/gu;

  // -- whom it speaks to -----------------------------------------------------------------------
  // What each call becomes, to be taken off again. Chosen by trying them out:
  // these kept the right person and gender in every language.
  var CALLS = {
    tu: { uk: 'Hey buddy, ', fr: 'Hey buddy, ', ca: 'Son, ', es: 'Son, ' },
    woman: { uk: 'Mom, ', fr: 'Mom, ', ca: 'Mom, ', es: 'Mom, ' },        // to a woman, or a woman to one person
    women: { uk: 'Girls, ', fr: 'Girls, ', ca: 'Girls, ', es: 'Girls, ' },  // a woman, to nobody in particular
    voste: { uk: 'Friends, ', fr: 'Sir, ', es: 'Sir, ' },
    vos: { uk: 'Friends, ', fr: 'Friends, ', es: 'Friends, ' }
  };
  // "Friends, what do you want?" is still "чого ти хочеш" now and then.
  var SECOND = 'You two, ';
  var CALLED = {
    uk: /^(?:Ви двоє|(?:Гей|Агов|Привіт|Ей),? друже|(?:Мій )?[Дд]руже|Мам[оа]|Дівчата|Друзі)[,!] /,
    fr: /^(?:(?:Hé|Hey|Salut|Eh),? mon pote|Maman|Les filles|(?:Mes a|A)mis|Monsieur),? /,
    ca: /^(?:Fill(?: meu)?|Mama|Mare|Noi(?:a|es)|Amics)[,!] /,
    es: /^(?:Hijo(?: mío)?|Mam[áa]|Chicas|Amigos|Señor)[,!] /
  };
  var CA_TU = /(?:^|[\s'’(«"-])(?:tu|et|teu|teva|teus|teves|t['’]\p{L}+|te['’]n|te\s+(?:la|les|els|el|ho|n['’]))(?![\p{L}'’])|\p{L}['’]t(?!\p{L})|\p{L}-te(?!\p{L})/iu;
  var CA_VOS = /(?:^|[\s'’(«"-])(?:us|vosaltres|vostr[ae]|vostres)(?!\p{L})|\p{L}['’]us(?!\p{L})|-vos(?!\p{L})/iu;
  var CA_VOSTE = /(?:^|[\s'’(«"])vostès?(?!\p{L})/iu;
  var UK_TU = /(?:^|[^\p{L}'’])(?:ти|тебе|тобі|тобою|твій|твоя|твоє|твої|твого|твоєї|твоєму|твоїй|твою|твоїм|твоїми|твоїх|\p{L}{2,}(?:еш|єш|иш|їш)(?:ся)?)(?!\p{L})/iu;
  var UK_YOU = /(?:^|[^\p{L}'’])(?:ви|вас|вам|вами|ваш\p{L}*)(?!\p{L})/iu;
  var FR_TU = /(?:^|[^\p{L}])(?:tu|te|toi|ton|ta|tes|t['’]\p{L}+)(?!\p{L})/iu;
  var FR_YOU = /(?:^|[^\p{L}])(?:vous|votre|vos)(?!\p{L})/iu;

  // "estic cansada", "soc catalana": a woman speaks; "estàs cansada?": to one.
  var AFTER = '\\s+(?:no\\s+|ja\\s+|molt\\s+|tan\\s+|massa\\s+|una mica\\s+|ben\\s+|força\\s+|bastant\\s+|completament\\s+)*(\\p{L}{3,}a)(?!\\p{L})';
  var CA_I_WOMAN = new RegExp('(?:^|[^\\p{L}])(?:estic|s[oó]c|estava|era|seré|estaré|he estat|m[\'’]he (?:quedat|sentit)|em (?:sento|quedo|trobo))' + AFTER, 'iu');
  var CA_YOU_WOMAN = new RegExp('(?:^|[^\\p{L}])(?:estàs|ets|estaves|eres|seràs|estaràs|has estat|et (?:sents|quedes|trobes))' + AFTER, 'iu');
  var NOT_WOMAN = /(?:ista|oeta|cida|arca|auta|ama|ema|oma)$|^(?:fora|vora|encara|ara|cada|cap a|contra|davant|gaire|mitja|nova|aquella|aquesta|una|cosa|persona|part|idiota|belga|hipòcrita|demòcrata)$/iu;
  var UK_I_WOMAN = /(?:^|[^\p{L}])я(?:\s+(?:не|вже|ще|б|би|так|дуже|трохи|зовсім|завжди|ніколи|вчора|сьогодні|також|теж|лише|тільки|дійсно|справді)){0,3}\s+(?:\p{L}{2,}(?:ла|лася|лась)|рада|готова|впевнена|певна|згодна|хвора|голодна|щаслива|\p{L}{3,}ена)(?!\p{L})/iu;
  var UK_YOU_WOMAN = /(?:^|[^\p{L}])ти(?:\s+(?:не|вже|ще|б|би|так|така|дуже|завжди|ніколи|вчора|сьогодні)){0,3}\s+(?:\p{L}{2,}(?:ла|лася|лась)|рада|готова|впевнена|хвора|голодна|щаслива|\p{L}{3,}ена)(?!\p{L})/iu;
  var EN_I = /(?:^|[^\p{L}])(?:I|I['’]\p{L}+|[Mm]e|[Mm]y)(?!\p{L})/u;
  var EN_YOU = /(?:^|[^\p{L}])(?:you|your|yours|yourself|you['’]\p{L}+)(?!\p{L})/iu;
  // An English sentence that starts so is no order.
  var EN_SUBJECT = /^(?:he|she|it|they|we|i|you|there|who|what|when|where|why|how|if|as|and|but|or|in|on|at|by|to|for|with|from|after|before|near|towards?|until|since|during|every|each|all|some|many|no one|nobody|nothing|this|that|these|those|the|a|an|my|his|her|its|our|their|your)(?!\p{L})/iu;

  // "les obres" are works, "obres la porta" is said to somebody.
  var DETERMINER = /(?:^|[\s'’(«"])(?:el|la|els|les|un|una|uns|unes|del?s?|d|al?s?|en|pels?|aquests?|aquest(?:a|es)|aquells?|aquell(?:a|es)|molts?|molt(?:a|es)|quins?|quin(?:a|es)|dos|dues|tres|altres|[mst]eus|[mst]ev(?:a|es)|nostres|vostres|seus|seves)['’\s]+$/iu;
  // The auxiliary left in Catalan: "Van shrouded the dead".
  var LEFT = /(?:^|[^\p{L}])(?:vaig|va|vam|vau|van)(?!\p{L})/iu;

  // "han estacat la cabra" and "va ser estacada", but "els manifestats" is a noun.
  var AUXILIARY = /(?:^|[^\p{L}])(?:h[eai]|has|hem|heu|han|haver|havent|havi[ae]\p{L}{0,3}|hagi\p{L}{0,2}|hàgi\p{L}{1,3}|hagu\p{L}{1,5}|haur\p{L}{1,4}|ser|sent|estat\p{L}?|és|són|era|eren|fou|foren|serà|seran|seria|serien|sigui|siguin|està|estan|estava|estaven|estar|queda\p{L}{0,3}|quedat)\s+(?:\p{L}+\s+)?$/iu;

  function woman(match) { return !!match && !NOT_WOMAN.test(match[1]); }

  // -- English words -----------------------------------------------------------------------------
  function stem(word) {
    var endings = ['ingly', 'ing', 'edly', 'ied', 'ies', 'ed', 'es', 'ly', 's', 'e', 'y'];
    for (var i = 0; i < endings.length; i++) {
      if (word.length - endings[i].length >= 3 && word.slice(-endings[i].length) === endings[i]) {
        word = word.slice(0, -endings[i].length);
        break;
      }
    }
    return word.length > 3 && word.slice(-1) === word.slice(-2, -1) ? word.slice(0, -1) : word;
  }

  var LITTLE = /^(?:sth|sb|something|someone|somebody|oneself|one|one's|a|an|the|to|be|of|in|on|at|with|for|out|up|down|away|off|into|from)$/;

  function sameBeginning(a, b) {
    var size = Math.max(4, Math.min(a.length, b.length) - 3);
    return a.length >= size && b.length >= size && a.slice(0, size) === b.slice(0, size);
  }

  // Is one of these meanings in the text, in whatever form?
  function present(meanings, text, english) {
    var words = (text.toLowerCase().replace(/[’']/g, "'").match(/[\p{L}']+/gu) || []);
    var stems = words.map(stem);
    return meanings.some(function (meaning) {
      var parts = meaning.split(/[\s-]+/).filter(function (part) { return !LITTLE.test(part) && part.length > 2; });
      return parts.length > 0 && parts.every(function (part) {
        return english
          ? stems.indexOf(stem(part)) >= 0 || (part.length > 5 && words.some(function (w) { return sameBeginning(stem(w), stem(part)); }))
          : words.some(function (w) { return w === part || sameBeginning(w, part); });
      });
    });
  }

  root.LangWaveHints = function (data) {
    var sets = {};
    ['tu', 'imperative', 'vos', 'voste'].forEach(function (name) { sets[name] = new Set(data[name].split(' ')); });
    var rare = new Map();   // form -> [entry, code]
    data.rare.forEach(function (entry) {
      Object.keys(entry.forms).forEach(function (code) {
        entry.forms[code].split(' ').forEach(function (form) {
          if (!rare.has(form)) { rare.set(form, [entry, Number(code)]); }
        });
      });
    });

    function inEnglish(entry, code, before) {
      if (!entry.verb) { return entry.en[code === 7 ? 1 : 0]; }
      if (code === 0 && /(?:^|\s)(?:vaig|vas|va|vam|vau|van|vares|vàreig|vàrem|vàreu|varen)\s+(?:no\s+)?$/i.test(before)) {
        code = PAST;
      }
      if (code === 5) { return 'will ' + entry.en[0]; }
      if (code === 6) { return 'would ' + entry.en[0]; }
      return entry.en[code];
    }

    // The sentence with the English of the words the model did not know.
    // *results*: what it made of the sentence, {en: ..., uk: ...}.
    function words(source, results) {
      var found = [];
      var out = '';
      var last = 0;
      Array.from(source.normalize('NFC').matchAll(LETTERS)).forEach(function (match) {
        var form = match[0].toLowerCase();
        var hit = rare.get(form);
        var after = source.slice(match.index + form.length);
        if (hit && hit[1] === PARTICIPLE && !AUXILIARY.test(source.slice(0, match.index))) { return; }
        if (!hit || (match.index > 0 && match[0] !== form)) { return; }
        // "burxar-te" and "l'amava": the pronoun would be left hanging.
        if (/^['’-]\p{L}/u.test(after)) { return; }
        var known = Object.keys(results).some(function (lang) {
          return hit[0].known[lang] && present(hit[0].known[lang], results[lang], lang === 'en');
        });
        if (known) { return; }
        var english = inEnglish(hit[0], hit[1], source.slice(0, match.index));
        out += source.slice(last, match.index) + english;
        last = match.index + match[0].length;
        found.push(hit[0].en[0]);
      });
      return found.length ? { text: out + source.slice(last), words: found } : null;
    }

    function taken(found, english, source) {
      return !(LEFT.test(english) && LEFT.test(source)) && found.words.every(function (word) {
        var irregular = data.rare.find(function (entry) { return entry.en[0] === word; }).en;
        return present(irregular, english, true);
      });
    }

    function person(source, from, english) {
      if (from === 'uk') { return UK_TU.test(source) && !UK_YOU.test(source) ? 'tu' : null; }
      if (from === 'fr') { return FR_TU.test(source) && !FR_YOU.test(source) ? 'tu' : null; }
      if (from !== 'ca') { return null; }
      var text = source.normalize('NFC').replace(/si us plau/gi, 'sisplau');
      var forms = (text.toLowerCase().match(LETTERS) || []);
      function said(set) {
        return Array.from(text.matchAll(LETTERS)).some(function (match) {
          return set.has(match[0].toLowerCase()) && (match.index === 0 || match[0] === match[0].toLowerCase()) &&
            !DETERMINER.test(text.slice(0, match.index));
        });
      }
      var tu = CA_TU.test(text) || said(sets.tu);
      var vos = CA_VOS.test(text) || said(sets.vos);
      if (CA_VOSTE.test(text)) { return tu || vos ? null : 'voste'; }
      if (tu || vos) { return tu && vos ? null : (tu ? 'tu' : 'vos'); }
      var first = forms.find(function (form) { return form !== 'sisplau'; });
      // Only a whole sentence: "compra el pa" cut out of one can be "buys".
      if (/^\P{L}*\p{Lu}/u.test(text) && !EN_SUBJECT.test(english)) {
        if (sets.imperative.has(first)) { return 'tu'; }
        if (sets.voste.has(first)) { return 'voste'; }
      }
      return /sisplau/i.test(text) && EN_YOU.test(english) ? 'voste' : null;
    }

    function address(source, from, to, english) {
      if (!CALLED[to]) { return null; }
      var who = person(source, from, english);
      var she = EN_I.test(english) && (from === 'ca' ? woman(CA_I_WOMAN.exec(source)) : from === 'uk' && UK_I_WOMAN.test(source));
      var her = from === 'ca' ? woman(CA_YOU_WOMAN.exec(source)) : from === 'uk' && UK_YOU_WOMAN.test(source);
      if (her || (she && who === 'tu')) {
        who = 'woman';
      } else if (she) {
        who = who ? null : 'women';
      }
      return who && CALLS[who][to] ? { before: CALLS[who][to], to: to } : null;
    }

    // "Hey buddy, " and the sentence; a name keeps its capital letter.
    function addressed(call, english, source) {
      var first = (/^\p{L}+/u.exec(english) || [''])[0];
      var name = !first || /^I$/.test(first) || (first.length > 1 && first === first.toUpperCase()) ||
        source.indexOf(first) > 0 || (source.indexOf(first) === 0 && first.length > 3);
      return call.before + (name ? english : english.charAt(0).toLowerCase() + english.slice(1));
    }

    // The translation without the call, or null when it is not where it was put.
    function strip(call, text, source) {
      var match = CALLED[call.to].exec(text);
      if (!match) { return null; }
      var rest = text.slice(match[0].length);
      if (!rest) { return null; }
      if (/^\P{Ll}*\p{Lu}/u.test(source)) { rest = rest.charAt(0).toUpperCase() + rest.slice(1); }
      // The call can turn a question into a statement.
      if (/\?\s*$/.test(source) && /\.\s*$/.test(rest)) { rest = rest.replace(/\.\s*$/, call.to === 'fr' ? '\u00a0?' : '?'); }
      return rest;
    }

    function again(call, text) {
      return call.to === 'uk' && call.before === CALLS.vos.uk && UK_TU.test(text) && !UK_YOU.test(text)
        ? { before: SECOND, to: call.to } : null;
    }

    return { words: words, taken: taken, address: address, addressed: addressed, strip: strip, again: again };
  };
})(typeof window === 'undefined' ? globalThis : window);
