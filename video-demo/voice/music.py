"""Generate the music bed locally with MusicGen (facebook/musicgen-small), seeded for repeatability.

    env/python.exe music.py OUT.wav [SECONDS]

Writes one ~30 s clip; the caller loops and fades it to length with ffmpeg.
"""
import sys
import numpy as np
import soundfile as sf
import torch
from transformers import AutoProcessor, MusicgenForConditionalGeneration

PROMPT = ("minimal cinematic electronic underscore, soft pulsing synth arpeggio, warm analog pads, "
          "subtle deep sub bass, light clean percussion, modern technology product demo, 100 bpm, "
          "steady and calm, no vocals")
out = sys.argv[1]
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 30
torch.manual_seed(7)
proc = AutoProcessor.from_pretrained("facebook/musicgen-small")
model = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small")
inputs = proc(text=[PROMPT], padding=True, return_tensors="pt")
with torch.no_grad():
    audio = model.generate(**inputs, max_new_tokens=int(seconds * 50), do_sample=True, guidance_scale=3.0)
sr = model.config.audio_encoder.sampling_rate
sf.write(out, audio[0, 0].numpy().astype(np.float32), sr)
print("wrote", out, sr)
