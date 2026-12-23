// The server part, with a stand-in for the platform's "sdk".
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { beforeEach, test } from 'node:test';
import { answers, calls, store } from './fake_sdk/index.js';

const fake = new URL('./fake_sdk/index.js', import.meta.url).href;
registerHooks({
  resolve: (name, context, next) => (name === 'sdk' ? { url: fake, shortCircuit: true } : next(name, context)),
});
const { default: sync } = await import('../tgcloud/endpoints/sync.js');
const { default: message } = await import('../tgcloud/handlers/message.js');
const { default: profile } = await import('../tgcloud/tasks/profile.js');
const { dayNumber } = await import('../tgcloud/lib/progress.js');

const as = (id) => ({ initData: { user: { id } } });

beforeEach(() => {
  store.clear();
  calls.length = 0;
});

test('progress is kept for each player and grows from every phone', async () => {
  const today = dayNumber(new Date());
  await sync({ progress: { days: [today - 1], best: { gender1: 9 } } }, as(1));
  const second = await sync({ progress: { days: [today], best: { gender1: 4 } } }, as(1));
  assert.deepEqual(second.days, [today - 1, today]);
  assert.deepEqual(second.best, { gender1: 9 });
  assert.deepEqual((await sync({}, as(2))).days, []);
});

test('days that have not come yet are not counted', async () => {
  const today = dayNumber(new Date());
  assert.deepEqual((await sync({ progress: { days: [today, today + 1, today + 5] } }, as(1))).days, [today, today + 1]);
});

test('a private message gets a welcome in the language of the sender', async () => {
  await message({ chat: { id: 5, type: 'private' }, from: { language_code: 'uk' }, text: '/start' });
  const [method, params] = calls[0];
  assert.equal(method, 'sendMessage');
  assert.equal(params.chat_id, 5);
  assert.match(params.text, /^Привіт!/);
  assert.equal(params.reply_markup.inline_keyboard[0][0].text, 'Грати');
});

test('the bot is quiet in groups', async () => {
  await message({ chat: { id: -5, type: 'supergroup' }, from: {}, text: 'hi' });
  assert.equal(calls.length, 0);
});

test('only the descriptions that changed are sent', async () => {
  assert.deepEqual(await profile(), { changed: 12 });
  const sent = Object.fromEntries(calls.filter(([method]) => method === 'setMyDescription')
    .map(([, params]) => [params.language_code, params.description]));
  answers.getMyDescription = ({ language_code: code }) => ({ description: sent[code] });
  const about = Object.fromEntries(calls.filter(([method]) => method === 'setMyShortDescription')
    .map(([, params]) => [params.language_code, params.short_description]));
  answers.getMyShortDescription = ({ language_code: code }) => ({ short_description: about[code] });
  assert.deepEqual(await profile(), { changed: 0 });
});
