"""Trình chỉnh sửa tiếng Việt chạy trên trình duyệt (`va editor`).

Máy chủ chỉ mở trên máy này (127.0.0.1). Giao diện ở remotion/editor/, dùng chính các thành phần Remotion sẽ render,
nên hình xem trước giống bản render. Mọi lần lưu đi qua `timeline.save`: kiểm tra schema, giữ khoá job, ghi lịch sử.
Người dùng mang ID `human-editor`; muốn sửa thì phải giữ khoá job, đang sửa thì agent không ghi đè được và ngược lại.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import socket
import subprocess
import threading
import webbrowser
from array import array
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from starlette.applications import Starlette  # đi kèm mcp
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from . import jobs, timeline
from .config import platforms_config
from .media import _bin, probe, run
from .pipeline import load_pipeline
from .render import REMOTION_DIR, resolve_source, stage
from .schemas import templates_manifest
from .util import VAError, read_json, slugify, write_json_atomic

HUMAN = "human-editor"
UI_SRC = REMOTION_DIR / "editor"
UI_OUT = REMOTION_DIR / "build" / "editor"  # sinh tự động mỗi lần mở, không đưa vào git
HISTORY_SHOWN = 30
UPLOAD_TYPES = {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".png", ".jpg", ".jpeg", ".webp", ".gif",
                ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
WAVE_RATE = 50  # số cột sóng âm mỗi giây

_save_lock = threading.Lock()
_thumb_slots = threading.Semaphore(3)  # giải mã video nặng: không chạy quá nhiều một lúc


class Conflict(VAError):
    """timeline.json đã đổi kể từ lúc giao diện nạp."""


# ---------------------------------------------------------------- dữ liệu

def _hash(d: Path) -> str:
    """Theo nội dung, không theo cách trình bày file."""
    p = d / "timeline.json"
    if not p.exists():
        return ""
    raw = p.read_bytes()
    try:
        raw = json.dumps(json.loads(raw), sort_keys=True).encode()
    except ValueError:  # file đang ghi dở hoặc hỏng
        pass
    return hashlib.sha1(raw).hexdigest()


def _access(job_id: str) -> dict[str, Any]:
    """Ai đang giữ job và bước timeline còn mở không."""
    d = jobs.job_dir(job_id)
    lock = jobs._read_lock(d)
    done = jobs.load_state(job_id)["steps"].get("timeline", {}).get("status") == "done"
    mine = bool(lock) and lock["agent"] == HUMAN
    return {"editable": mine and not done, "mine": mine, "timeline_done": done,
            "holder": lock["agent"] if lock and not mine else None,
            "holder_seen": (lock.get("heartbeat") or lock["acquired_at"]) if lock and not mine else None,
            "holder_active": bool(lock) and not mine and not jobs._is_stale(lock)}


def list_jobs() -> list[dict[str, Any]]:
    out = []
    for j in reversed(jobs.list_jobs()):
        pipe = load_pipeline(j["pipeline"])
        step = next((s.title for s in pipe.steps if s.id == j["current"]), None)
        out.append({"id": j["id"], "title": j["title"], "pipeline": pipe.name, "step": step or "Đã xong mọi bước",
                    "holder": j["locked_by"], "has_timeline": (jobs.job_dir(j["id"]) / "timeline.json").exists()})
    return out


@lru_cache(maxsize=512)
def _probe(path: str, mtime: int) -> dict[str, Any]:
    return probe(path)


def _sources(data: dict[str, Any], d: Path) -> dict[str, dict[str, Any]]:
    """Tên file và độ dài của mỗi nguồn, để hiện tên dễ đọc và không kéo clip dài quá file gốc."""
    out: dict[str, dict[str, Any]] = {}
    for t in data["tracks"]:
        for i in t.get("items", []):
            holder = i.get("props" if i["type"] == "component" else "style") or {}
            for src in (i.get("src"), i.get("lut"), *(v for k, v in holder.items() if k == "font_file" or k.endswith("_font"))):
                if not src or src in out or src.startswith(("http://", "https://")):
                    continue
                p = resolve_source(src, d)
                timed = src == i.get("src") and i["type"] in ("video", "audio")
                info = _probe(str(p), p.stat().st_mtime_ns) if timed else None
                out[src] = {"name": p.name, "duration": info["duration"] if info else None,
                            "audio": bool(info and info["audio"])}
    return out


def prepare(job_id: str) -> dict[str, Any]:
    """Chuẩn bị file cho bản mới nhất. Có thể lâu (tách chủ thể, bộ màu, lọc ồn) nên tách khỏi việc lưu."""
    return read_json(stage(job_id))


def open_job(job_id: str) -> dict[str, Any]:
    d = jobs.job_dir(job_id)
    rev = _hash(d)
    data = timeline.load(d)
    ready = d / "work" / "props.json"  # bản đã chuẩn bị lần trước: mở được ngay, giao diện gọi prepare() sau
    return {"id": job_id, "title": jobs.load_state(job_id)["title"], "rev": rev, "timeline": data,
            "staged": read_json(ready) if ready.exists() else prepare(job_id), "sources": _sources(data, d),
            "access": _access(job_id), "safe": _safe_area(d)}


def _safe_area(d: Path) -> dict[str, float] | None:
    """Vùng không bị giao diện của nền tảng che, để hiện khi kéo chữ trên khung hình."""
    p = d / "platform.json"
    if not p.exists():
        return None
    return platforms_config()["platforms"].get(read_json(p).get("platform_id"), {}).get("safe_area")


def save(job_id: str, base: str, new: dict[str, Any]) -> dict[str, Any]:
    with _save_lock:
        d = timeline.require_open(job_id, HUMAN)
        if _hash(d) != base:
            raise Conflict("Timeline vừa được sửa ở nơi khác. Đã nạp lại bản mới nhất.")
        old = timeline.load(d)
        if new != old:
            _check_sources(new, d)
            timeline.save(job_id, HUMAN, old, new, "chỉnh bằng tay")
        return {"rev": _hash(d), "sources": _sources(new, d)}


def _check_sources(new: dict[str, Any], d: Path) -> None:
    """Kiểm tra trước khi ghi: file phải còn đó, để không lưu một timeline không mở được."""
    timeline.validate_data("timeline", new, "Timeline")
    _sources(new, d)


def take(job_id: str, force: bool) -> dict[str, Any]:
    """Người dùng bấm "Chỉnh sửa": giữ khoá, mở lại bước timeline nếu đã xong. force = đã xác nhận lấy từ agent."""
    timeline.snapshot(job_id, "trước khi người dùng chỉnh")  # ghi đúng tên agent đang giữ cho bản này
    jobs.claim(job_id, HUMAN, force=force)
    if _access(job_id)["timeline_done"]:
        jobs.reopen_step(job_id, "timeline", HUMAN, "Người dùng chỉnh trong trình chỉnh sửa")
    return _access(job_id)


def give_back(job_id: str) -> dict[str, Any]:
    if _access(job_id)["mine"]:
        jobs.release(job_id, HUMAN)
    return _access(job_id)


def history(job_id: str) -> list[dict[str, Any]]:
    """Các lần sửa gần nhất kèm nội dung đổi, mới nhất trước."""
    paths = timeline._versions(jobs.job_dir(job_id))[-HISTORY_SHOWN - 1:]
    versions = [read_json(p) for p in paths]
    return [{"version": int(p.stem), "at": b["at"], "agent": b["agent"], "label": b["label"],
             "changes": timeline.diff(a["timeline"], b["timeline"])}
            for p, a, b in reversed(list(zip(paths[1:], versions, versions[1:])))]


def fonts(query: str) -> list[dict[str, Any]]:
    from .assets import search
    return [{"src": a["src"], "id": a["id"], "name": Path(a["path"]).stem, "thumb": bool(a.get("thumb"))}
            for a in search(query, kind="font", font_vi=True, limit=40)]


# ---------------------------------------------------------------- kho và file riêng của video

# Hiệu ứng ánh sáng luôn hoà kiểu screen: clip quá sáng (chớp trắng, bokeh) không có cờ dark_bg nhưng vẫn là nền đen
_LIGHT_FX = tuple(f"video/transitions/{x}" for x in ("light-leak", "film-burn", "light-wipe", "flash", "bokeh", "flame",
                                                     "letters")) + ("video/overlays/light-leak", "video/overlays/particles")


def _preset(kind: str, category: str, flags: list[str]) -> dict[str, Any]:
    """Thiết lập để hiệu ứng trong kho hiện đúng. Chỉ xét nền đen/phông xanh với nhóm hiệu ứng: ảnh thường tối màu
    hay nhiều cây xanh cũng mang cờ đó."""
    if category.startswith("video/transitions/greenscreen"):
        return {"chroma_key": {}}
    if "alpha" in flags:
        return {"transparent": True} if kind == "video" else {}
    if category in _LIGHT_FX:
        return {"blend": "screen"}
    if "dark_bg" in flags and (category.startswith(("video/transitions", "video/overlays", "image/overlays"))
                               or category == "image/png-elements/smoke"):
        return {"blend": "screen"}
    return {}


def library(query: str, kind: str, limit: int) -> list[dict[str, Any]]:
    from .assets import search
    out = []
    for a in search(query, kind=kind, limit=min(limit, 600)):
        row = {k: a[k] for k in ("src", "kind", "duration", "width", "height") if k in a}
        flags = a["flags"]
        row.update(name=Path(a["path"]).stem, preset=_preset(kind, a["category"], flags),
                   sticker=kind == "image" and "alpha" in flags)
        if a.get("thumb"):
            row["thumb"] = f"/api/assets/{a['id']}/thumb"
        if kind == "audio":
            row["url"] = f"/api/assets/{a['id']}/file"
        out.append(row)
    return out


def _own_files(d: Path) -> dict[str, Path]:
    """src → file: footage người dùng đưa lúc đầu (ingest.json) và file thêm từ giao diện (media/)."""
    out: dict[str, Path] = {}
    if (d / "ingest.json").exists():
        for f in read_json(d / "ingest.json").get("files", []):
            p = Path(f["path"])
            if f["kind"] in ("video", "audio") and p.is_file():
                out[f["path"]] = p
    for p in sorted((d / "media").glob("*")) if (d / "media").is_dir() else []:
        if p.suffix.lower() in UPLOAD_TYPES:
            out[f"media/{p.name}"] = p
    return out


def own_media(job_id: str) -> list[dict[str, Any]]:
    from urllib.parse import quote
    out = []
    for src, p in _own_files(jobs.job_dir(job_id)).items():
        info = _probe(str(p), p.stat().st_mtime_ns)
        v = info["video"]
        kind = "image" if p.suffix.lower() in IMAGE_TYPES else "video" if v else "audio"
        alpha = bool(v and v["has_alpha"])
        row: dict[str, Any] = {"src": src, "name": p.stem, "kind": kind, "sticker": kind == "image" and alpha,
                               "preset": {"transparent": True} if kind == "video" and alpha else {}}
        if kind != "image":
            row["duration"] = info["duration"]
        if v:
            turned = v["rotation"] % 180 != 0
            row["width"], row["height"] = (v["height"], v["width"]) if turned else (v["width"], v["height"])
        q = quote(src, safe="")
        row["thumb" if v else "url"] = f"/api/jobs/{quote(job_id)}/media/{'thumb' if v else 'file'}?src={q}"
        out.append(row)
    return out


def _own_file(job_id: str, src: str) -> Path | None:
    return _own_files(jobs.job_dir(job_id)).get(src)


def upload_target(job_id: str, name: str) -> Path:
    """Chỗ chép file người dùng thêm: jobs/<id>/media/. Trùng tên thì đánh số, không ghi đè."""
    d = timeline.require_open(job_id, HUMAN)
    raw = Path(name.replace("\\", "/")).name
    ext = Path(raw).suffix.lower()
    if ext not in UPLOAD_TYPES:
        raise VAError(f"Không nhận file {ext or raw}. Nhận: {', '.join(sorted(UPLOAD_TYPES))}")
    media = d / "media"
    media.mkdir(exist_ok=True)
    stem, n = slugify(Path(raw).stem, 60) or "file", 1
    while (out := media / f"{stem}{'' if n == 1 else f'-{n}'}{ext}").exists():
        n += 1
    return out


def finish_upload(part: Path, out: Path) -> dict[str, Any]:
    try:
        info = probe(part)
    except VAError as e:
        raise VAError("File hỏng hoặc không phải video, ảnh, âm thanh") from e
    if not info["video"] and not info["audio"]:
        raise VAError("File không có hình hay tiếng")
    part.replace(out)
    return {"src": f"media/{out.name}"}


def wave(job_id: str, item_id: str) -> dict[str, Any]:
    """Sóng âm của cả file nguồn, 0..100, WAVE_RATE cột mỗi giây. Có cache."""
    d = jobs.job_dir(job_id)
    item = _item(d, item_id)
    if not item or item["type"] not in ("video", "audio") or item["src"].startswith(("http://", "https://")):
        raise VAError("Mục này không có tiếng")
    src = resolve_source(item["src"], d)
    key = hashlib.sha1(f"{src}|{src.stat().st_mtime_ns}|{WAVE_RATE}".encode()).hexdigest()[:12]
    cache = d / "work" / "editor_waves" / f"{key}.json"
    if not cache.exists():
        with _thumb_slots:
            r = subprocess.run([_bin("ffmpeg"), "-loglevel", "error", "-i", str(src), "-map", "0:a:0", "-ac", "1",
                                "-ar", "8000", "-f", "s16le", "-"], capture_output=True)
        if r.returncode != 0:
            raise VAError(f"Không đọc được tiếng của {src.name}")
        pcm, step = array("h", r.stdout[:len(r.stdout) // 2 * 2]), 8000 // WAVE_RATE
        peaks = [round(max(map(abs, pcm[i:i + step])) / 327.68) for i in range(0, len(pcm), step)]
        cache.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(cache, {"rate": WAVE_RATE, "peaks": peaks})
    return read_json(cache)


def _item(d: Path, item_id: str) -> dict[str, Any] | None:
    return next((i for t in timeline.load(d)["tracks"] for i in t.get("items", []) if i["id"] == item_id), None)


def thumb(job_id: str, item_id: str) -> Path | None:
    d = jobs.job_dir(job_id)
    item = _item(d, item_id)
    if not item or item["type"] not in ("video", "image") or item["src"].startswith(("http://", "https://")):
        return None
    src = resolve_source(item["src"], d)
    return _frame(d, src, item.get("trim_start", 0) if item["type"] == "video" else 0)


def _frame(d: Path, src: Path, at: float) -> Path | None:
    key = hashlib.sha1(f"{src}|{src.stat().st_mtime_ns}|{at}".encode()).hexdigest()[:12]
    out = d / "work" / "editor_thumbs" / f"{key}.jpg"
    with _thumb_slots:
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            r = run([_bin("ffmpeg"), "-y", "-loglevel", "error", "-ss", f"{at:.3f}", "-i", str(src), "-frames:v", "1",
                     "-vf", "scale=-2:96", str(out)])
            if r.returncode != 0 or not out.exists():
                return None
    return out


# ---------------------------------------------------------------- máy chủ

def _inside(root: Path, rel: str) -> Path | None:
    p = (root / rel).resolve()
    return p if p.is_relative_to(root.resolve()) and p.is_file() else None


def _file(p: Path | None, cache: str = "no-cache") -> Response:
    return FileResponse(p, headers={"Cache-Control": cache}) if p else Response(status_code=404)


def _api(fn):
    async def endpoint(request: Request) -> Response:
        body = await request.json() if request.method == "POST" else {}
        try:
            return JSONResponse(await run_in_threadpool(fn, request, body))
        except Conflict as e:
            return JSONResponse({"error": str(e)}, status_code=409)
        except VAError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
    return endpoint


class _LocalOnly:
    """Chặn trang web khác gọi vào máy chủ này: đúng Host, và lệnh ghi phải đến từ chính giao diện."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            h = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
            host = h.get("host", "")
            ok = urlsplit(f"//{host}").hostname in ("127.0.0.1", "localhost")
            if scope["method"] not in ("GET", "HEAD"):
                ok = ok and h.get("origin") == f"http://{host}" and h.get("content-type", "").startswith(
                    ("application/json", "application/octet-stream"))
            if not ok:
                await Response("Không được phép", status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app() -> Any:
    def job(r: Request) -> str:
        return r.path_params["job"]

    async def index(request: Request) -> Response:
        return HTMLResponse((UI_SRC / "index.html").read_text(encoding="utf-8"), headers={"Cache-Control": "no-cache"})

    async def ui(request: Request) -> Response:
        return _file(_inside(UI_OUT, request.path_params["path"]))

    def _media(job_id: str, path: str) -> Path | None:
        try:
            return _inside(jobs.job_dir(job_id) / "public", path)
        except VAError:
            return None

    async def media(request: Request) -> Response:
        return _file(await run_in_threadpool(_media, job(request), request.path_params["path"]))

    async def item_thumb(request: Request) -> Response:
        try:
            return _file(await run_in_threadpool(thumb, job(request), request.path_params["item"]))
        except VAError:
            return Response(status_code=404)

    def _asset(asset_id: str, what: str) -> Path | None:
        from .assets import get
        a = get(asset_id)
        t = a.get("thumb") if what == "thumb" else a["path"] if a["kind"] == "audio" else None
        return Path(t) if t and Path(t).is_file() else None

    async def asset(request: Request) -> Response:
        p = request.path_params
        try:
            return _file(await run_in_threadpool(_asset, p["id"], p["what"]), "max-age=86400")
        except VAError:
            return Response(status_code=404)

    def _own(job_id: str, src: str, what: str) -> Path | None:
        p = _own_file(job_id, src)
        return _frame(jobs.job_dir(job_id), p, 0) if p and what == "thumb" else p

    async def own(request: Request) -> Response:
        try:
            return _file(await run_in_threadpool(_own, job(request), request.query_params.get("src", ""), request.path_params["what"]))
        except VAError:
            return Response(status_code=404)

    async def upload(request: Request) -> Response:
        part = None
        try:
            out = await run_in_threadpool(upload_target, job(request), request.query_params.get("name", ""))
            part = out.with_name(out.name + ".part")
            with part.open("wb") as f:
                async for chunk in request.stream():
                    await run_in_threadpool(f.write, chunk)
            return JSONResponse(await run_in_threadpool(finish_upload, part, out))
        except VAError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        finally:  # đứt giữa chừng hoặc file hỏng: không để lại phần chép dở
            if part:
                part.unlink(missing_ok=True)

    return _LocalOnly(Starlette(routes=[
        Route("/", index),
        Route("/ui/{path:path}", ui),
        Route("/media/{job}/{path:path}", media),
        Route("/api/jobs", _api(lambda r, b: list_jobs())),
        Route("/api/templates", _api(lambda r, b: templates_manifest())),
        Route("/api/fonts", _api(lambda r, b: fonts(r.query_params.get("q", "")))),
        Route("/api/library", _api(lambda r, b: library(r.query_params.get("q", ""), r.query_params["kind"],
                                                        int(r.query_params.get("limit", 60))))),
        Route("/api/assets/{id}/{what:str}", asset),
        Route("/api/jobs/{job}", _api(lambda r, b: open_job(job(r)))),
        Route("/api/jobs/{job}/rev", _api(lambda r, b: {"rev": _hash(jobs.job_dir(job(r))), "access": _access(job(r))})),
        Route("/api/jobs/{job}/staged", _api(lambda r, b: prepare(job(r)))),
        Route("/api/jobs/{job}/history", _api(lambda r, b: history(job(r)))),
        Route("/api/jobs/{job}/thumb/{item}", item_thumb),
        Route("/api/jobs/{job}/wave/{item}", _api(lambda r, b: wave(job(r), r.path_params["item"]))),
        Route("/api/jobs/{job}/media", _api(lambda r, b: own_media(job(r)))),
        Route("/api/jobs/{job}/media/{what}", own),
        Route("/api/jobs/{job}/upload", upload, methods=["POST"]),
        Route("/api/jobs/{job}/save", _api(lambda r, b: save(job(r), b["base"], b["timeline"])), methods=["POST"]),
        Route("/api/jobs/{job}/take", _api(lambda r, b: take(job(r), bool(b.get("force")))), methods=["POST"]),
        Route("/api/jobs/{job}/release", _api(lambda r, b: give_back(job(r))), methods=["POST"]),
    ]))


def build_ui() -> None:
    node = shutil.which("node")
    esbuild = REMOTION_DIR / "node_modules" / "esbuild" / "bin" / "esbuild"
    if not node or not esbuild.exists() or not (REMOTION_DIR / "node_modules" / "@remotion" / "player").exists():
        raise VAError("Thiếu thư viện giao diện. Chạy: npm install --prefix remotion")
    r = subprocess.run([node, str(esbuild), str(UI_SRC / "main.tsx"), "--bundle", "--minify", "--jsx=automatic",
                        "--target=es2022", "--define:process.env.NODE_ENV=\"production\"", "--loader:.woff2=file",
                        "--loader:.woff=file", f"--outdir={UI_OUT}", "--log-level=error"],
                       cwd=REMOTION_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise VAError(f"Dựng giao diện lỗi:\n{r.stderr.strip()[-1500:]}")


def _free_port(port: int) -> int:
    for p in range(port, port + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    raise VAError(f"Các cổng {port}–{port + 19} đều đang bận")


def serve(job_id: str | None, port: int, open_browser: bool) -> None:
    import uvicorn
    if job_id:
        jobs.job_dir(job_id)
    build_ui()
    port = _free_port(port)
    url = f"http://127.0.0.1:{port}/" + (f"#{job_id}" if job_id else "")
    print(f"Trình chỉnh sửa: {url}\nGiữ cửa sổ này mở. Nhấn Ctrl+C để tắt.", flush=True)
    if open_browser:
        threading.Timer(0.8, webbrowser.open, [url]).start()
    try:
        uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")
    finally:  # trả khoá để agent làm tiếp được
        for j in jobs.list_jobs():
            if j["locked_by"] == HUMAN:
                jobs.release(j["id"], HUMAN)
