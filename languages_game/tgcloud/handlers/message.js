// Any private message (/start or something else) gets a welcome and a button
// that opens the games; the link of a duel or of a
// game of a chat, a button that opens that game. In groups the bot keeps quiet.
import { api, BotApiError } from 'sdk';
import { ADDRESS } from '../lib/address.js';
import { readDuel } from '../lib/duel.js';
import { textsFor } from '../lib/texts.js';

// Telegram keeps a picture it once took from an address, so a new picture needs a
// new name: the start of its SHA-256 (the tests check it).
const PICTURE = `${ADDRESS}pictures/welcome-09658f14.jpg`;

export default async function (message) {
  if (message.chat.type !== 'private') return;
  const texts = textsFor(message.from?.language_code);
  const link = message.text?.match(/^\/start (\S+)$/)?.[1];
  const duel = readDuel(link);
  const url = duel ? `${ADDRESS}?duel=${link}` : ADDRESS;
  const answer = {
    chat_id: message.chat.id,
    reply_markup: { inline_keyboard: [[{ text: texts.play, web_app: { url } }]] },
  };
  if (duel) {
    await api.sendMessage({ ...answer, text: duel.group ? texts.round : texts.duel.replace('{n}', duel.rival) });
    return;
  }
  try {
    await api.sendPhoto({ ...answer, photo: PICTURE, caption: texts.welcome });
  } catch (error) {
    if (!(error instanceof BotApiError) || error.code !== 400) throw error;
    // Telegram could not take the picture: the welcome matters more.
    await api.sendMessage({ ...answer, text: texts.welcome });
  }
}
