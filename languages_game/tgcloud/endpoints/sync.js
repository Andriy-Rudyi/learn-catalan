// The Mini App sends the progress it has and gets back everything known about
// this player. Telegram has already checked who is calling (ctx.initData).
import { kv } from 'sdk';
import { dayNumber, merge } from '../lib/progress.js';

export default async function (input, ctx) {
  const key = `player:${ctx.initData.user.id}`;
  // The date is up to a day ahead of the server's somewhere on Earth.
  const lastDay = dayNumber(new Date()) + 1;
  const saved = await kv.get(key);
  const progress = merge(input.progress, saved, lastDay);
  if (JSON.stringify(progress) !== JSON.stringify(saved)) await kv.set(key, progress);
  return progress;
}
