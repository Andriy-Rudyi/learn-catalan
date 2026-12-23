// El or la? As many nouns as possible in 60 seconds. The clock stands still
// while a mistake is shown, so that there is time to read it.
import { shuffle } from './logic.js';
import { buzz, el, show, t, top } from './page.js';
import { finish, progress } from './store.js';

const SECONDS = 60;
const PAUSE = 1300;

export function gender(data, home) {
  const level = progress.settings.level || 1;
  const nouns = data.words.nouns
    .map(([word, kind, group], i) => ({ word, kind, group, translation: data.own.nouns[i] }))
    .filter((noun) => noun.group === level && noun.translation);
  let queue = shuffle(nouns);
  const mistakes = [];
  let score = 0;
  let answered = 0;
  let end = Date.now() + SECONDS * 1000;
  let waiting = null;
  let noun;

  const clock = el('span', { class: 'clock', 'aria-label': t('seconds') });
  const points = el('span', { class: 'points', 'aria-label': t('score') }, '0');
  const card = el('div', { class: 'noun', 'aria-live': 'polite' });
  const choice = (kind, article, name) => el('button', { class: `article ${kind}`, onclick: () => answer(kind) },
    el('b', { lang: 'ca' }, article), el('small', {}, name));

  function next() {
    waiting = null;
    if (!queue.length) queue = shuffle(nouns);
    noun = queue.pop();
    card.className = 'noun';
    card.replaceChildren(el('p', { class: 'word', lang: 'ca' }, noun.word), el('p', { class: 'note' }, noun.translation));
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
    card.className = 'noun wrong';
    card.firstChild.textContent = `${noun.kind === 'm' ? 'el' : 'la'} ${noun.word}`;
    waiting = setTimeout(next, PAUSE);
  }

  function tick() {
    if (waiting) return;
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    clock.textContent = left;
    if (!left) over();
  }

  function over() {
    // Opening the game and leaving the phone on the table is not playing.
    const record = answered > 0 && finish('gender', score);
    if (record) buzz('success');
    show([
      top(t('gender'), home),
      el('section', { class: 'answer' },
        el('p', { class: 'note' }, record ? t('newBest') : t('timeUp')),
        el('p', { class: 'score' }, String(score)),
        el('div', { class: 'actions' },
          el('button', { class: 'main', onclick: () => gender(data, home) }, t('again')),
          el('button', { onclick: home }, t('home')))),
      mistakes.length
        ? el('section', {}, el('h2', {}, t('mistakes')),
          el('ul', { class: 'words' }, ...[...new Set(mistakes)].map((item) => el('li', {},
            el('b', { lang: 'ca' }, `${item.kind === 'm' ? 'el' : 'la'} ${item.word}`), el('span', {}, item.translation)))))
        : answered > 0 && el('p', { class: 'note centre' }, t('noMistakes')),
    ].filter(Boolean));
  }

  function onKey(event) {
    if (event.key === 'ArrowLeft') answer('m');
    if (event.key === 'ArrowRight') answer('f');
  }

  const timer = setInterval(tick, 200);
  show([
    top(t('gender'), home, el('div', { class: 'state' }, clock, points)),
    card,
    el('div', { class: 'articles' }, choice('m', 'el', t('masculine')), choice('f', 'la', t('feminine'))),
  ], () => {
    clearInterval(timer);
    clearTimeout(waiting);
    document.removeEventListener('keydown', onKey);
  });
  document.addEventListener('keydown', onKey);
  next();
  tick();
}
