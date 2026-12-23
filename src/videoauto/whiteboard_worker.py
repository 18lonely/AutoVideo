"""Chạy trong môi trường riêng của công cụ vẽ tay (tools/whiteboard/.venv), KHÔNG import videoauto.

Nhận JSON qua stdin: {"tool": thư mục công cụ, "items": [{"image", "out", "settings"}]}. In một dòng JSON khi xong mỗi clip.
"""
import json
import os
import sys
import tempfile
from pathlib import Path


def main() -> None:
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    sys.path.insert(0, job["tool"])
    import numpy as np
    import torch
    from handdraw.render import render_video
    from handdraw.settings import Settings
    from PIL import Image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    for it in job["items"]:
        out = Path(it["out"])
        image = np.asarray(Image.open(it["image"]).convert("RGBA"))
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            path, report = render_video(image, Settings(device=device, encoder="cpu", **it["settings"]), output_dir=tmp)
            os.replace(path, out)
        print(json.dumps({"out": it["out"], "device": device, "seconds": round(report["wall_seconds"], 1)}), flush=True)


main()
