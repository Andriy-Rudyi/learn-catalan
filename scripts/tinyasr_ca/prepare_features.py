"""The sound of the picked clips as the model hears it (80 mel bands, 100 frames a second).

    python prepare_features.py CV_DIR DATA_DIR train|test PART PARTS
"""
import io, json, sys, tarfile
import numpy as np, soundfile as sf, torch, torchaudio
from lhotse import Fbank, FbankConfig
torch.set_num_threads(1)
cv, data, split, part, parts = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
fbank = Fbank(FbankConfig(num_mel_bins=80))
items = [json.loads(line) for line in open(f'{data}/{split}.jsonl', encoding='utf-8')]
mine = {item['clip']: item for number, item in enumerate(items) if number % parts == part}
resample, at, bad = {}, 0, 0
with open(f'{data}/{split}.{part}.f16', 'wb') as out, open(f'{data}/{split}.{part}.jsonl', 'w', encoding='utf-8') as index:
    for shard in sorted({item['shard'] for item in mine.values()}):
        with tarfile.open(f'{cv}/ca_{shard}.tar') as tar:
            for member in tar:
                item = mine.get(member.name.split('/')[-1])
                if item is None: continue
                try:
                    sound, rate = sf.read(io.BytesIO(tar.extractfile(member).read()), dtype='float32', always_2d=True)
                except Exception: bad += 1; continue
                sound = torch.from_numpy(sound.mean(1))
                if rate != 16000:
                    if rate not in resample: resample[rate] = torchaudio.transforms.Resample(rate, 16000)
                    sound = resample[rate](sound)
                if sound.abs().max() < 0.01: bad += 1; continue
                frames = np.asarray(fbank.extract(sound.numpy(), 16000), dtype=np.float16)
                out.write(frames.tobytes())
                index.write(json.dumps({'at': at, 'n': len(frames), 'text': item['text'], 'clip': item['clip']}, ensure_ascii=False) + '\n')
                at += len(frames)
print(part, at / 360000, 'hours', bad, 'bad')
