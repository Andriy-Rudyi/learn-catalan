"""The starting point: en-es-it-pt's hearing, with a Catalan token block made of its pieces.

A Catalan piece takes the rows of the same Spanish, Italian, Portuguese or English piece; one that
none of them has is spelled with Spanish pieces (output: how it begins; input: how it ends).

    python init_ca.py EN_ES_IT_PT_DIR DATA_DIR OUT.pt
"""
import sys
import sentencepiece as spm, torch
from safetensors.torch import load_file
SHARED, SIZE, ORDER = 32, 1024, ['en', 'es', 'it', 'pt']
LIKE = str.maketrans('àèòïüçÀÈÒÏÜÇ·', 'áéóiuzÁÉÓIUZl')
folder, data, out = sys.argv[1:4]
src = load_file(folder + '/model.safetensors')
sp = {l: spm.SentencePieceProcessor(model_file=f'{folder}/tokenizer/{l}/tokenizer.model') for l in ORDER}
ca = spm.SentencePieceProcessor(model_file=data + '/tok/ca/tokenizer.model')
row = lambda l, i: SHARED + ORDER.index(l) * SIZE + i
first, last, same = [], [], 0
for i in range(SIZE):
    piece = ca.id_to_piece(i)
    for l in ('es', 'it', 'pt', 'en'):
        j = sp[l].piece_to_id(piece)
        if j != sp[l].unk_id(): first.append(row(l, j)); last.append(first[-1]); same += 1; break
    else:
        plain, ids = piece.translate(LIKE), []
        while plain:       # the longest Spanish pieces, left to right
            for end in range(len(plain), 0, -1):
                j = sp['es'].piece_to_id(plain[:end])
                if j != sp['es'].unk_id(): ids.append(j); break
            plain = plain[end:]
        ids = [j for j in ids if sp['es'].id_to_piece(j) != '▁'] or [sp['es'].piece_to_id('▁')]
        first.append(row('es', ids[0])); last.append(row('es', ids[-1]))
print(same, 'pieces of', SIZE, 'known to the old model')
shared = list(range(SHARED))
made = {}
for name, value in src.items():
    if value.dim() and value.shape[0] == SHARED + 4 * SIZE:
        rows = torch.tensor(shared + (last if name.startswith(('decoder.embedding', 'simple_lm_proj')) and name != 'simple_lm_proj.weight' else first))
        value = value[rows].clone()
    elif name == 'lang_embed.weight':
        value = value.clone(); value[0] = value[1]      # Catalan starts as Spanish
    made[name] = value.float().clone()
torch.save({'model': made, 'step': 0}, out)
