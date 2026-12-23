// The server part, with a stand-in for the platform's "sdk".
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { beforeEach, test } from 'node:test';
import { answers, BotApiError, calls, store } from './fake_sdk/index.js';

const fake = new URL('./fake_sdk/index.js', import.meta.url).href;
registerHooks({
  resolve: (name, context, next) => (name === 'sdk' ? { url: fake, shortCircuit: true } : next(name, context)),
});
const { default: sync } = await import('../tgcloud/endpoints/sync.js');
const { default: message } = await import('../tgcloud/handlers/message.js');
const { default: profile } = await import('../tgcloud/tasks/profile.js');
const { bytes } = await import('../tgcloud/lib/base64.js');
const { dayNumber } = await import('../tgcloud/lib/progress.js');

const as = (id) => ({ initData: { user: { id } } });

beforeEach(() => {
  store.clear();
  calls.length = 0;
  for (const method of Object.keys(answers)) delete answers[method];
});

test('progress is kept for each player and grows from every phone', async () => {
  const today = dayNumber(new Date());
  await sync({ progress: { days: [today - 1], best: { 'ca-gender1': 9 } } }, as(1));
  const second = await sync({ progress: { days: [today], best: { 'ca-gender1': 4 } } }, as(1));
  assert.deepEqual(second.days, [today - 1, today]);
  assert.deepEqual(second.best, { 'ca-gender1': 9 });
  assert.deepEqual((await sync({}, as(2))).days, []);
});

test('days that have not come yet are not counted', async () => {
  const today = dayNumber(new Date());
  assert.deepEqual((await sync({ progress: { days: [today, today + 1, today + 5] } }, as(1))).days, [today, today + 1]);
});

test('a private message gets a welcome in the language of the sender', async () => {
  await message({ chat: { id: 5, type: 'private' }, from: { language_code: 'uk' }, text: '/start' });
  const [method, params] = calls[0];
  assert.equal(method, 'sendPhoto');
  assert.equal(params.chat_id, 5);
  assert.match(params.caption, /^Привіт!/);
  const [[button]] = params.reply_markup.inline_keyboard;
  assert.equal(button.text, 'Грати');
  assert.match(button.web_app.url, /^https:\/\/app\d+\.tgcloud\.ai\/$/);
  const picture = new URL(params.photo).pathname;
  const content = readFileSync(new URL(`../dist${picture}`, import.meta.url));
  const hash = createHash('sha256').update(content).digest('hex').slice(0, 8);
  assert.equal(picture, `/pictures/welcome-${hash}.jpg`, 'a changed picture has a new name');
});

test('the link of a duel gets a button that opens the duel', async () => {
  const from = { language_code: 'uk' };
  await message({ chat: { id: 5, type: 'private' }, from, text: '/start de-gender1-abc123-17' });
  const [method, params] = calls[0];
  assert.equal(method, 'sendMessage');
  assert.match(params.text, /17/);
  const [[button]] = params.reply_markup.inline_keyboard;
  assert.match(button.web_app.url, /\.tgcloud\.ai\/\?duel=de-gender1-abc123-17$/);
  await message({ chat: { id: 5, type: 'private' }, from, text: '/start something-else' });
  assert.equal(calls[1][0], 'sendPhoto');
  assert.doesNotMatch(calls[1][1].reply_markup.inline_keyboard[0][0].web_app.url, /\?/);
});

test('without the picture the welcome comes as text', async () => {
  answers.sendPhoto = () => { throw new BotApiError(400); };
  await message({ chat: { id: 5, type: 'private' }, from: { language_code: 'fr' } });
  assert.equal(calls[1][0], 'sendMessage');
  assert.match(calls[1][1].text, /^Bonjour/);
  answers.sendPhoto = () => { throw new BotApiError(403); };
  await assert.rejects(message({ chat: { id: 5, type: 'private' }, from: {} }), BotApiError);
});

test('the bot is quiet in groups', async () => {
  await message({ chat: { id: -5, type: 'supergroup' }, from: {}, text: 'hi' });
  assert.equal(calls.length, 0);
});

test('the profile is set once, and then only what changed', async () => {
  const avatar = readFileSync(new URL('../../deploy/telegram/games-avatar.jpg', import.meta.url));
  const input = { avatar: avatar.toString('base64') };
  assert.ok(input.avatar.length < 60000, 'kv keeps up to 64 KB');
  assert.equal((await profile(input)).changed.length, 14);

  const sent = (method) => calls.filter(([name]) => name === method).map(([, params]) => params);
  const [{ photo }] = sent('setMyProfilePhoto');
  assert.equal(photo.type, 'static');
  assert.ok(Buffer.from(photo.photo.content).equals(avatar));

  const texts = (method) => Object.fromEntries(sent(method).map((params) => [params.language_code, params]));
  const [descriptions, abouts, [menu]] = [
    texts('setMyDescription'), texts('setMyShortDescription'), sent('setChatMenuButton')];
  answers.getMyDescription = ({ language_code: code }) => descriptions[code];
  answers.getMyShortDescription = ({ language_code: code }) => abouts[code];
  answers.getChatMenuButton = () => menu.menu_button;
  assert.deepEqual(await profile(input), { changed: [] });
  assert.deepEqual(await profile(), { changed: [] });
});

test('base64 of any length', () => {
  for (let length = 0; length < 9; length += 1) {
    const content = Buffer.from([255, 0, 128, 7, 90, 201, 33, 64, 1].slice(0, length));
    assert.deepEqual(Buffer.from(bytes(content.toString('base64'))), content);
  }
});
