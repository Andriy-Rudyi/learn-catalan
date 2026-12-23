// The rules of the games, without the page, so that the tests can run them.

export const TRIES = 6;
export const LENGTH = 5;
// The day of the first word (see dayNumber in progress.js): 23 December 2026.
export const FIRST_DAY = 20810;

// Letters as the keyboard has them: accents do not count, "ç" is a letter.
export function plain(word) {
  return word.toLowerCase().split('ç')
    .map((part) => part.normalize('NFD').replace(/[\u0300-\u036f]/g, '')).join('ç');
}

export function dailyIndex(day, count) {
  return (((day - FIRST_DAY) % count) + count) % count;
}

// For each letter: 'right' (in its place), 'near' (elsewhere) or 'none'. A
// letter is "near" only as many times as the answer still has it.
export function judge(guess, answer) {
  const target = [...plain(answer)];
  const letters = [...guess];
  const marks = letters.map((letter, i) => (letter === target[i] ? 'right' : 'none'));
  const left = target.filter((_letter, i) => marks[i] !== 'right');
  letters.forEach((letter, i) => {
    const found = marks[i] === 'right' ? -1 : left.indexOf(letter);
    if (found >= 0) {
      marks[i] = 'near';
      left.splice(found, 1);
    }
  });
  return marks;
}

export function isOver(guesses, answer) {
  return guesses.length >= TRIES || guesses.includes(plain(answer));
}

// The coloured squares a player can share: the word itself is not in them.
export function squares(guesses, answer) {
  const signs = { right: '🟩', near: '🟨', none: '⬜' };
  return guesses.map((guess) => judge(guess, answer).map((mark) => signs[mark]).join('')).join('\n');
}

export function shuffle(items, random = Math.random) {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// "El gat dorm al sofà." → first word, the others in order, the final sign.
export function splitSentence(text) {
  const words = text.slice(0, -1).split(' ');
  return { first: words[0], rest: words.slice(1), end: text.slice(-1) };
}

// The words to put in order, mixed so that they are not already right.
export function mixed(rest, random = Math.random) {
  if (new Set(rest).size < 2) return [...rest];
  let out;
  do out = shuffle(rest, random); while (out.every((word, i) => word === rest[i]));
  return out;
}
