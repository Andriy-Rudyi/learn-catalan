// The word of the day: six tries at a word of five letters.
import { FIRST_DAY, LENGTH, TRIES, dailyIndex, isOver, judge, plain, squares } from './logic.js';
import { buzz, el, say, show, t, top } from './page.js';
import { progress, saveDaily, telegram, today } from './store.js';

const ROWS = ['qwertyuiop', 'asdfghjklç', 'zxcvbnm'];
const LINK = 'https://t.me/languages_game';

export function dailyState(data) {
  const day = today();
  const index = dailyIndex(day, data.words.daily.length);
  const [word, example] = data.words.daily[index];
  const [translation, exampleTranslation] = data.own.daily[index];
  const saved = progress.daily?.day === day ? progress.daily : { day, guesses: [], hint: false };
  return { ...saved, word, example, translation, exampleTranslation, over: isOver(saved.guesses, word) };
}

function share(state) {
  const won = state.guesses.includes(plain(state.word));
  const score = `${won ? state.guesses.length : 'X'}/${TRIES}${state.hint ? ' 💡' : ''}`;
  const text = `${t('shareTitle', { n: state.day - FIRST_DAY + 1, score })}\n${squares(state.guesses, state.word)}`;
  if (telegram) {
    telegram.openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(LINK)}&text=${encodeURIComponent(text)}`);
  } else if (navigator.share) {
    navigator.share({ text: `${text}\n${LINK}` }).catch(() => {});
  } else {
    navigator.clipboard?.writeText(`${text}\n${LINK}`).then(() => say(t('copied')), () => {});
  }
}

export function daily(data, home) {
  let state = dailyState(data);
  let typed = '';

  function save(guesses, hint) {
    saveDaily({ day: state.day, guesses, hint }, isOver(guesses, state.word));
    state = { ...state, guesses, hint, over: isOver(guesses, state.word) };
  }

  function press(key) {
    if (state.over) return;
    if (key === 'enter') {
      if (typed.length < LENGTH) return say(t('short'));
      save([...state.guesses, typed], state.hint);
      const won = typed === plain(state.word);
      if (state.over) buzz(won ? 'success' : 'error');
      say(won ? t('won') : judge(typed, state.word)
        .map((mark, i) => `${typed[i].toUpperCase()}: ${t(mark)}`).join(', '), true);
      typed = '';
      return draw(true);
    }
    typed = key === 'erase' ? typed.slice(0, -1) : (typed + key).slice(0, LENGTH);
    return draw();
  }

  function onKey(event) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const key = { Enter: 'enter', Backspace: 'erase' }[event.key] || plain(event.key);
    if (key === 'enter' || key === 'erase' || /^[a-zç]$/.test(key)) {
      event.preventDefault();
      press(key);
    }
  }

  function grid(revealed) {
    const lines = [];
    for (let i = 0; i < TRIES; i += 1) {
      const guess = state.guesses[i];
      const marks = guess ? judge(guess, state.word) : [];
      const letters = guess || (i === state.guesses.length && !state.over ? typed : '');
      lines.push(el('div', { class: `line${revealed && i === state.guesses.length - 1 ? ' new' : ''}` },
        ...Array.from({ length: LENGTH }, (_none, j) => el('span', {
          class: `cell ${marks[j] || (letters[j] ? 'typed' : '')}`,
          'aria-label': marks[j] ? `${letters[j]}: ${t(marks[j])}` : null,
          role: marks[j] ? 'img' : null,
        }, letters[j] || ''))));
    }
    return el('div', { class: 'grid' }, ...lines);
  }

  function keyboard() {
    const known = {};
    for (const guess of state.guesses) {
      judge(guess, state.word).forEach((mark, i) => {
        const better = { none: 0, near: 1, right: 2 };
        if (!(better[known[guess[i]]] >= better[mark])) known[guess[i]] = mark;
      });
    }
    const button = (key, label, name) => el('button', {
      class: `key ${known[key] || ''}${label ? ' wide' : ''}`,
      'aria-label': name || (known[key] ? `${key}: ${t(known[key])}` : key),
      onclick: () => press(key),
    }, label || key);
    return el('div', { class: 'keyboard' }, ...ROWS.map((row, i) => el('div', {},
      i === 2 && button('enter', '↵', t('enter')),
      ...[...row].map((key) => button(key)),
      i === 2 && button('erase', '⌫', t('erase')))));
  }

  function answer() {
    const won = state.guesses.includes(plain(state.word));
    return el('section', { class: 'answer' },
      el('p', { class: 'note' }, won ? t('won') : t('lost')),
      el('p', { class: 'word', lang: 'ca' }, state.word),
      el('p', {}, state.translation),
      state.example && el('p', { class: 'example', lang: 'ca' }, state.example),
      state.exampleTranslation && el('p', { class: 'note' }, state.exampleTranslation),
      el('div', { class: 'actions' },
        el('button', { class: 'main', onclick: () => share(state) }, t('share')),
        el('button', { onclick: home }, t('home'))));
  }

  function draw(revealed = false) {
    const hint = state.hint
      ? el('p', { class: 'hint' }, state.translation)
      : el('button', { class: 'link', onclick: () => { save(state.guesses, true); draw(); } }, t('showHint'));
    show([
      top(t('daily'), home),
      grid(revealed),
      ...(state.over ? [answer()] : [hint, keyboard(), el('p', { class: 'note' }, t('rules'))]),
    ].filter(Boolean), () => document.removeEventListener('keydown', onKey));
    document.addEventListener('keydown', onKey);
  }
  draw();
}
