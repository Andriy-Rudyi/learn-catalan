// The quick games: as many answers as possible in 60 seconds, two or three
// buttons. The clock stands still while a mistake is shown, so that there is
// time to read it.
import { challengeButton, verdict } from './duel.js';
import { seeded, shuffle } from './logic.js';
import { buzz, el, show, t, top } from './page.js';
import { finish } from './store.js';

const SECONDS = 60;
const PAUSE = 1300;

// A question: { word, translation, prompt?, choices, right, answer }, where a
// choice is { text, label? }, `right` is the text of one of them, and `answer`
// is shown after a mistake and in the list at the end. `round` is { level,
// seed, rival? }: the seed puts the questions in order, `rival` is the score to
// beat in a duel. `again` starts another round.
export function quick({ code, game, title, questions, pause = PAUSE, round, again, home }) {
  let queue = seeded(questions, round.seed, ({ prompt = '', word }) => prompt + word);
  const mistakes = [];
  let score = 0;
  let answered = 0;
  let end = Date.now() + SECONDS * 1000;
  let waiting = null;
  let question;
  let buttons;

  const clock = el('span', { class: 'clock', 'aria-label': t('seconds') });
  const points = el('span', { class: 'points', 'aria-label': t('score') }, '0');
  const bar = el('i');
  const card = el('div', { class: 'noun', 'aria-live': 'polite' });
  // Words of any length stand one under another, short labelled ones in a row.
  const choices = el('div', { class: `articles${questions[0].choices[0].label ? '' : ' rows'}` });

  function next() {
    waiting = null;
    if (!queue.length) queue = shuffle(questions);
    question = queue.shift();
    buttons = question.choices.map(({ text, label }) => el('button', { class: 'article', onclick: () => answer(text) },
      el('b', { lang: code }, text), label && el('small', {}, label)));
    choices.replaceChildren(...buttons);
    card.replaceChildren(
      question.prompt ? el('p', { class: 'prompt', lang: code }, question.prompt) : '',
      el('p', { class: 'word', lang: code }, question.word),
      question.translation ? el('p', { class: 'note' }, question.translation) : '');
  }

  function answer(text) {
    if (waiting) return;
    answered += 1;
    if (text === question.right) {
      score += 1;
      points.textContent = score;
      next();
      return;
    }
    buzz('error');
    mistakes.push(question);
    end += pause;
    question.choices.forEach((choice, i) => {
      if (choice.text === text) buttons[i].classList.add('wrong');
      if (choice.text === question.right) buttons[i].classList.add('right');
    });
    const word = card.querySelector('.word');
    word.textContent = question.answer;
    word.classList.toggle('long', question.answer.length > 16);
    waiting = setTimeout(next, pause);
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
    const record = answered > 0 && finish(code, game, round.level, score);
    if (record) buzz('success');
    const learn = new Map(mistakes.map((item) => [item.answer, item.translation]));
    show([
      top(title, home),
      el('section', { class: 'answer' },
        el('p', { class: 'note' }, record ? t('newBest') : t('timeUp')),
        el('p', { class: 'score' }, String(score)),
        answered > 0 && verdict(score, round),
        el('div', { class: 'actions' },
          el('button', { class: 'main', onclick: again }, t('again')),
          el('button', { onclick: home }, t('home')),
          answered > 0 && challengeButton({ code, game, title, round, score }))),
      mistakes.length
        ? el('section', {}, el('h2', {}, t('mistakes')),
          el('ul', { class: 'words' }, ...[...learn].map(([text, translation]) => el('li', {},
            el('b', { lang: code }, text), translation && el('span', {}, translation)))))
        : answered > 0 && el('p', { class: 'note centre' }, t('noMistakes')),
    ].filter(Boolean));
  }

  function onKey(event) {
    const { choices: list } = question;
    if (event.key === 'ArrowLeft') answer(list[0].text);
    if (event.key === 'ArrowDown' && list.length > 2) answer(list[1].text);
    if (event.key === 'ArrowRight') answer(list.at(-1).text);
  }

  const timer = setInterval(tick, 200);
  show([
    top(title, home, el('div', { class: 'state' }, clock, points)),
    el('div', { class: 'time', 'aria-hidden': 'true' }, bar),
    card,
    choices,
  ], () => {
    clearInterval(timer);
    clearTimeout(waiting);
    document.removeEventListener('keydown', onKey);
  });
  document.addEventListener('keydown', onKey);
  next();
  tick();
}
