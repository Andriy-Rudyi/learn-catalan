"""Teach TinyASR Catalan. Can be stopped and started again: it goes on from EXP/last.pt.

    python train_ca.py DATA_DIR INIT.pt EXP_DIR --steps 4000
"""

import argparse, copy, glob, json, math, os, random, time
import numpy as np
from common import *
import k2
import torch.nn.utils.parametrize as P
from fake_quant import fake_quant, parse, part
from lhotse.dataset import SpecAugment
from optim import Eden, ScaledAdam
from icefall.utils import get_parameter_groups_with_lrs

a = argparse.ArgumentParser(); a.add_argument('data'); a.add_argument('init'); a.add_argument('exp')
a.add_argument('--steps', type=int, default=4000); a.add_argument('--stop', type=int, default=0)
a.add_argument('--seconds', type=float, default=150); a.add_argument('--lr', type=float, default=0.005)
a.add_argument('--heads', type=float, default=3.0, help='how much faster the word part learns')
a.add_argument('--warm', type=int, default=150, help='first steps: only the word part')
a.add_argument('--frozen', type=int, default=1, help='lowest encoder stacks kept as they are (with the front end)')
a.add_argument('--qat', type=int, default=600, help='last steps with the weights rounded as in the 4-bit file')
a.add_argument('--minutes', type=float, default=0, help='save and stop after so long')
a.add_argument('--threads', type=int, default=4); a = a.parse_args()
torch.set_num_threads(a.threads); os.makedirs(a.exp, exist_ok=True)
tok = Tokenizer(a.data + '/tok'); p = params_of(); model = build(p)
for module in (model.decoder, model.joiner, model.simple_am_proj, model.simple_lm_proj): module.lr_scale = a.heads

sound, items = [], []
for number, path in enumerate(sorted(glob.glob(a.data + '/train.*.f16'))):
    sound.append(np.memmap(path, dtype=np.float16, mode='r').reshape(-1, 80))
    for line in open(path[:-4] + '.jsonl', encoding='utf-8'):
        item = json.loads(line); items.append((number, item['at'], item['n'], item['text']))
random.Random(5).shuffle(items); held, items = items[:240], items[240:]

def batches(seed):
    """Clips of like length together; one in five is two to four clips in a row, for longer speech."""
    rng = random.Random(seed); order = items[:]; rng.shuffle(order); groups, i = [], 0
    while i < len(order):
        n = rng.choice((2, 3, 4)) if rng.random() < 0.08 else 1
        groups.append(order[i:i + n]); i += n
    size = lambda g: sum(c[2] for c in g)
    made = []
    for at in range(0, len(groups), 3000):
        batch = []
        for g in sorted(groups[at:at + 3000], key=size):
            if batch and size(g) * (len(batch) + 1) > a.seconds * 100: made.append(batch); batch = []
            batch.append(g)
        if batch: made.append(batch)
    rng.shuffle(made)
    return made

def load(batch):
    x = [np.concatenate([sound[f][at:at + n] for f, at, n, _ in g]).astype(np.float32) for g in batch]
    lens = torch.tensor([len(v) for v in x]); out = torch.full((len(x), int(lens.max()), 80), math.log(1e-10))
    for i, v in enumerate(x): out[i, :len(v)] = torch.from_numpy(v)
    return out, lens, k2.RaggedTensor([tok.encode(' '.join(c[3] for c in g), 'ca') for g in batch])

def loss_of(x, lens, y):
    ids = torch.zeros(len(x), dtype=torch.long); model._v5_lang, model._v5_mask = ids, model.v5_mask_table[ids]
    with torch.autocast('cpu', torch.bfloat16):
        simple, pruned = model(x=x, x_lens=lens, y=y, prune_range=p.prune_range, am_scale=p.am_scale, lm_scale=p.lm_scale)[:2]
    return p.simple_loss_scale * simple + pruned

class Rounded(torch.nn.Module):
    def __init__(self, bits, group): super().__init__(); self.bits, self.group = bits, group
    def forward(self, w): return w + (fake_quant(w.detach(), self.bits, self.group) - w).detach()

def start_rounding():
    scheme = parse('all=4g64,join=8,dec=8,embed=8')
    for name, module in list(model.named_modules()):
        w = module._parameters.get('weight')
        if name.startswith('simple_') or w is None or w.dim() < 2: continue
        P.register_parametrization(module, 'weight', Rounded(*scheme.get(part(name + '.weight'), scheme['all'])), unsafe=True)

def plain(state): return {k.replace('.parametrizations.weight.original', '.weight'): v for k, v in state.items()}

last = a.exp + '/last.pt'; saved = torch.load(last if os.path.exists(last) else a.init, map_location='cpu', weights_only=False)
model.load_state_dict(saved['model'], strict=True)
step, average = saved['step'], saved.get('average') or {k: v.clone() for k, v in saved['model'].items()}
rounding = a.qat and step >= a.steps - a.qat
if rounding: start_rounding()
def freeze(all_of_it):
    model.encoder_embed.requires_grad_(False)
    for i, stack in enumerate(model.encoder.encoders): stack.requires_grad_(not all_of_it and i >= a.frozen)
def new_optimizer():
    # Every parameter is in it; a frozen one has no gradient and is given a zero one (ScaledAdam batches them).
    return ScaledAdam(get_parameter_groups_with_lrs(model, lr=a.lr, include_names=True), lr=a.lr, clipping_scale=2.0)
freeze(step < a.warm); optimizer = new_optimizer()
if 'optimizer' in saved: optimizer.load_state_dict(saved['optimizer'])
del saved
def rate(s):
    down = a.steps * 0.6
    return min(1, 0.1 + 0.9 * s / 200) * (1 if s < down else max(0.02, 0.5 * (1 + math.cos(math.pi * (s - down) / (a.steps - down)))))
base = [g['lr'] for g in optimizer.param_groups] if step == 0 else [a.lr * (g['lr'] / min(h['lr'] for h in optimizer.param_groups)) for g in optimizer.param_groups]
masks = SpecAugment(time_warp_factor=None, num_frame_masks=10, features_mask_size=27, num_feature_masks=2, frames_mask_size=100, max_frames_mask_fraction=0.15, p=0.9)

def check():
    model.eval(); total = frames = 0
    with torch.no_grad():
        for i in range(0, len(held), 24):
            x, lens, y = load([[c] for c in sorted(held, key=lambda c: c[2])[i:i + 24]]); total += float(loss_of(x, lens, y)); frames += int(lens.sum()) // 4
    model.train(); return total / frames

log = open(a.exp + '/log.txt', 'a')
def say(*what): print(time.strftime('%H:%M:%S'), *what, flush=True); print(time.strftime('%H:%M:%S'), *what, file=log, flush=True)
def save():
    torch.save({'model': plain(model.state_dict()), 'average': average, 'optimizer': optimizer.state_dict(), 'step': step}, last + '.new'); os.replace(last + '.new', last)

say('step', step, 'clips', len(items), 'check', round(check(), 4)); model.train()
epoch, began, heard, seen, total = 0, time.time(), 0.0, 0, 0.0
skip = step
while step < a.steps:
    for batch in batches(100 + epoch):
        if skip: skip -= 1; continue
        if step % 10 == 0: recipe.set_batch_count(model, 60000 + step)
        if step == a.warm: freeze(False)
        if a.qat and not rounding and step >= a.steps - a.qat:
            rounding = True; start_rounding(); freeze(False); optimizer = new_optimizer(); base = [g['lr'] for g in optimizer.param_groups]; say('rounding starts')
        x, lens, y = load(batch); torch.manual_seed(step); random.seed(step)
        loss = loss_of(masks(x), lens, y); loss.backward()
        for g, lr in zip(optimizer.param_groups, base): g['lr'] = lr * rate(step)
        for q in model.parameters():
            if q.grad is None: q.grad = torch.zeros_like(q)
        optimizer.step(); optimizer.zero_grad(set_to_none=True); step += 1
        heard += float(lens.sum()) / 100; seen += int(lens.sum()) // 4; total += float(loss)
        if step % 10 == 0:
            keep = min(0.99, step / (step + 20))
            for k, v in plain(model.state_dict()).items():
                if v.is_floating_point(): average[k].mul_(keep).add_(v, alpha=1 - keep)
        if step % 20 == 0:
            say('step', step, 'loss', round(total / seen, 4), 'lr %.4f' % (a.lr * rate(step)), 'x%.0f' % (heard / (time.time() - began)), 'hours %.1f' % (heard / 3600)); seen, total = 0, 0.0
        if step % 200 == 0: save(); say('check', round(check(), 4))
        if step == a.stop or a.minutes and time.time() - began > a.minutes * 60: save(); raise SystemExit
        if step >= a.steps: break
    epoch += 1
save(); say('done', round(check(), 4))
