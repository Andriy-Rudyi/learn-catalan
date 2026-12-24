// Build the sentence: its words are mixed, the first one is given. A sentence
// counts when the first full try is right.
import { challengeButton, verdict } from './duel.js';
import { mixed, seeded, splitSentence } from './logic.js';
import { buzz, el, show, t, titleOf, top } from './page.js';
import { finish } from './store.js';

const ROUND = 5;

export function order(data, round, home, again) {
  const { code } = data;
  const sentences = seeded(data.sentences.filter(([_text, group]) => group === round.level), round.seed, ([text]) => text)
    .slice(0, ROUND)
    .map(([text, _group, translation]) => ({ text, translation }));
  let score = 0;

  function over() {
    const record = finish(code, 'order', round.level, score);
    buzz('success');
    show([
      top(titleOf(code, 'order'), home),
      el('section', { class: 'answer' },
        record && el('p', { class: 'note' }, t('newBest')),
        el('p', { class: 'score' }, `${score}/${ROUND}`),
        el('p', {}, t('orderDone', { n: score })),
        verdict(score, round),
        el('div', { class: 'actions' },
          el('button', { class: 'main', onclick: again }, t('again')),
          el('button', { onclick: home }, t('home')),
          challengeButton({ code, game: 'order', title: titleOf(code, 'order'), round, score }))),
      el('ul', { class: 'words' }, ...sentences.map((sentence) => el('li', {},
        el('b', { lang: code }, sentence.text), sentence.translation && el('span', {}, sentence.translation)))),
    ]);
  }

  function play(number) {
    const { text, translation } = sentences[number];
    const { first, rest, end } = splitSentence(text);
    const tiles = mixed(rest);
    let placed = []; // indexes of tiles, in the order chosen
    let tried = false;
    let solved = false;

    function put(i) {
      placed.push(i);
      if (placed.length === tiles.length) {
        solved = placed.every((tile, place) => tiles[tile] === rest[place]);
        if (solved && !tried) score += 1;
        tried = true;
        buzz(solved ? 'success' : 'error');
      }
      draw();
    }

    function reveal() {
      const free = tiles.map((_word, i) => i);
      placed = rest.map((word) => free.splice(free.findIndex((i) => tiles[i] === word), 1)[0]);
      solved = true;
      draw();
    }

    function draw() {
      const full = placed.length === tiles.length;
      const word = (i, place) => el('button', {
        class: `tile${full ? (tiles[i] === rest[place] ? ' right' : ' wrong') : ''}`,
        disabled: solved,
        onclick: () => { placed.splice(place, 1); draw(); },
      }, tiles[i]);
      const more = number + 1 < ROUND ? () => play(number + 1) : over;
      show([
        top(titleOf(code, 'order'), home, el('div', { class: 'state' }, el('span', {}, `${number + 1}/${ROUND}`))),
        el('p', { class: 'note' }, t('orderTask')),
        translation && el('p', { class: 'translation' }, translation),
        el('div', { class: 'sentence', lang: code },
          el('span', { class: 'tile given' }, first), ...placed.slice(0, -1).map(word),
          // The final sign never goes to a line of its own.
          el('span', { class: 'last' }, placed.length ? word(placed.at(-1), placed.length - 1) : null, end)),
        el('div', { class: 'pool', lang: code }, ...tiles.map((tile, i) => el('button', {
          class: `tile${placed.includes(i) ? ' used' : ''}`,
          disabled: placed.includes(i),
          onclick: () => put(i),
        }, tile))),
        el('div', { 'aria-live': 'polite' },
          full && !solved && el('p', { class: 'note' }, t('orderWrong'))),
        el('div', { class: 'actions' },
          solved && el('button', { class: 'main', onclick: more }, number + 1 < ROUND ? t('next') : t('result')),
          tried && !solved && el('button', { onclick: reveal }, t('showAnswer'))),
      ].filter(Boolean));
    }
    draw();
  }
  play(0);
}
