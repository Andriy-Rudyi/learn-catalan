"""The Catalan TinyASR: the model of TinyASR's own recipe (train/zipformer_v9a) with one language."""
import json, os, sys
# train/ of https://huggingface.co/TelegramMessenger/TinyASR (README.md: which revision)
TRAIN = os.environ['TINYASR_TRAIN']
os.environ.setdefault('V5_LANGS', 'ca'); os.environ.setdefault('V5_OWN_PIECES', 'ca'); os.environ.setdefault('V5_TOK_SIZE', '1024')
os.environ['TRAINING_ROOT'] = os.path.join(TRAIN, 'support')
for p in ('support/tdt', 'support', 'zipformer_v9a'):
    sys.path.insert(0, os.path.abspath(os.path.join(TRAIN, p)))
import torch
import train as recipe          # noqa: E402
recipe.os = os                 # the recipe uses it without importing it
from v5tok import Tokenizer     # noqa: E402

# On a processor: autocast is asked for "cpu", and the activation + linear layer goes
# through autograd (its hand-written backward mixes bfloat16 and float32 there).
import icefall.utils, model as asr_model, scaling, zipformer    # noqa: E402
if not torch.cuda.is_available():
    def _autocast(enabled=True, dtype=torch.bfloat16, **_): return torch.autocast('cpu', dtype=torch.bfloat16, enabled=enabled)
    for mod in (asr_model, scaling, zipformer, recipe): mod.torch_autocast = _autocast
    torch.set_flush_denormal(True)
    class Swoosh(torch.autograd.Function):      # k2's own runs on one core
        @staticmethod
        def forward(ctx, x, shift, offset):
            ctx.save_for_backward(x); ctx.shift = shift
            return (torch.nn.functional.softplus(x.float() - shift) - 0.08 * x - offset).to(x.dtype)
        @staticmethod
        def backward(ctx, grad):
            x, = ctx.saved_tensors
            return grad * (torch.sigmoid(x.float() - ctx.shift) - 0.08).to(grad.dtype), None, None
    left, right = (lambda x: Swoosh.apply(x, 4.0, 0.035)), (lambda x: Swoosh.apply(x, 1.0, 0.313261687))
    scaling.SwooshL.forward = lambda self, x: left(x)
    scaling.SwooshR.forward = lambda self, x: right(x)
    for mod in (scaling, zipformer): mod.SwooshLForward, mod.SwooshRForward = left, right
    def _forward(self, x):
        x = left(x) if self.activation == 'SwooshL' else right(x)
        d = float(self.dropout_p)
        if self.training and d:
            shape = list(x.shape)
            if self.dropout_shared_dim is not None: shape[self.dropout_shared_dim] = 1
            x = x * ((torch.rand(shape) > d).to(x.dtype) / (1 - d))
        return torch.nn.functional.linear(x, self.weight, self.bias)
    scaling.ActivationDropoutAndLinear.forward = _forward

def params_of():
    r = json.load(open(os.path.join(TRAIN, 'recipes/zipformer_tdt.json')))
    argv = []
    for k, v in r['args'].items(): argv += ['--' + k, str(v)]
    p = recipe.get_params(); p.update(vars(recipe.get_parser().parse_known_args(argv)[0]))
    p.blank_id, p.sos_id, p.eos_id, p.vocab_size = 0, 1, 1, 32 + 1024
    p.tdt_durations, p.lstm_hidden = '', 0   # en-es-it-pt: a stateless decoder and the plain RNN-T loss
    p.use_bf16, p.use_autocast, p.dtype = False, False, torch.float32
    return p

def build(p):
    m = recipe.get_model(p)
    m.lang_embed = torch.nn.Embedding(16, int(p.encoder_dim.split(',')[0]))
    m.register_buffer('v5_mask_table', torch.zeros(1, p.vocab_size), persistent=False)
    return m
