"""Chữ trong không gian (SceneText, three.js): đo trên khung render thật — đủ dấu tiếng Việt, phối cảnh, che khuất, nhoè theo độ sâu, máy quay."""
import shutil
from pathlib import Path

import pytest

from helpers import write
from videoauto import jobs, media, render
from videoauto.config import ROOT

A = "antigravity-3d"
FONT = Path("C:/Windows/Fonts/arialbd.ttf")
pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and FONT.exists() and (ROOT / "remotion" / "node_modules" / "three").exists()),
                                reason="cần ffmpeg + three + Arial Bold")
VOWELS = "aàáảãạăằắẳẵặâầấẩẫậeèéẻẽẹêềếểễệiìíỉĩịoòóỏõọôồốổỗộơờớởỡợuùúủũụưừứửữựyỳýỷỹỵđ"
LETTERS = VOWELS + VOWELS.upper()
COLS, CELL = 13, 41


def shoot(title, items):
    st = jobs.create_job("motion", title, A)
    jid, d = st["id"], jobs.job_dir(st["id"])
    timeline = [{"id": f"i{n}", "type": "component", "component": "SceneText", "start": n * 0.2, "duration": 0.2,
                 "props": {"font_file": str(FONT), "lens": 0, "shadow": 0, **p}} for n, p in enumerate(items)]
    write(d, "timeline.json", {"version": 1, "width": 540, "height": 540, "fps": 30, "background": "#000000",
                               "tracks": [{"id": "t", "kind": "overlay", "items": timeline}]})
    import numpy as np
    from PIL import Image
    px = [np.asarray(Image.open(p).convert("L")).astype(float) / 255 for p in media.extract_frames(render.render(jid, A), d / "work" / "f", every_sec=1 / 30)]
    return [px[n * 6 + 3] for n in range(len(items))]


def test_scene_text_letters_and_depth():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    def word(t, x, y, z=0, **kw):
        return {"t": t, "at": [x, y, z], "size": 60, "enter": "cut", **kw}

    grid = [word(c, (n % COLS + 0.5) * CELL / 540, ((n // COLS) * CELL + 30) / 540, size=26) for n, c in enumerate(LETTERS)]
    straight, near = word("HHH", 0.3, 0.5), word("HHH", 0.7, 0.5, 0.5, size=60)
    bend = {"t": "HHHHHH", "enter": "cut", "path": [[0.15, 0.5, -0.5], [0.5, 0.5, 0.1], [0.85, 0.5, 0.5]]}
    letters, plain, sharp, soft, moved, ribbon, back, front = shoot("Chữ 3D", [
        {"words": grid}, {"words": [straight, near]}, {"words": [near]}, {"words": [near], "lens": 0.03},
        {"words": [straight, near], "camera": [{"t": 0, "x": 0.05}]}, {"words": [bend]},
        {"words": [bend], "part": "back"}, {"words": [bend], "part": "front"}])

    font = ImageFont.truetype(str(FONT), 260)
    for n, c in enumerate(LETTERS):  # từng chữ phải đủ nét và đủ dấu: diện tích bằng chữ do PIL vẽ từ cùng file font
        im = Image.new("L", (560, 560))
        ImageDraw.Draw(im).text((120, 90), c, font=font, fill=255)  # to gấp 10 cho chính xác
        want = np.asarray(im).sum() / 255 / 100
        x, y = n % COLS * CELL, n // COLS * CELL
        assert 0.97 < letters[y:y + CELL, x:x + CELL].sum() / want < 1.1, c  # nén video làm nét dày lên vài phần trăm

    def box(f, x0=0.0, x1=1.0):
        ys, xs = np.where(f[:, int(x0 * 540):int(x1 * 540)] > 0.5)
        return xs.min() + int(x0 * 540), xs.max() + int(x0 * 540), ys.min(), ys.max()

    left, right = box(plain, 0, 0.5), box(plain, 0.5, 1)
    assert right[3] - right[2] == pytest.approx(left[3] - left[2], abs=2)      # cỡ và chỗ ghi trong props là cỡ, chỗ nhìn thấy, ở độ sâu nào cũng vậy
    assert (right[0] + right[1]) / 2 == pytest.approx(0.7 * 540, abs=3)
    shift = [a[0] - b[0] for a, b in ((left, box(moved, 0, 0.48)), (right, box(moved, 0.48, 1)))]
    assert shift[0] == pytest.approx(27, abs=2) and shift[1] == pytest.approx(54, abs=3)  # máy quay dời: chữ gần trôi nhanh gấp đôi chữ xa

    def edge(f):
        return float(((f > 0.1) & (f < 0.9)).sum())
    assert edge(soft) > 2.5 * edge(sharp)                                      # ngoài mặt phẳng nét thì nhoè

    x0, x1, *_ = box(ribbon)
    tall = [np.ptp(np.where(ribbon[:, a:a + 20].max(1) > 0.5)[0]) for a in (x0, x1 - 20)]
    assert tall[1] > 2.2 * tall[0]                                             # phối cảnh: đầu gần máy to hơn hẳn đầu xa
    assert back.sum() > 200 and front.sum() > 200
    joined = 1 - (1 - back) * (1 - front)  # ghép hai phần trước/sau người: liền nét, không hở, không mất
    assert (joined - ribbon).min() > -0.12 and joined.sum() == pytest.approx(ribbon.sum(), rel=0.02)
