// The server part, with a stand-in for the platform's "sdk".
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { beforeEach, test } from 'node:test';
import { answers, BotApiError, calls, EndpointError, store } from './fake_sdk/index.js';

const fake = new URL('./fake_sdk/index.js', import.meta.url).href;
registerHooks({
  resolve: (name, context, next) => (name === 'sdk' ? { url: fake, shortCircuit: true } : next(name, context)),
});
const { default: sync } = await import('../tgcloud/endpoints/sync.js');
const { default: message } = await import('../tgcloud/handlers/message.js');
const { default: inline } = await import('../tgcloud/handlers/inline_query.js');
const { default: chosen } = await import('../tgcloud/handlers/chosen_inline_result.js');
const { default: score } = await import('../tgcloud/endpoints/score.js');
const { nameOf } = await import('../tgcloud/lib/round.js');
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

const ann = { id: 1, first_name: 'Ann', language_code: 'uk' };
const search = async (query, from = ann) => {
  await inline({ id: 'q', from, query });
  const [method, params] = calls.at(-1);
  assert.equal(method, 'answerInlineQuery');
  return params.results;
};
const sent = () => calls.filter(([method]) => method === 'editMessageText').map(([, params]) => params);

test('games can be sent to any chat, those one learns first', async () => {
  await sync({ progress: { settings: { learn: 'de', level: 2, at: 1 } } }, as(1));
  const results = await search('');
  assert.equal(results.length, 12);
  const [first] = results;
  assert.equal(first.title, 'Der, die чи das?');
  assert.equal(first.description, 'Німецька · B1–B2');
  assert.match(first.input_message_content.message_text, /^Der, die чи das\?\nНімецька · B1–B2\n\n./);
  const [[button]] = first.reply_markup.inline_keyboard;
  assert.equal(button.url, `https://t.me/languages_game?start=${first.id}`);
  assert.equal(new Set(results.map(({ id }) => id)).size, 12);
  assert.deepEqual((await search('дієслова')).map(({ title }) => title), ['Неправильні дієслова']);
  assert.equal((await search('nothing like that')).length, 12);
});

test('with a main Mini App the link opens the game at once', async () => {
  answers.getMe = () => ({ has_main_web_app: true });
  const [{ id, reply_markup: { inline_keyboard: [[button]] } }] = await search('');
  assert.equal(button.url, `https://t.me/languages_game?startapp=${id}`);
});

test('the results of a chat go to the table under its message', async () => {
  const [{ id }] = await search('', { ...ann, language_code: 'en' });
  const play = (user, points) => score({ round: id, score: points }, { initData: { user } });
  assert.equal(await play(ann, 5), null, 'not sent yet');
  await chosen({ result_id: id, from: { ...ann, language_code: 'en' }, inline_message_id: 'm1' });
  const bob = { id: 2, first_name: 'Bob' };
  assert.deepEqual(await play(ann, 5), { place: 1, players: 1 });
  assert.deepEqual(await play(bob, 9), { place: 1, players: 2 });
  assert.equal(sent().at(-1).inline_message_id, 'm1');
  assert.match(sent().at(-1).text, /^El or la\?\nCatalan · A1–A2\n\n1\. Bob – 9\n2\. Ann – 5$/);
  assert.match(sent().at(-1).reply_markup.inline_keyboard[0][0].url, new RegExp(`${id}$`));
  // A worse result changes nothing.
  assert.deepEqual(await play(ann, 3), { place: 2, players: 2 });
  assert.equal(sent().length, 2);
  // Two at once: neither is lost.
  await Promise.all([play(ann, 11), play(bob, 12), play({ id: 3, first_name: 'Eva' }, 10)]);
  assert.deepEqual(JSON.parse(store.get(`round:${id}`)).scores, [[2, 'Bob', 12], [1, 'Ann', 11], [3, 'Eva', 10]]);
  // The message is gone: the result counts all the same.
  answers.editMessageText = () => { throw new BotApiError(400); };
  assert.deepEqual(await play(ann, 20), { place: 1, players: 3 });
});

test('what is not a result of a game is refused', async () => {
  for (const input of [{}, { round: 'de-gender1-abc123-5', score: 1 }, { round: 'de-order1-abc123', score: 6 },
    { round: 'de-gender1-abc123', score: 1.5 }, { round: 'de-gender1-abc123', score: 1000 }]) {
    await assert.rejects(score(input, { initData: { user: ann } }), EndpointError);
  }
});

test('a name in a table is neither a link nor a mention', () => {
  assert.equal(nameOf({ first_name: 'J. Smith' }), 'J. Smith');
  assert.equal(nameOf({ first_name: '@spam t.me/spam\nx' }), 'spam t me spam x');
  assert.equal(nameOf({ first_name: '\u202e ' }), '…');
});

test('the link of a game of a chat gets a button that opens it', async () => {
  await message({ chat: { id: 5, type: 'private' }, from: { language_code: 'uk' }, text: '/start de-gender1-abc123' });
  assert.match(calls[0][1].text, /^Усім однакові запитання/);
  assert.match(calls[0][1].reply_markup.inline_keyboard[0][0].web_app.url, /\?duel=de-gender1-abc123$/);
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
  assert.equal((await profile(input)).changed.length, 15);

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
