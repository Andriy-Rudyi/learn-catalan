Catalan for TinyASR (https://github.com/dkaraush/tinyasr): the site's own
model, made with the training recipe of TinyASR's Hugging Face repository
(TelegramMessenger/TinyASR, commit 0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239)
by scripts/tinyasr_ca/ of this repository.

- `ca.tzf.gz.bin`: the model in TinyASR's TZF format, gzipped (named .bin
  so that no server sends it as Content-Encoding: gzip; see
  flaskblog/phonetics/speech.py). Its size and the SHA-256 of the file
  unpacked are in speech.py.
- Started from the float32 checkpoint `en-es-it-pt` (same Zipformer
  encoder and stateless decoder); a Catalan BPE of 1024 pieces replaces the
  four languages' pieces, each new piece starting from the same piece of
  Spanish, Italian, Portuguese or English, or from its Spanish spelling.
- Data: Common Voice 22.0 Catalan (CC0), 105 303 clips of the train split,
  166.8 hours, 8 533 speakers. 4 000 steps of 150 s of audio (one pass), on
  a CPU, the last 500 with the quantisation of the export; then
  `all=4g64,join=8,dec=8,embed=8`, as TinyASR's own models.
- Result on the Catalan test sentences of FLEURS (150 sentences, 3 626
  words): 12.0 % of words wrong, 5.4 % of letters. The Spanish model of
  TinyASR on the same sentences: about 77 % of words wrong.

Apache License 2.0 (LICENSE), as the TinyASR weights it is derived from.
