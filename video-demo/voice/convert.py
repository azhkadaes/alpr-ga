"""Convert Kokoro base narration into the user's voice with OpenVoice V2's tone color converter.

    env/python.exe convert.py OUT_DIR BASE.wav [BASE.wav ...]

The speaker embedding is taken from sample.wav (the user's own recording) and cached in
ckpt/target_se.pth. Each base file gets its own source embedding. Output keeps the base
file's name. Run with PYTHONNOUSERSITE=1 so only this environment's packages load.
"""
import sys
from pathlib import Path

import torch
from openvoice.api import OpenVoiceBaseClass, ToneColorConverter


class Converter(ToneColorConverter):
    """ToneColorConverter without the watermark model (upstream's flag is passed on to a base
    class that rejects it, so set the state directly)."""

    def __init__(self, config_path, device):
        OpenVoiceBaseClass.__init__(self, config_path, device=device)
        self.watermark_model = None
        self.version = getattr(self.hps, "_version_", "v1")

here = Path(__file__).parent
out_dir = Path(sys.argv[1])
out_dir.mkdir(parents=True, exist_ok=True)

# No watermark: this is the user's own voice, for their own video.
converter = Converter(str(here / "ckpt/converter/config.json"), device="cpu")
converter.load_ckpt(str(here / "ckpt/converter/checkpoint.pth"))

target_path = here / "ckpt/target_se.pth"
if target_path.exists():
    target_se = torch.load(target_path)
else:
    target_se = converter.extract_se([str(here / "sample.wav")])
    torch.save(target_se, target_path)

for base in sys.argv[2:]:
    base = Path(base)
    source_se = converter.extract_se([str(base)])
    out = out_dir / base.name
    converter.convert(audio_src_path=str(base), src_se=source_se, tgt_se=target_se,
                      output_path=str(out), tau=0.3, message="")
    print("converted", out)
