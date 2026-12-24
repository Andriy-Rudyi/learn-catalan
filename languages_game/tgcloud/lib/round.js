// A game of a whole chat: a message with a button, sent by a player through
// inline mode (@languages_game in any chat), and under it the best results of
// those who played. Its name is a link of duel.js without a score.
//   kv "round:de-gender1-k3x9qa": { message, language, scores: [[id, name, score]] }
import { api, cache } from 'sdk';
import { LEARNED_NAMES, LEVELS, gameTitle } from './names.js';
import { textsFor } from './texts.js';

export const KEPT = 30 * 24 * 3600; // seconds, the longest a key can live
const SHOWN = 10;

export const keyOf = (round) => `round:${round.group}`;

export function about(language, { code, level }) {
  return `${LEARNED_NAMES[language][code]} · ${LEVELS[level]}`;
}

export function messageText(language, round, scores = []) {
  const table = scores.slice(0, SHOWN).map(([_id, name, score], i) => `${i + 1}. ${name} – ${score}`);
  return [
    gameTitle(language, round.code, round.game),
    about(language, round),
    '',
    ...(table.length ? table : [textsFor(language).round]),
  ].join('\n');
}

// The parameter of a link that opens the game. One tap is enough once the bot
// has a main Mini App (@BotFather); until then the link leads to the bot, which
// answers with a button (handlers/message.js).
export async function linkParameter() {
  let direct = await cache.get('main_app');
  if (direct === null) {
    direct = (await api.getMe()).has_main_web_app === true;
    await cache.set('main_app', direct, { ttl: 600 });
  }
  return direct ? 'startapp' : 'start';
}

// A link, as a chat allows no buttons that open a Mini App.
export function keyboard(language, round, parameter) {
  const url = `https://t.me/languages_game?${parameter}=${round.group}`;
  return { inline_keyboard: [[{ text: textsFor(language).play, url }]] };
}

// The bot says this name in someone's chat, so it cannot be a link or a mention.
export function nameOf(user) {
  const name = String(user.first_name || '').replace(/[\p{C}\s@/\\]+|\.(?=\S)/gu, ' ').trim();
  return [...name].slice(0, 32).join('') || '…';
}
