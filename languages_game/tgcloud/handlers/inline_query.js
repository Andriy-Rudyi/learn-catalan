// "@languages_game" in any chat: the games to send there, those of the language
// the player learns first. What is typed after the name looks for a game.
import { api } from 'sdk';
import { ADDRESS } from '../lib/address.js';
import { newSeed, readDuel, writeDuel } from '../lib/duel.js';
import { gameTitle } from '../lib/names.js';
import { settingsOf } from '../lib/player.js';
import { LEARNED } from '../lib/progress.js';
import { about, keyboard, linkParameter, messageText } from '../lib/round.js';

export default async function (query) {
  const { language, learned, level } = await settingsOf(query.from);
  const rounds = [learned, ...LEARNED.filter((code) => code !== learned)]
    .flatMap((code) => [code === 'en' ? 'verbs' : 'gender', 'order']
      .map((game) => readDuel(writeDuel({ code, game, level, seed: newSeed() }))));
  const parameter = await linkParameter();
  const results = rounds.map((round) => ({
    type: 'article',
    id: round.group,
    title: gameTitle(language, round.code, round.game),
    description: about(language, round),
    thumbnail_url: `${ADDRESS}pictures/logo.png`,
    input_message_content: { message_text: messageText(language, round) },
    reply_markup: keyboard(language, round, parameter),
  }));
  const typed = query.query.trim().toLowerCase();
  const found = results.filter(({ title, description }) => `${title} ${description}`.toLowerCase().includes(typed));
  await api.answerInlineQuery({
    inline_query_id: query.id,
    results: found.length ? found : results,
    is_personal: true,
    cache_time: 0, // every game sent has questions of its own
  });
}
