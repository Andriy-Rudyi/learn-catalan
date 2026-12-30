"""EXP/last.pt -> the file for the engine:  python export_ca.py EXP_DIR DATA_DIR OUT.tzf [average|model]"""
import gzip, sys
from common import *
import builtins; builtins.os = os      # export_tzf uses it without importing it
import export_tzf2
exp, data, out = sys.argv[1:4]; which = sys.argv[4] if len(sys.argv) > 4 else 'average'
saved = torch.load(exp + '/last.pt', map_location='cpu', weights_only=False)
p = params_of()
torch.save({**{k: p[k] for k in ('pos_dim', 'decoder_dim', 'joiner_dim', 'context_size', 'blank_id', 'num_encoder_layers', 'downsampling_factor',
    'feedforward_dim', 'num_heads', 'encoder_dim', 'query_head_dim', 'value_head_dim', 'pos_head_dim', 'cnn_module_kernel')}, 'model': saved[which]}, exp + '/export.pt')
export_tzf2.main(exp + '/export.pt', data + '/tok', out, 'all=4g64,join=8,dec=8,embed=8')
with open(out, 'rb') as raw, open(out + '.gz', 'wb') as f: f.write(gzip.compress(raw.read(), 9, mtime=0))
print('step', saved['step'], os.path.getsize(out + '.gz') / 1e6, 'MB')
