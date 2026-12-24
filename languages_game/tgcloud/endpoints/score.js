// The result of a game of a chat: goes to the table under its message. Returns
// the player's place, or null when the game is too old or was never sent.
import { api, BotApiError, EndpointError, kv } from 'sdk';
import { readDuel } from '../lib/duel.js';
import { KEPT, keyOf, keyboard, linkParameter, messageText, nameOf } from '../lib/round.js';

const MOST = { gender: 200, verbs: 200, order: 5 };
const PLAYERS = 300; // a value of kv is up to 64 KB
const TRIES = 5;

export default async function ({ round: name, score }, ctx) {
  const round = readDuel(name);
  if (!round?.group || !Number.isInteger(score) || score < 0 || score > MOST[round.game]) {
    throw new EndpointError('Not a result');
  }
  const { user } = ctx.initData;
  const key = keyOf(round);
  let saved = await kv.get(key);
  // Two players may finish at once: the one who comes second starts again from
  // what the first has written.
  for (let i = 0; saved && i < TRIES; i += 1) {
    const before = saved.scores.find(([id]) => id === user.id);
    const scores = before?.[2] >= score ? saved.scores
      : [...saved.scores.filter((line) => line !== before), [user.id, nameOf(user), score]]
        .sort((a, b) => b[2] - a[2]).slice(0, PLAYERS);
    const next = { ...saved, scores };
    const { ok, value } = scores === saved.scores ? { ok: true }
      : await kv.compareAndSwap(key, saved, next, { ttl: KEPT });
    if (ok) {
      if (scores !== saved.scores) await write(round, next);
      const place = scores.findIndex(([id]) => id === user.id) + 1;
      return { place: place || scores.length + 1, players: scores.length };
    }
    saved = value;
  }
  return null;
}

async function write(round, { message, language, scores }) {
  try {
    await api.editMessageText({
      inline_message_id: message,
      text: messageText(language, round, scores),
      reply_markup: keyboard(language, round, await linkParameter()),
    });
  } catch (error) {
    // The message was deleted, or edited too often: the result is kept anyway.
    if (!(error instanceof BotApiError)) throw error;
    console.warn('The table was not updated', error);
  }
}
