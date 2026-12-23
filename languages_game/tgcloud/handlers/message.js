// Any private message (/start or something else) gets a welcome and a button
// that opens the games. In groups the bot keeps quiet.
import { api, BotApiError } from 'sdk';
import { ADDRESS } from '../lib/address.js';
import { textsFor } from '../lib/texts.js';

export default async function (message) {
  if (message.chat.type !== 'private') return;
  const texts = textsFor(message.from?.language_code);
  const answer = {
    chat_id: message.chat.id,
    reply_markup: { inline_keyboard: [[{ text: texts.play, web_app: { url: ADDRESS } }]] },
  };
  try {
    await api.sendPhoto({ ...answer, photo: `${ADDRESS}pictures/welcome.jpg`, caption: texts.welcome });
  } catch (error) {
    if (!(error instanceof BotApiError) || error.code !== 400) throw error;
    // Telegram could not take the picture: the welcome matters more.
    await api.sendMessage({ ...answer, text: texts.welcome });
  }
}
