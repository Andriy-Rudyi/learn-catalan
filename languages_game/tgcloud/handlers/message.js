// Any private message (/start or something else) gets a welcome and a button
// that opens the games. In groups the bot keeps quiet.
import { api } from 'sdk';
import { textsFor } from '../lib/texts.js';

export default async function (message) {
  if (message.chat.type !== 'private') return;
  const texts = textsFor(message.from?.language_code);
  await api.sendMessage({
    chat_id: message.chat.id,
    text: texts.welcome,
    // The bot's Main Mini App, whose address is set in @BotFather.
    reply_markup: { inline_keyboard: [[{ text: texts.play, url: 'https://t.me/languages_game?startapp' }]] },
  });
}
