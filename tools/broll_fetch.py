"""Find and fetch licensed stock B-roll for a short, with a licence record per clip.

Two steps, so the editor (human or agent) chooses and nothing is mass-downloaded:

  search  query -> candidates + a thumbnail contact sheet to look at
  get     one chosen candidate -> video file + entry in library.json

Usage:
  python broll_fetch.py search "sydney suburb aerial" [--provider pixabay|pexels]
         [--orientation any|portrait|landscape] [--min-duration 4] [--n 6]
  python broll_fetch.py get pixabay 12345
  python broll_fetch.py list

Keys come from the environment only and are never printed:
  PIXABAY_API_KEY or PIXABAY_API_KEY_FILE (path to a file holding the key)
  PEXELS_API_KEY  or PEXELS_API_KEY_FILE

Output, under <repo>/library/ (or --library):
  broll/<provider>_<id>/video.mp4   the chosen rendition, never modified
  broll/<provider>_<id>/thumb.jpg   preview frame
  sheets/<query-slug>.jpg           numbered contact sheet of the last search
  library.json                      every fetched clip with source, author and licence
  .cache/                           search responses, reused for 24 h (Pixabay API terms)

Exit codes: 0 ok, 2 bad input or no key, 3 provider rate limit or HTTP error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

DEFAULT_LIBRARY = Path(__file__).resolve().parent.parent / "library"
CACHE_TTL_S = 24 * 3600
USER_AGENT = "broll-fetch/0.1"
TIMEOUT_S = 30
SHORT_H = 1920  # target height of a 1080x1920 short

LICENCES = {
    "pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"),
    "pexels": ("Pexels License", "https://www.pexels.com/license/"),
}

# Words in tags or titles that need a human look before use (licence and Consumer Law risks).
RISK_WORDS = {
    "people": {"person", "people", "man", "men", "woman", "women", "girl", "boy", "child",
               "children", "kid", "kids", "baby", "face", "portrait", "couple", "family",
               "crowd", "businessman", "businesswoman", "worker", "selfie"},
    "brand": {"logo", "brand", "trademark", "iphone", "apple", "samsung", "nike", "coca",
              "cola", "starbucks", "mcdonalds", "google", "tesla"},
    "property": {"house", "home", "apartment", "villa", "mansion", "realestate", "estate",
                 "property", "condo", "townhouse"},
}


class FetchError(Exception):
    def __init__(self, msg: str, code: int = 3):
        super().__init__(msg)
        self.code = code


# ---------- pure helpers (unit-tested) ----------

def slugify(text: str, max_len: int = 48) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:max_len] or "query"


def words_of(text: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", text.lower()) if w}


def risk_flags(tags: list[str]) -> list[str]:
    words = set()
    for t in tags:
        words |= words_of(t)
        words.add(re.sub(r"[^a-z0-9]", "", t.lower()))
    return sorted(k for k, vocab in RISK_WORDS.items() if words & vocab)


def upscale_for_short(width: int, height: int) -> float:
    """Scale factor needed to fill 1080x1920 by cropping. Above ~1.2 looks soft."""
    if not width or not height:
        return float("inf")
    if width / height >= 9 / 16:          # wider than 9:16: crop sides, height decides
        return round(SHORT_H / height, 2)
    return round(1080 / width, 2)          # taller: crop top/bottom, width decides


def orientation_of(width: int, height: int) -> str:
    if width > height:
        return "landscape"
    if height > width:
        return "portrait"
    return "square"


def normalize_pixabay(hit: dict) -> dict:
    vids = hit.get("videos", {})
    best = None
    for name in ("large", "medium", "small"):
        v = vids.get(name) or {}
        if v.get("url") and v.get("width"):
            best = {"name": name, "url": v["url"], "width": v["width"], "height": v["height"],
                    "size": v.get("size", 0)}
            break
    thumb = (vids.get("medium") or {}).get("thumbnail") or (vids.get("small") or {}).get("thumbnail")
    tags = [t.strip() for t in hit.get("tags", "").split(",") if t.strip()]
    w, h = (best["width"], best["height"]) if best else (0, 0)
    return {
        "provider": "pixabay",
        "id": str(hit["id"]),
        "page_url": hit.get("pageURL", ""),
        "author": hit.get("user", ""),
        "author_url": f"https://pixabay.com/users/{hit.get('user', '')}-{hit.get('user_id', '')}/",
        "duration": hit.get("duration", 0),
        "width": w,
        "height": h,
        "orientation": orientation_of(w, h),
        "upscale_9x16": upscale_for_short(w, h),
        "tags": tags,
        "risk_flags": risk_flags(tags),
        "thumb_url": thumb,
        "rendition": best,
    }


def normalize_pexels(video: dict) -> dict:
    files = [f for f in video.get("video_files", [])
             if f.get("file_type") == "video/mp4" and f.get("width") and f.get("link")]
    # highest resolution up to 4K
    files.sort(key=lambda f: (f["width"] * f["height"] <= 3840 * 2160, f["width"] * f["height"]),
               reverse=True)
    best = None
    if files:
        f = files[0]
        best = {"name": f.get("quality", ""), "url": f["link"], "width": f["width"],
                "height": f["height"], "size": 0}
    slug = video.get("url", "").rstrip("/").split("/")[-1]
    tags = [w for w in re.sub(r"-\d+$", "", slug).split("-") if w]
    tags += [t for t in video.get("tags", []) if isinstance(t, str)]
    w, h = (best["width"], best["height"]) if best else (video.get("width", 0), video.get("height", 0))
    user = video.get("user") or {}
    return {
        "provider": "pexels",
        "id": str(video["id"]),
        "page_url": video.get("url", ""),
        "author": user.get("name", ""),
        "author_url": user.get("url", ""),
        "duration": video.get("duration", 0),
        "width": w,
        "height": h,
        "orientation": orientation_of(w, h),
        "upscale_9x16": upscale_for_short(w, h),
        "tags": tags,
        "risk_flags": risk_flags(tags),
        "thumb_url": video.get("image", ""),
        "rendition": best,
    }


def keep_candidate(c: dict, orientation: str, min_duration: float) -> bool:
    if not c["rendition"] or c["duration"] < min_duration:
        return False
    return orientation == "any" or c["orientation"] == orientation


# ---------- I/O ----------

def api_key(provider: str) -> str:
    env = f"{provider.upper()}_API_KEY"
    key = os.environ.get(env, "").strip()
    if not key and os.environ.get(env + "_FILE"):
        key = Path(os.environ[env + "_FILE"]).read_text(encoding="utf-8").strip()
    if not key:
        raise FetchError(f"{env} (or {env}_FILE) is not set", code=2)
    return key


def http_get(url: str, *, params=None, headers=None, stream=False) -> requests.Response:
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    r = requests.get(url, params=params, headers=h, timeout=TIMEOUT_S, stream=stream)
    if r.status_code == 429:
        raise FetchError(f"rate limit hit at {url.split('?')[0]}; wait and retry later")
    if r.status_code >= 400:
        raise FetchError(f"HTTP {r.status_code} from {url.split('?')[0]}")
    return r


def cached_json(lib: Path, provider: str, params: dict, fetch) -> dict:
    cache = lib / ".cache"
    cache.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(json.dumps([provider, params], sort_keys=True).encode()).hexdigest()[:16]
    path = cache / f"{provider}_{digest}.json"
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL_S:
        return json.loads(path.read_text(encoding="utf-8"))
    data = fetch()
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def search_provider(lib: Path, provider: str, query: str, orientation: str, per_page: int) -> list[dict]:
    if provider == "pixabay":
        params = {"q": query[:100], "video_type": "film", "safesearch": "true",
                  "per_page": per_page, "order": "popular"}
        key = api_key("pixabay")
        data = cached_json(lib, provider, params, lambda: http_get(
            "https://pixabay.com/api/videos/", params={**params, "key": key}).json())
        return [normalize_pixabay(h) for h in data.get("hits", [])]
    if provider == "pexels":
        params = {"query": query, "per_page": min(per_page, 80)}
        if orientation != "any":
            params["orientation"] = orientation
        key = api_key("pexels")
        data = cached_json(lib, provider, params, lambda: http_get(
            "https://api.pexels.com/v1/videos/search", params=params,
            headers={"Authorization": key}).json())
        return [normalize_pexels(v) for v in data.get("videos", [])]
    raise FetchError(f"unknown provider {provider}", code=2)


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with http_get(url, stream=True) as r, open(tmp, "wb") as f:
        for chunk in r.iter_content(1 << 16):
            f.write(chunk)
    tmp.replace(dest)
    return dest


def contact_sheet(cands: list[dict], thumbs: list[Path | None], out: Path, title: str) -> Path:
    cols, tw, th, lab = 3, 384, 216, 44
    rows = (len(cands) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, 36 + rows * (th + lab)), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=15)
    draw.text((8, 8), title, fill="black", font=font)
    for i, (c, tpath) in enumerate(zip(cands, thumbs, strict=True)):
        x, y = (i % cols) * tw, 36 + (i // cols) * (th + lab)
        if tpath and tpath.exists():
            im = Image.open(tpath).convert("RGB")
            im.thumbnail((tw - 8, th - 8))
            sheet.paste(im, (x + (tw - im.width) // 2, y + (th - im.height) // 2))
        flags = ",".join(c["risk_flags"]) or "-"
        draw.text((x + 6, y + th), f"#{i + 1} {c['provider']} {c['id']}  {c['duration']}s  "
                  f"{c['width']}x{c['height']}", fill="black", font=font)
        draw.text((x + 6, y + th + 20), f"upscale x{c['upscale_9x16']}  risk: {flags}",
                  fill="firebrick" if c["risk_flags"] else "dimgray", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return out


def load_library(lib: Path) -> list[dict]:
    p = lib / "library.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def save_library(lib: Path, items: list[dict]) -> None:
    p = lib / "library.json"
    tmp = p.with_suffix(".json.part")
    tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


# ---------- commands ----------

def cmd_search(a) -> dict:
    lib = Path(a.library)
    cands = search_provider(lib, a.provider, a.query, a.orientation, a.per_page)
    cands = [c for c in cands if keep_candidate(c, a.orientation, a.min_duration)][: a.n]
    thumbs = []
    for c in cands:
        t = lib / ".cache" / "thumbs" / f"{c['provider']}_{c['id']}.jpg"
        try:
            thumbs.append(t if t.exists() else download(c["thumb_url"], t))
        except (FetchError, requests.RequestException):
            thumbs.append(None)
    sheet = contact_sheet(cands, thumbs, lib / "sheets" / f"{slugify(a.query)}.jpg",
                          f'"{a.query}"  ({a.provider}, {a.orientation})')
    (lib / "sheets" / f"{slugify(a.query)}.json").write_text(json.dumps(cands, indent=2), encoding="utf-8")
    return {"query": a.query, "sheet": str(sheet), "candidates": [
        {k: c[k] for k in ("provider", "id", "duration", "width", "height", "orientation",
                           "upscale_9x16", "risk_flags", "tags")} for c in cands]}


def find_cached_candidate(lib: Path, provider: str, clip_id: str) -> dict | None:
    """The candidate (with its download URL) from a cached search result, if any search saw it."""
    for f in (lib / "sheets").glob("*.json"):
        for c in json.loads(f.read_text(encoding="utf-8")):
            if c["provider"] == provider and c["id"] == clip_id:
                return c
    return None


def fetch_files(lib: Path, cand: dict, provider: str, clip_id: str) -> Path:
    """Download the clip (and its thumbnail) into library/broll/<provider>_<id>/."""
    folder = lib / "broll" / f"{provider}_{clip_id}"
    video = download(cand["rendition"]["url"], folder / "video.mp4")
    if cand.get("thumb_url"):
        try:
            download(cand["thumb_url"], folder / "thumb.jpg")
        except (FetchError, requests.RequestException):
            pass
    return video


def cmd_get(a) -> dict:
    lib = Path(a.library)
    clip_id = str(a.id)
    items = load_library(lib)
    existing = next((it for it in items if it["provider"] == a.provider and it["id"] == clip_id), None)
    if existing and (lib / existing["path"]).is_file():
        return {"status": "already_in_library", "file_present": True, **existing}
    cand = find_cached_candidate(lib, a.provider, clip_id)
    if existing and not cand:
        # library/broll/ is not in git, so a record can outlive its file (a fresh checkout, a cleaned folder).
        raise FetchError(f"{a.provider} {clip_id} is in library.json but its file {existing['path']} is missing, "
                         "and no cached search result has its download link. Run a search that returns it, then get "
                         "again.", code=2)
    if not cand:
        raise FetchError(f"{a.provider} {clip_id} not in any search result; run search first", code=2)
    video = fetch_files(lib, cand, a.provider, clip_id)
    sha256 = hashlib.sha256(video.read_bytes()).hexdigest()
    if existing:
        changed = sha256 != existing.get("sha256")
        existing.update(path=str(video.relative_to(lib)).replace("\\", "/"), sha256=sha256, bytes=video.stat().st_size,
                        refetched_at=datetime.now(UTC).isoformat(timespec="seconds"))
        save_library(lib, items)
        return {"status": "re-downloaded", "sha256_changed": changed, **existing}
    lic_name, lic_url = LICENCES[a.provider]
    entry = {
        "provider": a.provider, "id": clip_id, "kind": "broll",
        "path": str(video.relative_to(lib)).replace("\\", "/"),
        "sha256": sha256,
        "bytes": video.stat().st_size,
        "duration": cand["duration"], "width": cand["width"], "height": cand["height"],
        "upscale_9x16": cand["upscale_9x16"],
        "page_url": cand["page_url"], "author": cand["author"], "author_url": cand["author_url"],
        "licence": lic_name, "licence_url": lic_url,
        "tags": cand["tags"], "risk_flags": cand["risk_flags"],
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    items.append(entry)
    save_library(lib, items)
    return {"status": "added", **entry}


def cmd_list(a) -> dict:
    lib = Path(a.library)
    items = load_library(lib)
    return {"count": len(items), "missing_files": sum(not (lib / it["path"]).is_file() for it in items), "items": [
        {**{k: it[k] for k in ("provider", "id", "path", "duration", "licence", "risk_flags")},
         "file_present": (lib / it["path"]).is_file()} for it in items]}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--library", default=str(DEFAULT_LIBRARY))
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--provider", default="pixabay", choices=["pixabay", "pexels"])
    s.add_argument("--orientation", default="any", choices=["any", "portrait", "landscape"])
    s.add_argument("--min-duration", type=float, default=4)
    s.add_argument("--n", type=int, default=6)
    s.add_argument("--per-page", type=int, default=30)
    g = sub.add_parser("get")
    g.add_argument("provider", choices=["pixabay", "pexels"])
    g.add_argument("id")
    sub.add_parser("list")
    a = p.parse_args(argv)
    try:
        out = {"search": cmd_search, "get": cmd_get, "list": cmd_list}[a.cmd](a)
    except FetchError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return e.code
    except requests.RequestException as e:
        print(json.dumps({"error": f"network: {type(e).__name__}"}), file=sys.stderr)
        return 3
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
