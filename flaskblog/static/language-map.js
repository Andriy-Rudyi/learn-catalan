/* The map of /admin/map/ (templates/admin/map.html): colours every place by
   what is ready for the language chosen, zooms, and shows a place's details.
   The outlines are static/language-map.json, the rest is in #map-data. */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var DOT = 4.5;      // the radius of a small place's dot, in pixels
  var CLOSEST = 400;  // the narrowest view, in units of the map
  var svg = document.getElementById('language-map');
  var data = JSON.parse(document.getElementById('map-data').textContent);
  var tip = document.getElementById('map-tip');
  var details = document.getElementById('map-details');
  var varieties = {};
  var shapes = {};   // place -> {nodes, dot, box}
  var lang = '', chosen = null, map = null, view = null;

  data.languages.forEach(function (language) {
    language.varieties.forEach(function (variety) {
      varieties[variety.key] = { language: language, variety: variety };
    });
  });

  function spoken(id) {
    return data.places[id].speaks.map(function (key) { return varieties[key]; }).filter(function (item) {
      return !lang || item.language.code === lang;
    });
  }

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function draw(tag, attributes) {
    var node = document.createElementNS(NS, tag);
    Object.keys(attributes).forEach(function (name) { node.setAttribute(name, attributes[name]); });
    svg.appendChild(node);
    return node;
  }

  function paint() {
    var counts = {};
    Object.keys(shapes).forEach(function (id) {
      var found = spoken(id);
      var level = Math.max.apply(null, found.map(function (item) { return item.variety.level; }));
      if (found.length) counts[level] = (counts[level] || 0) + 1;
      shapes[id].nodes.forEach(function (node) {
        node.setAttribute('class', 'map-area' + (found.length ? ' level-' + level : ' other') +
          (id === chosen ? ' chosen' : ''));
      });
    });
    document.querySelectorAll('.map-language').forEach(function (button) {
      button.setAttribute('aria-pressed', String(button.dataset.lang === lang));
    });
    document.querySelectorAll('.map-card').forEach(function (card) {
      card.hidden = Boolean(lang) && card.dataset.lang !== lang;
    });
    // How many places of each colour are on the map now.
    document.querySelectorAll('.map-legend li').forEach(function (row) {
      row.hidden = !counts[row.dataset.level];
      row.querySelector('b').textContent = counts[row.dataset.level] || '';
    });
  }

  /* -- the view: [x, y, width, height], always of the frame's shape -- */

  function show(box) {
    var frame = svg.getBoundingClientRect();
    if (!frame.width || !frame.height) return;  // the window is being closed or hidden
    var ratio = frame.height / frame.width;
    var width = Math.max(box[2], box[3] / ratio, CLOSEST);
    // Never wider than what shows the whole map.
    width = Math.min(width, Math.max(map.size[0], map.size[1] / ratio));
    var height = width * ratio;
    var x = box[0] + box[2] / 2 - width / 2, y = box[1] + box[3] / 2 - height / 2;
    x = width >= map.size[0] ? (map.size[0] - width) / 2 : Math.min(Math.max(x, 0), map.size[0] - width);
    y = height >= map.size[1] ? (map.size[1] - height) / 2 : Math.min(Math.max(y, 0), map.size[1] - height);
    view = [x, y, width, height];
    svg.setAttribute('viewBox', view.join(' '));
    var unit = width / frame.width;
    Object.keys(shapes).forEach(function (id) {
      var shape = shapes[id];
      if (!shape.dot) return;
      shape.dot.setAttribute('r', DOT * unit);
      // Once the place itself can be seen, its dot would only cover it.
      shape.dot.style.display = shape.size > 4 * DOT * unit ? 'none' : '';
    });
    // At the world's scale a finger scrolls the page; closer, it moves the map.
    svg.style.touchAction = width < map.size[0] * 0.9 ? 'none' : 'pan-y';
  }

  /* Glide to a box, so that one sees where on the map it is. */
  var flight = 0;

  function fly(box) {
    var from = view, start = null;
    cancelAnimationFrame(flight);
    show(box);
    var to = view;
    if (!from || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    show(from);
    flight = requestAnimationFrame(function step(now) {
      start = start || now;
      var t = Math.min((now - start) / 450, 1), eased = 1 - Math.pow(1 - t, 3);
      show(from.map(function (value, i) { return value + (to[i] - value) * eased; }));
      if (t < 1) flight = requestAnimationFrame(step);
    });
  }

  function zoom(factor, x, y) {
    if (x === undefined) { x = view[0] + view[2] / 2; y = view[1] + view[3] / 2; }
    factor = Math.max(factor, CLOSEST / view[2]);
    show([x - (x - view[0]) * factor, y - (y - view[1]) * factor, view[2] * factor, view[3] * factor]);
  }

  function at(event) {
    var frame = svg.getBoundingClientRect();
    return [view[0] + (event.clientX - frame.left) / frame.width * view[2],
            view[1] + (event.clientY - frame.top) / frame.height * view[3]];
  }

  /* -- the panel: a place, or the whole of what is on the map -- */

  function row(name, end, options) {
    options = options || {};
    var item = make('li');
    var line = make(options.press ? 'button' : 'div', 'map-row ' + (options.state || ''));
    if (options.press) { line.type = 'button'; line.addEventListener('click', options.press); }
    if (options.level !== undefined) line.appendChild(make('span', 'map-swatch level-' + options.level));
    var text = make(options.url ? 'a' : 'span', '', name);
    if (options.url) text.href = options.url;
    if (options.note) text.appendChild(make('small', '', options.note));
    line.appendChild(text);
    if (end) line.appendChild(make('span', 'end', typeof end === 'number' ? end.toLocaleString('uk') : end));
    item.appendChild(line);
    return item;
  }

  function list(title, rows) {
    details.appendChild(make('h4', '', title));
    var node = make('ul');
    rows.forEach(function (item) { node.appendChild(item); });
    details.appendChild(node);
  }

  function parts(language) {
    list('Загальний курс мови', language.parts.map(function (part) {
      var ready = part.state === 'ready';
      return row(part.name, part.state === 'off' ? 'вимкнено' : ready ? part.count || '✓' : 'ще немає',
        { url: ready && part.url, state: part.state });
    }));
  }

  function own(title, variety, items) {
    // The variety the site teaches needs no words or lessons set apart.
    if (variety.base && !items.length) return;
    list(title, items.length ? items.map(function (item) { return row(item.name, item.count, { url: item.url }); })
      : [row('Ще немає', '', { state: 'none' })]);
  }

  function overview() {
    var language = data.languages.filter(function (item) { return item.code === lang; })[0];
    details.textContent = '';
    details.scrollTop = 0;
    details.appendChild(make('h2', '', language ? language.name : 'Що означають кольори'));
    if (!language) {
      var node = make('ul');
      data.legend.forEach(function (item) { node.appendChild(row(item.name, '', { level: item.level, note: item.text })); });
      details.appendChild(node);
      details.appendChild(make('p', 'text-muted mt-3', 'Натисніть місце на карті, щоб побачити його слова, уроки й частини курсу. ' +
        'Рухайте карту мишкою або пальцем, наближайте кнопками чи Ctrl і коліщатком.'));
      return;
    }
    list('Різновиди', language.varieties.map(function (variety) {
      var place = Object.keys(data.places).filter(function (id) { return data.places[id].speaks.indexOf(variety.key) >= 0; })[0];
      return row(variety.name, data.levels[variety.level], { level: variety.level, press: function () { visit(place); } });
    }));
    parts(language);
  }

  function describe(id) {
    details.textContent = '';
    details.scrollTop = 0;
    var back = make('button', 'map-back', '← ' + (lang ? 'Уся мова' : 'Усі мови'));
    back.type = 'button';
    back.addEventListener('click', function () { chosen = null; overview(); paint(); });
    details.appendChild(back);
    details.appendChild(make('h2', '', data.places[id].name));
    spoken(id).forEach(function (item) {
      var variety = item.variety;
      details.appendChild(make('h3', '', item.language.name + ' · ' + variety.name));
      var state = make('p', 'map-pill');
      state.appendChild(make('span', 'map-swatch level-' + variety.level));
      state.appendChild(document.createTextNode(variety.base ? 'Основний різновид сайту' : data.levels[variety.level]));
      details.appendChild(state);
      if (variety.note) details.appendChild(make('p', 'small text-muted', variety.note));
      own('Місцеві слова у словнику', variety, variety.words);
      own('Уроки про цей різновид', variety, variety.lessons);
      parts(item.language);
    });
  }

  function choose(id) {
    chosen = id;
    describe(id);
    paint();
  }

  /* Choose a place and bring it to the middle of the map. */
  function visit(id) {
    var box = shapes[id].box, room = Math.max(box.width, box.height, 700);
    choose(id);
    fly([box.x + box.width / 2 - room, box.y + box.height / 2 - room, 2 * room, 2 * room]);
  }

  function pick(code) {
    lang = code;
    chosen = null;
    overview();
    paint();
    // One language: its table at once; all of them: only their names.
    document.querySelectorAll('.map-card').forEach(function (card) { card.open = card.dataset.lang === code; });
    fly(map.views[code] || map.views.world);
  }

  /* -- the pointer: one drags, two pinch, a press without moving chooses -- */

  var pointers = {}, moved = false, pressed = null;

  function hideTip() { tip.hidden = true; }

  function placeOf(event) {
    var id = event.target.getAttribute && event.target.getAttribute('data-place');
    return id && spoken(id).length ? id : null;
  }

  function showTip(event) {
    var id = event.pointerType === 'mouse' && !Object.keys(pointers).length && placeOf(event);
    if (!id) return hideTip();
    tip.textContent = '';
    tip.appendChild(make('strong', '', data.places[id].name));
    spoken(id).forEach(function (item) {
      var row = make('div');
      row.appendChild(make('span', 'map-swatch level-' + item.variety.level));
      row.appendChild(document.createTextNode(' ' + item.language.name + ', ' + item.variety.name + ': ' +
        data.levels[item.variety.level]));
      tip.appendChild(row);
    });
    tip.hidden = false;
    var frame = svg.getBoundingClientRect();
    var x = event.clientX - frame.left + 14, y = event.clientY - frame.top + 14;
    tip.style.left = Math.max(0, Math.min(x, frame.width - tip.offsetWidth)) + 'px';
    tip.style.top = (y + tip.offsetHeight > frame.height ? Math.max(0, y - tip.offsetHeight - 28) : y) + 'px';
  }

  function listen() {
    svg.addEventListener('pointerdown', function (event) {
      if (event.button) return;
      cancelAnimationFrame(flight);
      if (!Object.keys(pointers).length) { moved = false; pressed = placeOf(event); }
      pointers[event.pointerId] = [event.clientX, event.clientY];
      hideTip();
    });
    window.addEventListener('pointermove', function (event) {
      var last = pointers[event.pointerId];
      if (!last) return;
      var ids = Object.keys(pointers), unit = view[2] / svg.getBoundingClientRect().width;
      var dx = event.clientX - last[0], dy = event.clientY - last[1];
      if (!moved && ids.length === 1 && Math.abs(dx) + Math.abs(dy) < 5) return;
      moved = true;
      if (ids.length === 2) {
        var other = pointers[ids[0] === String(event.pointerId) ? ids[1] : ids[0]];
        var before = Math.hypot(last[0] - other[0], last[1] - other[1]);
        var after = Math.hypot(event.clientX - other[0], event.clientY - other[1]);
        var middle = at({ clientX: (event.clientX + other[0]) / 2, clientY: (event.clientY + other[1]) / 2 });
        if (before && after) zoom(before / after, middle[0], middle[1]);
      } else {
        show([view[0] - dx * unit, view[1] - dy * unit, view[2], view[3]]);
      }
      pointers[event.pointerId] = [event.clientX, event.clientY];
    });
    window.addEventListener('pointerup', function (event) {
      if (!pointers[event.pointerId]) return;
      delete pointers[event.pointerId];
      if (!moved && pressed) choose(pressed);
      pressed = null;
    });
    window.addEventListener('pointercancel', function (event) { delete pointers[event.pointerId]; });
    svg.addEventListener('pointermove', showTip);
    svg.addEventListener('pointerleave', hideTip);
    // The plain wheel scrolls the page; with Ctrl (or a touchpad pinch) it zooms.
    svg.addEventListener('wheel', function (event) {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      var point = at(event);
      zoom(Math.exp(Math.max(-50, Math.min(50, event.deltaY)) / 150), point[0], point[1]);
    }, { passive: false });
    window.addEventListener('resize', function () { show(view); });
    document.querySelectorAll('[data-zoom]').forEach(function (button) {
      button.addEventListener('click', function () { zoom(button.dataset.zoom === 'in' ? 0.6 : 1 / 0.6); });
    });
    document.querySelectorAll('[data-view]').forEach(function (button) {
      button.addEventListener('click', function () { fly(map.views[button.dataset.view]); });
    });
    document.querySelectorAll('.map-language').forEach(function (button) {
      button.addEventListener('click', function () { pick(button.dataset.lang); });
    });
    document.querySelectorAll('.map-place').forEach(function (button) {
      button.addEventListener('click', function () {
        visit(button.dataset.place);
        svg.parentNode.scrollIntoView({ block: 'center' });
      });
    });
  }

  fetch(svg.dataset.src).then(function (response) {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }).then(function (loaded) {
    map = loaded;
    draw('path', { d: map.land, 'class': 'map-area other' });
    Object.keys(data.places).forEach(function (id) {
      var place = map.places[id];
      if (place && place.d) shapes[id] = { nodes: [draw('path', { d: place.d, 'data-place': id })] };
    });
    // The dots last, above every outline.
    Object.keys(data.places).forEach(function (id) {
      var place = map.places[id];
      if (!place || !place.at) return;
      var shape = shapes[id] = shapes[id] || { nodes: [] };
      shape.dot = draw('circle', { cx: place.at[0], cy: place.at[1], r: 1, 'data-place': id });
      shape.nodes.push(shape.dot);
    });
    Object.keys(shapes).forEach(function (id) {
      var shape = shapes[id];
      shape.box = shape.nodes[0].getBBox();
      shape.size = shape.nodes[0] === shape.dot ? 0 : Math.max(shape.box.width, shape.box.height);
    });
    overview();
    paint();
    show(map.views.world);
    listen();
  }).catch(function () {
    tip.textContent = 'Карта не завантажилася. Оновіть сторінку; усе, що на ній, є в таблиці нижче.';
    tip.hidden = false;
  });
}());
