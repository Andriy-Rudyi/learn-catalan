// What the games show of a duel: who won, and the button that challenges a
// friend to the same questions.
import { writeDuel } from './duel_link.js';
import { LEVELS } from './languages.js';
import { el, languageName, shareText, t } from './page.js';

export function verdict(score, rival) {
  if (rival == null) return null;
  const key = score > rival ? 'duelWon' : score < rival ? 'duelLost' : 'duelTie';
  return el('p', { class: 'verdict' }, t(key, { n: score, rival }));
}

export function challengeButton({ code, game, title, round, score }) {
  const link = writeDuel({ code, game, level: round.level, seed: round.seed, score });
  const text = t('duelShare', { title, language: languageName(code), level: LEVELS[round.level], n: score });
  return el('button', { class: 'wide', onclick: () => shareText(text, `https://t.me/languages_game?start=${link}`) }, t('challenge'));
}
