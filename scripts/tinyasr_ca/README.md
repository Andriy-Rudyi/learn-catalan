# The Catalan TinyASR model

TinyASR (https://github.com/dkaraush/tinyasr) is Telegram's speech recognition
for the device itself. It has no Catalan; these scripts teach it Catalan with
the project's own recipe (`train/` of
https://huggingface.co/TelegramMessenger/TinyASR at revision
`0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239`), and the site uses the result on
`/tongue-twisters` (`flaskblog/phonetics/speech.py`,
`flaskblog/static/vendor/tinyasr-ca/`).

## What it is

- The model of `en-es-it-pt` (Zipformer encoder, stateless decoder, pruned
  RNN-T loss; the float32
  `checkpoints/float32/en-es-it-pt` of the same revision), with one language:
  32 shared tokens and a Catalan block of 1024 (SentencePiece BPE).
- `init_ca.py`: the encoder as it is; each Catalan piece starts from the rows
  of the same piece in the Spanish, Italian, Portuguese or English block (593
  of 1024), the others from the Spanish pieces that spell them; the language
  vector starts as Spanish's.
- `train_ca.py`: about one pass over 167 hours of Common Voice 22 Catalan
  (CC0; 4 of its 31 train archives, at most 400 clips a speaker, 8533
  speakers), SpecAugment, 150 s of speech a step, 4000 steps; the front end and
  the lowest encoder stack kept as they are, the decoder and joiner learning 3x
  faster; the last 500 steps with the weights rounded as in the 4-bit file
  (QAT). Runs on a processor: about 28x real time on 4 cores, some 6 hours.
- `export_ca.py`: the averaged weights to TZF with the recipe's own exporter
  (`all=4g64,join=8,dec=8,embed=8`), gzipped.

Measured on FLEURS Catalan test (CC BY 4.0, never used in training), the first
75 sentences: words wrong (WER) — the Spanish model 75–78 %, this one: see
`flaskblog/static/vendor/tinyasr-ca/README.md`.

## Running it

Linux, Python 3.11: `torch==2.6.0 torchaudio==2.6.0` (CPU), k2
`1.24.4.dev20250305+cpu.torch2.6.0` (wheel from
https://huggingface.co/csukuangfj/k2, `cpu/`), icefall
(https://github.com/k2-fsa/icefall, commit `b7d623af`, `pip install -e`, with
its requirements), `lhotse sentencepiece safetensors soundfile numba`.
With a GPU it should also run (autocast is then the recipe's own).

```bash
export TINYASR_TRAIN=/path/to/TinyASR/train
python prepare_text.py CV_DIR data train_0 train_8 train_16 train_24
for k in 0 1 2 3; do python prepare_features.py CV_DIR data train $k 4 & done; wait
python init_ca.py /path/to/TinyASR/checkpoints/float32/en-es-it-pt data init.pt
python train_ca.py data init.pt run --steps 4000 --warm 100 --qat 500
python export_ca.py run data ca.tzf
```

`CV_DIR` holds `train.tsv`, `test.tsv`, `clip_durations.tsv` and the
`ca_train_N.tar` archives of `fsicoli/common_voice_22_0` (`audio/ca/train/`,
`transcript/ca/`). `train_ca.py --minutes N` saves and stops after N minutes;
started again with the same arguments it goes on from `run/last.pt`.

More data (more Common Voice archives, ParlamentParla, CC BY 4.0) and more
steps should make it better.
