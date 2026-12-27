"""Build two small audio-only zips: 50 clips from AMI and 50 from REAL-PS4.

Setup:  pip install -U datasets huggingface_hub soundfile
Run:    python download_audio_zips.py
"""
import io
import random
import zipfile

import soundfile as sf
from datasets import Audio, get_dataset_config_names, load_dataset
from huggingface_hub import hf_hub_download, list_repo_files

TOTAL = 50          # clips per zip
CLIP_SECONDS = 30   # AMI recordings are whole meetings, so cut them up
PER_MEETING = 10


def zip_ami():
    repo = "argmaxinc/ami-openbench"
    configs = get_dataset_config_names(repo)
    count = 0
    with zipfile.ZipFile("ami_audio.zip", "w") as z:
        for n, config in enumerate(configs):
            # share the clips evenly between configs
            target = TOTAL * (n + 1) // len(configs)
            splits = load_dataset(repo, config, streaming=True)
            data = next(iter(splits.values()))
            col = next(k for k, v in data.features.items() if isinstance(v, Audio))
            for m, row in enumerate(data.cast_column(col, Audio(decode=False))):
                item = row[col]
                source = io.BytesIO(item["bytes"]) if item["bytes"] else item["path"]
                with sf.SoundFile(source) as audio:
                    size = CLIP_SECONDS * audio.samplerate
                    for i in range(PER_MEETING):
                        if count >= target:
                            break
                        samples = audio.read(size)
                        if len(samples) < size:
                            break
                        clip = io.BytesIO()
                        sf.write(clip, samples, audio.samplerate, format="WAV")
                        z.writestr(f"{config}_meeting{m:02d}_clip{i:02d}.wav", clip.getvalue())
                        count += 1
                if count >= target:
                    break
    print(f"ami_audio.zip: {count} clips")


def zip_real_ps4():
    repo = "tian0105/REAL-PS4"
    wavs = [f for f in list_repo_files(repo, repo_type="dataset")
            if "/mixtures/" in f and f.endswith(".wav")]
    picked = random.Random(42).sample(wavs, min(TOTAL, len(wavs)))
    with zipfile.ZipFile("real_ps4_audio.zip", "w") as z:
        for name in picked:
            z.write(hf_hub_download(repo, name, repo_type="dataset"), name)
    print(f"real_ps4_audio.zip: {len(picked)} clips")


if __name__ == "__main__":
    zip_ami()
    zip_real_ps4()