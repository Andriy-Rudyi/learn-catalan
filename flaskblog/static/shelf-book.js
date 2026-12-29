// The reader of the editors' shelf (templates/admin/shelf_book.html): pages
// as pictures, with the topics, recordings and answers of the page beside them.
(function () {
  var book = JSON.parse(document.getElementById('shelf-book-data').textContent);
  var words = book.words;  // in the language of the page
  var box = document.getElementById('shelf-book');
  var view = document.getElementById('shelf-view');
  var place = document.getElementById('shelf-place');
  var audio = document.getElementById('shelf-audio');
  var lessons = document.getElementById('shelf-lessons');
  var key = document.getElementById('shelf-key');
  var note = document.querySelector('#shelf-notes textarea');
  var contents = document.getElementById('shelf-contents');
  var KEEP = 'shelf:' + book.path;
  var kept = {};
  try { kept = JSON.parse(localStorage.getItem(KEEP)) || {}; } catch (error) {}
  kept.notes = kept.notes || {};   // {first page shown: text}
  kept.open = kept.open || {};     // {panel: whether it is open}
  var page = 1, keyPage = 1;

  function save() {
    try { localStorage.setItem(KEEP, JSON.stringify(kept)); } catch (error) {}
  }
  function within(number, count) { return Math.max(1, Math.min(count, number || 1)); }
  function address(base, number) { return base.replace('/page/0/', '/page/' + number + '/'); }

  // The lesson is on the left (an odd page of the PDF when the cover shifts
  // the numbers by one), its exercises on the right.
  function shown() {
    if (!kept.spread) { return [page]; }
    var left = (page - book.offset) % 2 === 0 ? page : page - 1;
    return [left, left + 1].filter(function (number) { return number >= 1 && number <= book.count; });
  }

  function image(number) {
    var picture = new Image();
    picture.alt = words.page.replace('{number}', number - book.offset);
    picture.draggable = false;
    picture.addEventListener('error', function () { picture.alt = words.failed; });
    picture.src = address(book.page_url, number);
    return picture;
  }

  function topicOf(numbers) {
    var last = numbers[numbers.length - 1], found = -1;
    book.contents.forEach(function (topic, index) { if (topic.page <= last) { found = index; } });
    return found;
  }

  function showAudio(numbers) {
    var tracks = book.tracks.filter(function (track) { return numbers.indexOf(track.page) >= 0; });
    audio.textContent = '';
    audio.hidden = !tracks.length;
    tracks.forEach(function (track) {
      var label = document.createElement('label');
      label.append('🎧 ' + track.number + ' ');
      var player = document.createElement('audio');
      player.controls = true;
      player.preload = 'none';
      player.src = track.url;
      label.append(player);
      audio.append(label);
    });
  }

  function showLessons(topic) {
    lessons.textContent = '';
    lessons.hidden = !(topic && topic.lessons.length);
    if (lessons.hidden) { return; }
    lessons.append(words.lessons + ' ');
    topic.lessons.forEach(function (lesson, index) {
      var link = document.createElement('a');
      link.href = lesson.url;
      link.target = '_blank';
      link.textContent = lesson.title;
      lessons.append(index ? ' · ' : '', link);
    });
  }

  function showKey() {
    if (!key) { return; }
    document.getElementById('shelf-key-place').textContent =
      words.answers.replace('{number}', keyPage).replace('{count}', book.key_count);
    if (!document.getElementById('shelf-answers').hidden) { key.src = address(book.key_url, keyPage); }
  }

  // The answers to the exercises on these pages, or else to the last ones before them.
  function findKey(numbers) {
    var last = numbers[numbers.length - 1];
    if (numbers.length === 1) { last += 1; }   // a lesson page: its exercises come next
    var here = book.answers.filter(function (row) { return row[0] >= numbers[0] && row[0] <= last; })[0];
    var before = book.answers.filter(function (row) { return row[0] < numbers[0]; }).pop();
    var row = here || before;
    if (row) { keyPage = row[1]; }
  }

  function show(number, quiet) {
    page = within(number, book.count);
    var numbers = shown();
    kept.page = page;
    kept.label = numbers[0] - book.offset;
    save();
    view.textContent = '';
    numbers.forEach(function (each) { view.append(image(each)); });
    view.scrollTop = 0;
    view.scrollLeft = 0;
    place.value = page - book.offset;
    if (!quiet) { history.replaceState(null, '', '#' + page); }
    showAudio(numbers);
    var current = topicOf(numbers);
    showLessons(book.contents[current]);
    if (contents) {
      contents.querySelectorAll('a').forEach(function (link, index) {
        link.classList.toggle('current', index === current);
        if (index === current) {
          link.setAttribute('aria-current', 'true');
          if (!contents.hidden) { contents.scrollTop = link.offsetTop - contents.clientHeight / 3; }
        } else { link.removeAttribute('aria-current'); }
      });
    }
    note.value = kept.notes[numbers[0]] || '';
    findKey(numbers);
    showKey();
    var next = numbers[numbers.length - 1] + 1;
    if (next <= book.count) { new Image().src = address(book.page_url, next); }
  }

  function turn(step) {
    var numbers = shown();
    var next = step > 0 ? numbers[numbers.length - 1] + 1 : numbers[0] - numbers.length;
    if (next > book.count || numbers[0] + step < 1) { return; }
    show(next);
    if (view.getBoundingClientRect().top < 0) { view.scrollIntoView(); }   // a phone scrolls the whole page
  }

  function zoom(change) {
    kept.zoom = Math.max(50, Math.min(300, (kept.zoom || 100) + change));
    save();
    box.style.setProperty('--shelf-zoom', kept.zoom / 100);
  }

  function toggle(name, open) {
    var panel = document.getElementById('shelf-' + name);
    var button = box.querySelector('[data-do="' + name + '"]');
    if (!panel || !button) { return; }
    panel.hidden = open === undefined ? !panel.hidden : !open;
    button.setAttribute('aria-expanded', String(!panel.hidden));
    button.classList.toggle('active', !panel.hidden);
    kept.open[name] = !panel.hidden;
    save();
    if (name === 'answers') { showKey(); }
  }

  function spread(on) {
    kept.spread = on;
    var button = box.querySelector('[data-do="spread"]');
    button.setAttribute('aria-pressed', String(on));
    button.classList.toggle('active', on);
    box.classList.toggle('spread', on);
  }

  var actions = {
    back: function () { turn(-1); },
    on: function () { turn(1); },
    smaller: function () { zoom(-20); },
    larger: function () { zoom(20); },
    spread: function () { spread(!kept.spread); show(page); },
    contents: function () { toggle('contents'); show(page); },
    answers: function () {
      toggle('answers');
      // Two pages, the answers and the contents are too much for most screens.
      if (kept.open.answers && window.innerWidth < 1800) { toggle('contents', false); }
    },
    notes: function () { toggle('notes'); },
    'key-back': function () { keyPage = within(keyPage - 1, book.key_count); showKey(); },
    'key-on': function () { keyPage = within(keyPage + 1, book.key_count); showKey(); }
  };
  box.addEventListener('click', function (event) {
    var button = event.target.closest('[data-do]');
    if (button) { actions[button.dataset.do](); return; }
    var link = event.target.closest('[data-page]');
    if (link) {
      event.preventDefault();
      if (narrow()) { toggle('contents', false); }
      show(Number(link.dataset.page));
    }
  });
  place.addEventListener('change', function () { show(Number(place.value) + book.offset); });
  note.addEventListener('input', function () {
    var first = shown()[0];
    if (note.value) { kept.notes[first] = note.value; } else { delete kept.notes[first]; }
    save();
  });
  document.addEventListener('keydown', function (event) {
    if (event.target.closest('input, textarea, audio') || event.altKey || event.ctrlKey || event.metaKey) { return; }
    if (event.key === 'ArrowLeft') { turn(-1); }
    if (event.key === 'ArrowRight') { turn(1); }
  });

  // A swipe turns the page while it is not enlarged (then a finger moves it).
  var start = null;
  view.addEventListener('touchstart', function (event) {
    start = event.touches.length === 1 ? event.touches[0] : null;
  }, {passive: true});
  view.addEventListener('touchend', function (event) {
    var end = event.changedTouches[0];
    if (!start || event.touches.length || view.scrollWidth > view.clientWidth + 2 ||
        (window.visualViewport && window.visualViewport.scale > 1.05)) { return; }
    var across = end.clientX - start.clientX, down = end.clientY - start.clientY;
    if (Math.abs(across) > 60 && Math.abs(across) > 2 * Math.abs(down)) { turn(across < 0 ? 1 : -1); }
  }, {passive: true});

  if (contents) {
    contents.querySelector('input').addEventListener('input', function () {
      var wanted = this.value.trim().toLowerCase();
      contents.querySelectorAll('li').forEach(function (item) {
        item.hidden = item.textContent.toLowerCase().indexOf(wanted) < 0;
      });
    });
  }

  function narrow() { return window.matchMedia('(max-width: 900px)').matches; }
  zoom(0);
  spread(kept.spread === undefined ? !narrow() : kept.spread);
  toggle('contents', !narrow() && kept.open.contents !== false);
  toggle('answers', Boolean(kept.open.answers));
  toggle('notes', Boolean(kept.open.notes));
  window.addEventListener('hashchange', function () { show(Number(location.hash.slice(1)), true); });
  show(Number(location.hash.slice(1)) || kept.page || 1, true);
})();
