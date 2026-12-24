// A game was sent to a chat: remembers its message, to write the results there.
import { kv } from 'sdk';
import { readDuel } from '../lib/duel.js';
import { settingsOf } from '../lib/player.js';
import { KEPT, keyOf } from '../lib/round.js';

export default async function (result) {
  const round = readDuel(result.result_id);
  if (!round?.group || !result.inline_message_id) return;
  const { language } = await settingsOf(result.from);
  await kv.add(keyOf(round), { message: result.inline_message_id, language, scores: [] }, { ttl: KEPT });
}
