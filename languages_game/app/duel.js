// What the games show of a duel, who won, and of a game of a chat, the place in
// its table; and the button that challenges a friend to the same questions.
import { writeDuel } from './duel_link.js';
import { LEVELS } from './names.js';
import { el, languageName, shareText, t } from './page.js';
import { report } from './store.js';

export function verdict(score, { rival, group }) {
  if (group) {
    const line = el('p', { class: 'verdict', role: 'status' }, t('groupSaving'));
    report(group, score).then(
      ({ place, players }) => { line.textContent = t('groupPlace', { n: place, of: players }); },
      () => { line.textContent = t('groupFailed'); });
    return line;
  }
  if (rival == null) return null;
  const key = score > rival ? 'duelWon' : score < rival ? 'duelLost' : 'duelTie';
  return el('p', { class: 'verdict' }, t(key, { n: score, rival }));
}

export function challengeButton({ code, game, title, round, score }) {
  const link = writeDuel({ code, game, level: round.level, seed: round.seed, score });
  const text = t('duelShare', { title, language: languageName(code), level: LEVELS[round.level], n: score });
  return el('button', { class: 'wide', onclick: () => shareText(text, `https://t.me/languages_game?start=${link}`) }, t('challenge'));
}
