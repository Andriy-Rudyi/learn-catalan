// The rules of the games, without the page, so that the tests can run them.

export const TRIES = 6;
export const LENGTH = 5;
// The day of the first word (see dayNumber in progress.js): 23 December 2026.
export const FIRST_DAY = 20810;

// A word in the letters of a keyboard: accents do not count, except in a
// letter that has a key of its own (ç, ñ, ä).
export function plain(word, rows) {
  const keys = rows.join('');
  return [...word.toLowerCase().normalize('NFC')]
    .map((letter) => (keys.includes(letter) ? letter : letter.normalize('NFD')[0])).join('');
}

export function dailyIndex(day, count) {
  return (((day - FIRST_DAY) % count) + count) % count;
}

// For each letter: 'right' (in its place), 'near' (elsewhere) or 'none'. A
// letter is "near" only as many times as the answer still has it. Here and
// below the answer is a plain() word.
export function judge(guess, answer) {
  const target = [...answer];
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
  return guesses.length >= TRIES || guesses.includes(answer);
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

// Mixed too, but the same way for everyone with the same seed, whatever is
// missing from the list (a page in another language may have fewer words).
export function seeded(items, seed, key) {
  const place = (item) => {
    let hash = 2166136261; // FNV-1a
    for (const letter of seed + key(item)) hash = Math.imul(hash ^ letter.codePointAt(0), 16777619);
    hash = Math.imul(hash ^ (hash >>> 15), 2246822507); // spreads the last letters
    return (hash ^ (hash >>> 13)) >>> 0;
  };
  return items.map((item) => [place(item), item]).sort(([a], [b]) => a - b).map(([, item]) => item);
}

// "El gat dorm al sofà." → first word, the others in order, the final sign
// (in French with the space before it).
export function splitSentence(text) {
  const [, words, end] = text.match(/^(.*?)(\s*[.?!])$/);
  const [first, ...rest] = words.split(' ');
  return { first, rest, end };
}

// The words to put in order, mixed so that they are not already right.
export function mixed(rest, random = Math.random) {
  if (new Set(rest).size < 2) return [...rest];
  let out;
  do out = shuffle(rest, random); while (out.every((word, i) => word === rest[i]));
  return out;
}

// The two questions about an English irregular verb: its three different forms
// to choose from, or its form and the likeliest mistakes.
export function verbQuestions([base, past, participle, wrong, _group, translation]) {
  return [['yesterday …', past, participle], ['have …', participle, past]].map(([prompt, right, other]) => ({
    word: base,
    translation,
    prompt,
    choices: [...new Set([right, other, ...wrong])].slice(0, 3),
    right,
    answer: `${base} – ${past} – ${participle}`,
  }));
}

// The words that count as a guess: { "ab": "acsans" } is "abacs" and "abans".
export function isKnown(words, guess) {
  const ends = words[guess.slice(0, 2)] || '';
  for (let i = 0; i < ends.length; i += 3) if (ends.startsWith(guess.slice(2), i)) return true;
  return false;
}

// The place of one more letter to show, none of those already known; undefined
// when there is nothing left to show.
export function nextHint(answer, guesses, hints, random = Math.random) {
  const left = [...answer].map((_letter, i) => i)
    .filter((i) => !hints.includes(i) && !guesses.some((guess) => guess[i] === answer[i]));
  return left[Math.floor(random() * left.length)];
}
