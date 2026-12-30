"""Pick the Common Voice clips and train the Catalan tokenizer.

    python prepare_text.py CV_DIR OUT_DIR SHARD [SHARD...]

Clips: two up-votes and no more down-votes than half of them, 1.2-15 s, plain Catalan
letters, at most PER_SPEAKER of one person (some have read thousands).
"""
import csv, collections, json, os, random, re, sys, tarfile
import sentencepiece as spm
PER_SPEAKER = 400
OK = re.compile(r"^[A-Za-zÀÈÉÍÏÒÓÚÜÇàèéíïòóúüç·'\- ,.?!:]+$")

def clean(text):
    text = re.sub('[’‘`´]', "'", text)
    text = re.sub(r"(?<=l)[.•∙⋅](?=l)", '·', text, flags=re.I)
    text = re.sub('["“”„«»()\\[\\]]', '', text).replace(';', ',').replace('–', '-').replace('—', '-').replace('…', '.')
    text = re.sub(r'\.{2,}', '.', text)
    return re.sub(r'\s+', ' ', text).strip(" -,:")

def rows(path, names=None):
    with open(path, encoding='utf-8') as handle:
        for row in csv.DictReader(handle, delimiter='\t', quoting=csv.QUOTE_NONE):
            if names is None or row['path'] in names: yield row

if __name__ == '__main__':
    cv, out, shards = sys.argv[1], sys.argv[2], sys.argv[3:]
    os.makedirs(out, exist_ok=True)
    ms = {}
    with open(cv + '/clip_durations.tsv') as handle:
        next(handle)
        for line in handle:
            name, value = line.split('\t'); ms[name] = int(value)
    where = {}
    for shard in shards:
        with tarfile.open(f'{cv}/ca_{shard}.tar') as tar:
            for item in tar:
                if item.isfile(): where[os.path.basename(item.name)] = shard
    speakers, picked = collections.Counter(), []
    everything = list(rows(cv + '/train.tsv'))
    random.Random(1).shuffle(everything)
    texts = []
    for row in everything:
        text = clean(row['sentence'] or '')
        if not OK.match(text): continue
        texts.append(text)
        name = row['path']
        if name not in where or not 1200 <= ms.get(name, 0) <= 15000: continue
        if int(row['up_votes']) < 2 or int(row['down_votes']) * 2 > int(row['up_votes']): continue
        if speakers[row['client_id']] >= PER_SPEAKER: continue
        speakers[row['client_id']] += 1
        picked.append({'clip': name, 'shard': where[name], 'text': text, 'ms': ms[name], 'accent': row['accents']})
    with open(out + '/train.jsonl', 'w', encoding='utf-8') as handle:
        for item in picked: handle.write(json.dumps(item, ensure_ascii=False) + '\n')
    test = [{'clip': r['path'], 'shard': 'test_0', 'text': clean(r['sentence']), 'ms': ms[r['path']], 'accent': r['accents']}
            for r in rows(cv + '/test.tsv') if OK.match(clean(r['sentence'])) and 1200 <= ms.get(r['path'], 0) <= 15000]
    random.Random(2).shuffle(test)
    with open(out + '/test.jsonl', 'w', encoding='utf-8') as handle:
        for item in test[:2000]: handle.write(json.dumps(item, ensure_ascii=False) + '\n')
    print(len(everything), 'rows', len(picked), 'clips', round(sum(p['ms'] for p in picked) / 3.6e6, 1), 'hours', len(speakers), 'speakers')
    print(collections.Counter(p['accent'] for p in picked).most_common(12))
    unique = sorted(set(texts)); random.Random(3).shuffle(unique)
    with open(out + '/text.txt', 'w', encoding='utf-8') as handle: handle.write('\n'.join(unique[:400000]) + '\n')
    os.makedirs(out + '/tok/ca', exist_ok=True)
    spm.SentencePieceTrainer.train(input=out + '/text.txt', model_prefix=out + '/tok/ca/tokenizer', vocab_size=1024, model_type='bpe',
        character_coverage=1.0, user_defined_symbols=[',', '.', '?', '!', ':', '…', '—', '-', '"'], normalization_rule_name='identity',
        byte_fallback=False, split_digits=True, unk_id=0, bos_id=-1, eos_id=-1, pad_id=-1, max_sentence_length=4096, minloglevel=2)
    sp = spm.SentencePieceProcessor(model_file=out + '/tok/ca/tokenizer.model')
    print(len(unique), 'sentences;', sp.encode("L'Anna va intel·ligentment a l'església, oi? Què fas, Çelik?", out_type=str))
    print('unknown', sum(sp.encode(t).count(0) for t in unique[:100000]))
