// A challenge to a friend. All of it is in the link, so nothing is stored:
//   "de-gender1-k3x9qa-17"  the language, game and level, the seed that puts
//                           the questions in the same order, the score to beat
// Without a score it is a game of a whole chat (round.js).
// The build copies this file next to the page (scripts/build_languages_game.py).
const DUEL = /^((?:ca|es|fr|de|uk)-gender|en-verbs|(?:ca|es|fr|de|en|uk)-order)([123])-([a-z0-9]{6})(?:-(\d{1,3}))?$/;

export const newSeed = () => Math.random().toString(36).slice(2, 8).padEnd(6, '0');

export function writeDuel({ code, game, level, seed, score }) {
  return `${code}-${game}${level}-${seed}${score == null ? '' : `-${score}`}`;
}

// Null for anything else: links come from anyone.
export function readDuel(text) {
  const match = DUEL.exec(text || '');
  if (!match) return null;
  const [code, game] = match[1].split('-');
  return {
    code,
    game,
    level: Number(match[2]),
    seed: match[3],
    rival: match[4] ? Number(match[4]) : null,
    group: match[4] ? null : match[0],
  };
}
