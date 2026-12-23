// El or la? Der, die or das? As many nouns as possible in 60 seconds. The clock stands still
// while a mistake is shown, so that there is time to read it.
import { LEARNED } from './languages.js';
import { shuffle } from './logic.js';
import { buzz, el, show, t, top } from './page.js';
import { finish, level } from './store.js';

const SECONDS = 60;
const PAUSE = 1300;

// "El чи la?", "Der, die чи das?"
export function genderTitle(code) {
  const articles = Object.values(LEARNED[code].articles);
  const list = `${articles.slice(0, -1).join(', ')} ${t('or')} ${articles.at(-1)}`;
  return t('gender', { list: list[0].toUpperCase() + list.slice(1) });
}

export function gender(data, home) {
  const { code } = data;
  const { articles } = LEARNED[code];
  const kinds = Object.keys(articles);
  const nouns = data.nouns.filter(([_word, _kind, group]) => group === level())
    .map(([word, kind, _group, translation]) => ({ word, kind, translation }));
  let queue = shuffle(nouns);
  const mistakes = [];
  let score = 0;
  let answered = 0;
  let end = Date.now() + SECONDS * 1000;
  let waiting = null;
  let noun;

  const clock = el('span', { class: 'clock', 'aria-label': t('seconds') });
  const points = el('span', { class: 'points', 'aria-label': t('score') }, '0');
  const bar = el('i');
  const card = el('div', { class: 'noun', 'aria-live': 'polite' });
  const choice = (kind) => el('button', { class: 'article', onclick: () => answer(kind) },
    el('b', { lang: code }, articles[kind]), el('small', {}, t(kind)));
  const buttons = Object.fromEntries(kinds.map((kind) => [kind, choice(kind)]));

  function next() {
    waiting = null;
    if (!queue.length) queue = shuffle(nouns);
    noun = queue.pop();
    for (const button of Object.values(buttons)) button.className = 'article';
    card.replaceChildren(el('p', { class: 'word', lang: code }, noun.word), el('p', { class: 'note' }, noun.translation));
  }

  function answer(kind) {
    if (waiting) return;
    answered += 1;
    if (kind === noun.kind) {
      score += 1;
      points.textContent = score;
      next();
      return;
    }
    buzz('error');
    mistakes.push(noun);
    end += PAUSE;
    buttons[kind].classList.add('wrong');
    buttons[noun.kind].classList.add('right');
    card.firstChild.textContent = `${articles[noun.kind]} ${noun.word}`;
    waiting = setTimeout(next, PAUSE);
  }

  function tick() {
    if (waiting) return;
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    clock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
    bar.style.width = `${(left / SECONDS) * 100}%`;
    if (!left) over();
  }

  function over() {
    // Opening the game and leaving the phone on the table is not playing.
    const record = answered > 0 && finish(code, 'gender', score);
    if (record) buzz('success');
    show([
      top(genderTitle(code), home),
      el('section', { class: 'answer' },
        el('p', { class: 'note' }, record ? t('newBest') : t('timeUp')),
        el('p', { class: 'score' }, String(score)),
        el('div', { class: 'actions' },
          el('button', { class: 'main', onclick: () => gender(data, home) }, t('again')),
          el('button', { onclick: home }, t('home')))),
      mistakes.length
        ? el('section', {}, el('h2', {}, t('mistakes')),
          el('ul', { class: 'words' }, ...[...new Set(mistakes)].map((item) => el('li', {},
            el('b', { lang: code }, `${articles[item.kind]} ${item.word}`), el('span', {}, item.translation)))))
        : answered > 0 && el('p', { class: 'note centre' }, t('noMistakes')),
    ].filter(Boolean));
  }

  function onKey(event) {
    if (event.key === 'ArrowLeft') answer(kinds[0]);
    if (event.key === 'ArrowDown' && kinds.length > 2) answer(kinds[1]);
    if (event.key === 'ArrowRight') answer(kinds.at(-1));
  }

  const timer = setInterval(tick, 200);
  show([
    top(genderTitle(code), home, el('div', { class: 'state' }, clock, points)),
    el('div', { class: 'time', 'aria-hidden': 'true' }, bar),
    card,
    el('div', { class: 'articles' }, ...Object.values(buttons)),
  ], () => {
    clearInterval(timer);
    clearTimeout(waiting);
    document.removeEventListener('keydown', onKey);
  });
  document.addEventListener('keydown', onKey);
  next();
  tick();
}
