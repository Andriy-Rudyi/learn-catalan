// The word of the day: six tries at a word of five letters. After it one may go
// on with other words, as many as one likes.
import { LEARNED } from './languages.js';
import { FIRST_DAY, LENGTH, TRIES, dailyIndex, isKnown, isOver, judge, nextHint, plain, seeded, squares } from './logic.js';
import { buzz, el, languageName, say, shareText, show, t, top } from './page.js';
import { progress, saveWord, today } from './store.js';

function withWord(data, game, line) {
  const [word, example, translation, exampleTranslation] = line;
  const answer = plain(word, LEARNED[data.code].rows);
  return { game, word, answer, example, translation, exampleTranslation, over: isOver(game.guesses, answer) };
}

export function dailyState(data) {
  const day = today();
  const last = progress.daily[data.code];
  const game = last?.day === day ? last : { day, guesses: [], hints: [] };
  return withWord(data, game, data.daily[dailyIndex(day, data.daily.length)]);
}

// The word after the word of the day: the one not finished yet, or a new one.
// They are the same words in an order of their own, so none comes back until
// all have been played.
function moreState(data) {
  const lines = seeded(data.daily, 'more', ([word]) => word);
  const at = (game) => withWord(data, game, lines[game.n % lines.length]);
  const last = progress.more[data.code];
  if (last && !at(last).over) return at(last);
  const next = (n) => at({ n, guesses: [], hints: [] });
  const state = next(last ? last.n + 1 : 0);
  return state.word === dailyState(data).word ? next(state.game.n + 1) : state;
}

function share(state, code) {
  const { day, guesses, hints } = state.game;
  const score = `${guesses.includes(state.answer) ? guesses.length : 'X'}/${TRIES}${hints.length ? ` 💡${hints.length}` : ''}`;
  const title = t(day ? 'shareTitle' : 'shareMore', { language: languageName(code), n: day - FIRST_DAY + 1, score });
  const text = `${title}\n${squares(guesses, state.answer)}`;
  shareText(text, 'https://t.me/languages_game');
}

// `known` are the words that count as a guess (isKnown), `more` is true for a
// word after the word of the day.
export function daily(data, known, home, more = false) {
  const { code } = data;
  const { rows, accents } = LEARNED[code];
  let state = more ? moreState(data) : dailyState(data);
  let typed = '';

  function save(changed) {
    const game = { ...state.game, ...changed };
    const over = isOver(game.guesses, state.answer);
    saveWord(more ? 'more' : 'daily', code, game, over);
    state = { ...state, game, over };
  }

  function hint() {
    const place = nextHint(state.answer, state.game.guesses, state.game.hints);
    save({ hints: [...state.game.hints, place] });
    draw();
    say(`${place + 1}: ${state.answer[place].toUpperCase()}`, true);
  }

  function press(key) {
    if (state.over) return;
    if (key === 'enter') {
      if (typed.length < LENGTH) return say(t('short'));
      if (!isKnown(known, typed)) return say(t('unknownWord'));
      save({ guesses: [...state.game.guesses, typed] });
      const won = typed === state.answer;
      if (state.over) buzz(won ? 'success' : 'error');
      say(won ? t('won') : judge(typed, state.answer)
        .map((mark, i) => `${typed[i].toUpperCase()}: ${t(mark)}`).join(', '), true);
      typed = '';
      return draw(true);
    }
    typed = key === 'erase' ? typed.slice(0, -1) : (typed + key).slice(0, LENGTH);
    return draw();
  }

  function onKey(event) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const key = { Enter: 'enter', Backspace: 'erase' }[event.key] || plain(event.key, rows);
    if (key === 'enter' || key === 'erase' || (key.length === 1 && rows.join('').includes(key))) {
      event.preventDefault();
      press(key);
    }
  }

  function grid(revealed) {
    const { guesses, hints } = state.game;
    const lines = [];
    for (let i = 0; i < TRIES; i += 1) {
      const guess = guesses[i];
      const marks = guess ? judge(guess, state.answer) : [];
      const current = i === guesses.length && !state.over;
      const letters = guess || (current ? typed : '');
      const shown = (j) => current && !letters[j] && hints.includes(j);
      lines.push(el('div', { class: `line${revealed && i === guesses.length - 1 ? ' new' : ''}` },
        ...Array.from({ length: LENGTH }, (_none, j) => el('span', {
          class: `cell ${marks[j] || (letters[j] ? 'typed' : shown(j) ? 'hinted' : '')}`,
          'aria-label': marks[j] ? `${letters[j]}: ${t(marks[j])}` : null,
          role: marks[j] ? 'img' : null,
        }, letters[j] || (shown(j) ? state.answer[j] : '')))));
    }
    return el('div', { class: 'grid' }, ...lines);
  }

  function keyboard() {
    const marked = {};
    for (const guess of state.game.guesses) {
      judge(guess, state.answer).forEach((mark, i) => {
        const better = { none: 0, near: 1, right: 2 };
        if (!(better[marked[guess[i]]] >= better[mark])) marked[guess[i]] = mark;
      });
    }
    for (const place of state.game.hints) marked[state.answer[place]] = 'right';
    const button = (key, label, name) => el('button', {
      class: `key ${marked[key] || ''}${label ? ' wide' : ''}`,
      'aria-label': name || (marked[key] ? `${key}: ${t(marked[key])}` : key),
      onclick: () => press(key),
    }, label || key);
    return el('div', { class: 'keyboard' }, ...rows.map((row, i) => el('div', {},
      i === 2 && button('enter', '↵', t('enter')),
      ...[...row].map((key) => button(key)),
      i === 2 && button('erase', '⌫', t('erase')))));
  }

  function answer() {
    const won = state.game.guesses.includes(state.answer);
    return el('section', { class: 'answer' },
      el('p', { class: 'note' }, won ? t('won') : t('lost')),
      el('p', { class: 'word', lang: code }, state.word),
      state.translation && el('p', {}, state.translation),
      state.example && el('p', { class: 'example', lang: code }, state.example),
      state.exampleTranslation && el('p', { class: 'note' }, state.exampleTranslation),
      el('div', { class: 'actions' },
        el('button', { class: 'main', onclick: () => daily(data, known, home, true) }, t('anotherWord')),
        el('button', { onclick: home }, t('home')),
        el('button', { class: 'wide', onclick: () => share(state, code) }, t('share'))));
  }

  function draw(revealed = false) {
    const { guesses, hints } = state.game;
    const hintLeft = nextHint(state.answer, guesses, hints) !== undefined;
    show([
      top(t(more ? 'anotherWord' : 'daily'), home),
      grid(revealed),
      ...(state.over ? [answer()] : [
        el('button', { class: 'link', disabled: !hintLeft, onclick: hint }, t('showHint')),
        keyboard(),
        el('p', { class: 'note' }, t('rules'), accents ? ` ${t('accents', { from: accents[0], to: accents[1] })}` : '')]),
    ].filter(Boolean), () => document.removeEventListener('keydown', onKey));
    document.addEventListener('keydown', onKey);
  }
  draw();
}
