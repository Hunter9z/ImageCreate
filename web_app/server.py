import asyncio
import json
import mimetypes
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import unicodedata
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import aiohttp
import psutil

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
DATA_DIR = APP_DIR / "data"
GALLERY_DIR = DATA_DIR / "images"
VIDEO_WF_DIR = DATA_DIR / "video_workflows"
STYLE_THUMBS_DIR = DATA_DIR / "style_thumbs"
HISTORY_FILE = DATA_DIR / "history.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
GALLERY_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_WF_DIR.mkdir(parents=True, exist_ok=True)
STYLE_THUMBS_DIR.mkdir(parents=True, exist_ok=True)

def _load_paths_config() -> dict:
    cfg_file = APP_DIR / "paths_config.json"
    if cfg_file.exists():
        try:
            return json.loads(cfg_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


_PATHS_CFG = _load_paths_config()
_DEFAULT_WF = APP_DIR.parent / "workflow" / "xuong_anh_krea2_api.json"
WF_PATH = Path(_PATHS_CFG.get("workflow_path") or (_DEFAULT_WF if _DEFAULT_WF.exists() else r"D:\AI Space\workflow\goi_xuong_anh_krea2\workflow\xuong_anh_krea2_api.json"))
COMFY_URL = str(_PATHS_CFG.get("comfy_url") or "http://127.0.0.1:8188").rstrip("/")
COMFY_OUT = Path(_PATHS_CFG.get("comfy_output") or r"D:\Comfy-Desktop\ComfyUI-Shared\output")
COMFY_IN = Path(_PATHS_CFG.get("comfy_input") or r"D:\Comfy-Desktop\ComfyUI-Shared\input")
MODELS_ROOT = Path(_PATHS_CFG.get("models_root") or r"D:\Comfy-Desktop\ComfyUI-Shared\models")
COMFY_DIR = Path(_PATHS_CFG.get("comfy_dir") or r"D:\Comfy-Desktop\ComfyUI-Installs\ComfyUI (1)\ComfyUI")
COMFY_PYTHON = Path(_PATHS_CFG.get("comfy_python") or (COMFY_DIR / ".venv" / "Scripts" / "python.exe"))
EXTRA_MODEL_PATHS_CONFIGS = _PATHS_CFG.get("extra_model_paths_configs")
if EXTRA_MODEL_PATHS_CONFIGS is None:
    EXTRA_MODEL_PATHS_CONFIGS = []

STYLES = {
    "anime_phim": {
        "label": "Anime Mix",
        "switches": {"81": True, "70": False, "80": False, "100": False},
    },
    "mecha": {
        "label": "Mecha_LinhThu_LinhThe",
        "switches": {"81": False, "70": True, "80": False, "100": False},
    },
    "thuy_mac": {
        "label": "Thủy mặc",
        "switches": {"81": False, "70": False, "80": True, "100": False},
    },
    "kiem_troi": {
        "label": "Fantasy Art",
        "switches": {"81": False, "70": False, "80": False, "100": True},
    },
    "niji_sweet": {
        "label": "Niji Sweet Spot",
        "switches": {"81": False, "70": False, "80": False, "100": False},
    },
    "anime_in_real": {
        "label": "Anime in real",
        "switches": {"81": False, "70": False, "80": False, "100": False},
    },
    "horror": {
        "label": "Horror",
        "switches": {"81": False, "70": False, "80": False, "100": False},
    },
}

ASPECT_RATIOS = [
    "9:16 (Portrait Widescreen)",
    "16:9 (Widescreen)",
    "1:1 (Square)",
    "2:3 (Portrait Photo)",
    "3:2 (Photo)",
    "3:4 (Portrait Standard)",
    "4:3 (Standard)",
    "21:9 (Ultrawide)",
]

STUDIO2_LORAS_FILE = DATA_DIR / "studio2_loras.json"
STUDIO2_STYLES = {
    "real": {
        "label": "Real",
        "branch": "real",
        "base_model": "krea2_photographic_turbo_fp8_scaled.safetensors",
        "default_loras": [
            {"name": "Verite_realism.safetensors", "strength": 0.85, "enabled": True},
        ],
    },
    "anime_mi": {
        "label": "Anime Mĩ",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "krea2-masterpieces-v51.safetensors", "strength": 1.2, "enabled": True},
            {"name": "Krea_2_zidiusArt_Melancholy_v2.safetensors", "strength": 0.9, "enabled": True},
            {"name": "ImpressionismKrea2Raw.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "anim": {
        "label": "anim",
        "branch": "anime",
        "arch": "sdxl",
        "base_model": "animagine-xl-4.0-opt.safetensors",
        "default_loras": [
            {"name": "NSFWFilterXL_animagine.safetensors", "strength": 1.0, "enabled": True},
        ],
    },
    "yume": {
        "label": "Yume",
        "branch": "anime",
        "arch": "sdxl",
        "base_model": "Nuke_ILYumeA21.safetensors",
        "default_loras": [],
    },
    "semi_real": {
        "label": "semi-real",
        "branch": "real",
        "arch": "qwen_edit_2511",
        "base_model": "qwen_image_edit_2511_fp8mixed.safetensors",
        "default_loras": [
            {"name": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", "strength": 1.0, "enabled": True},
            {"name": "AnythingtoRealCharacters2511_20.safetensors", "strength": 1.0, "enabled": True},
        ],
    },
    "mj_v2": {
        "label": "MJ_V2",
        "branch": "real",
        "arch": "mj_v2",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "Krea_2_zidiusArt_Melancholy_v2.safetensors", "strength": 0.6, "enabled": True},
            {"name": "TJFilmStyleKrea2_V2.safetensors", "strength": 0.4, "enabled": True},
            {"name": "detail_slider_krea2_loraholic.safetensors", "strength": 0.6, "enabled": True},
            {"name": "Krea2-另类现实alternative_reality_v1p.safetensors", "strength": 0.5, "enabled": True},
            {"name": "krea2-Cc-MJ-影视柔光.safetensors", "strength": 0.55, "enabled": True},
            {"name": "krea2-Cc-MJ-风格滤镜.safetensors", "strength": 0.6, "enabled": True},
        ],
    },
    "absolute_cine": {
        "label": "Absolute_Cine",
        "branch": "real",
        "base_model": "krea2_photographic_turbo_fp8_scaled.safetensors",
        "default_loras": [
            {"name": "Absolute_Cinema_-_KREA2_epoch_10.safetensors", "strength": 0.85, "enabled": True},
        ],
    },
    "anime_phim": {
        "label": "Anime Mix",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "krea2-masterpieces-v51.safetensors", "strength": 1.2, "enabled": True},
            {"name": "Krea_2_zidiusArt_Melancholy_v2.safetensors", "strength": 0.9, "enabled": True},
            {"name": "ImpressionismKrea2Raw.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "mecha": {
        "label": "Mecha_LinhThu_LinhThe",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "TJFilmStyleKrea2_V2.safetensors", "strength": 0.9, "enabled": True},
            {"name": "krea2-Cc-MJ-影视柔光.safetensors", "strength": 0.55, "enabled": True},
            {"name": "krea2-Cc-MJ-风格滤镜.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "thuy_mac": {
        "label": "Thủy mặc",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "inkwash_wheeman.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "kiem_troi": {
        "label": "Fantasy Art",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "krea2_qban_chibi_AURORAL-1.0.safetensors", "strength": 1.0, "enabled": True},
            {"name": "kok0ya-krea-krea-2-base-epoch-10.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "niji_sweet": {
        "label": "Niji Sweet Spot",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "trigger": "@NJSW33T, ",
        "default_loras": [
            {"name": "Niji_Sweet_Spot_Krea2_v2A.safetensors", "strength": 0.85, "enabled": True},
            {"name": "krea2_koukouya_sytle_c1-st3000.safetensors", "strength": 0.75, "enabled": True},
        ],
    },
    "k2_chalk": {
        # the K2 Editorial author's 白垩光 stack (Krea2-白垩光标准档.json): krea-2-turbo, euler/simple, 6 LoRAs + trigger words.
        # Afterlight_v1 stands in for light_c1-st2000, z3zz4-k2-5 for z3zz4-k2-4 (versions the user has)
        "label": "K2 phấn trắng",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "sampler": "euler",
        "scheduler": "simple",
        "trigger": "baka, wlop style, ",
        "default_loras": [
            {"name": "wlop_c1-st4000.safetensors", "strength": 0.4, "enabled": True},
            {"name": "Afterlight_v1.safetensors", "strength": 0.4, "enabled": True},
            {"name": "Krea2Rella_c1-st8000.safetensors", "strength": 0.4, "enabled": True},
            {"name": "KREA_MIDJ_1.safetensors", "strength": 0.5, "enabled": True},
            {"name": "z3zz4-k2-5_c1-st6000.safetensors", "strength": 0.55, "enabled": True},
            {"name": "si_(wooupp)_000001000.safetensors", "strength": 0.6, "enabled": True},
        ],
    },
    "anima_a": {
        # Anima Wardrobe author's recipe A (docs/LoRA使用指南.md): 29B Anima + turbo 0.85 + light-concepts 0.3,
        # 16 steps cfg 2 er_sde/beta, then x1.5 upscale + low-denoise pass (pixel lanczos, 0.35: the author's latent+0.2 was blurry here).
        # Async's MIX stands in for anima29B_v10; masterpiece-v51 0.6 (author: "safest boost"; never with highres-boost)
        "label": "Anima A (tác giả)",
        "branch": "anime",
        "trigger": "very aesthetic, ",
        "arch": "anima",
        "base_model": "Async's_MIX_ANIMA29B_V1_MODEL.safetensors",
        "steps": 16, "cfg": 2.0, "sampler": "er_sde", "scheduler": "beta",
        "hires": {"mode": "pixel", "scale": 1.5, "steps": 8, "denoise": 0.35},  # latent bilinear + 0.2 (author's) came out blurry
        "negative": "worst quality, low quality, score_1, score_2, score_3, lowres, jpeg artifacts, blurry, bad anatomy, extra limbs, deformed hands, extra digits, text, watermark, signature, glossy skin, shiny skin, oily skin, wet look, heavy makeup",
        "default_loras": [
            {"name": "anima-turbo-lora-v0.2.safetensors", "strength": 0.85, "enabled": True},
            {"name": "anima-base-1-light-concepts-v31.safetensors", "strength": 0.3, "enabled": True},
            {"name": "anima-base-1-masterpiece-v51.safetensors", "strength": 0.6, "enabled": True},
        ],
    },
    "anima_watercolor": {
        # author's recipe B with WaterColorAnima standing in for mona_watercolor (trained tags: arsmjstyle, watercolor (medium),
        # traditional media). Masterpiece must stay off here (author: it flattens the watercolour away)
        "label": "Anima màu nước",
        "branch": "anime",
        "arch": "anima",
        "base_model": "Async's_MIX_ANIMA29B_V1_MODEL.safetensors",
        "steps": 16, "cfg": 2.0, "sampler": "er_sde", "scheduler": "beta",
        "hires": {"mode": "pixel", "scale": 1.5, "steps": 8, "denoise": 0.35},  # latent bilinear + 0.2 (author's) came out blurry
        "trigger": "arsmjstyle, watercolor (medium), traditional media, ",
        "negative": "worst quality, low quality, score_1, score_2, score_3, lowres, jpeg artifacts, blurry, bad anatomy, extra limbs, deformed hands, extra digits, text, watermark, signature",
        "default_loras": [
            {"name": "anima-turbo-lora-v0.2.safetensors", "strength": 0.85, "enabled": True},
            {"name": "anima-base-1-light-concepts-v31.safetensors", "strength": 0.3, "enabled": True},
            {"name": "WaterColorAnima.safetensors", "strength": 1.0, "enabled": True},
        ],
    },
    "anima_gouache": {
        # author's recipe C: no turbo, gouache 0.8, 28 steps cfg 4.5 sgm_uniform; best on dark/black backgrounds
        "label": "Anima màu bột (nền tối)",
        "branch": "anime",
        "arch": "anima",
        "base_model": "Async's_MIX_ANIMA29B_V1_MODEL.safetensors",
        "steps": 28, "cfg": 4.5, "sampler": "er_sde", "scheduler": "sgm_uniform",
        "hint": "Hợp nền đen/tối; nền trắng sẽ làm nhân vật bé lại ở góc.",
        "negative": "worst quality, low quality, score_1, score_2, score_3, lowres, jpeg artifacts, blurry, bad anatomy, extra limbs, deformed hands, extra digits, text, watermark, signature",
        "default_loras": [
            {"name": "gouache_AN2.9B_v1.safetensors", "strength": 0.8, "enabled": True},
        ],
    },
    "anime_in_real": {
        "label": "Anime in real",
        "branch": "anime",
        "base_model": "krea-2-turbo.safetensors",
        "trigger": "Kani2reR, ",
        "default_loras": [
            {"name": "Krea_2_in_real_krea2_3320272_epoch_20.safetensors", "strength": 0.9, "enabled": True},
        ],
    },
    "horror": {
        "label": "Horror",
        "branch": "real",
        "base_model": "krea-2-turbo.safetensors",
        "default_loras": [
            {"name": "CinematicStaging_DarkMood_Hard_v1.0.safetensors", "strength": 0.6, "enabled": True},
            {"name": "krea2-Cc-MJ-影视柔光.safetensors", "strength": 0.6, "enabled": True},
        ],
    },
}

# --- user-added Studio2 styles (Krea 2 base + LoRA mix), kept in data/custom_styles.json ---
CUSTOM_STYLES_FILE = DATA_DIR / "custom_styles.json"
BUILTIN_STUDIO2_KEYS = set(STUDIO2_STYLES.keys())


def _load_custom_styles() -> dict:
    if CUSTOM_STYLES_FILE.exists():
        try:
            data = json.loads(CUSTOM_STYLES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_custom_styles(data: dict) -> None:
    CUSTOM_STYLES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _list_krea_base_models() -> list[str]:
    root = MODELS_ROOT / "diffusion_models"
    found = sorted(p.name for p in root.glob("*.safetensors") if "krea" in p.name.lower()) if root.exists() else []
    return found or ["krea-2-turbo.safetensors", "krea2_photographic_turbo_fp8_scaled.safetensors"]


ANIMA_TEXT_ENCODER = "qwen_3_06b_base.safetensors"


def _list_sdxl_checkpoints() -> list[str]:
    root = MODELS_ROOT / "checkpoints"
    return sorted((p.name for p in root.glob("*.safetensors")
                   if not p.name.lower().startswith("sam") and "anima" not in p.name.lower()), key=str.lower) if root.exists() else []


def _list_anima_models() -> list[str]:
    """Anima diffusion-only weights (need the Qwen3 0.6B text encoder + qwen_image_vae)."""
    root = MODELS_ROOT / "diffusion_models"
    if not root.exists() or not (MODELS_ROOT / "text_encoders" / ANIMA_TEXT_ENCODER).exists():
        return []
    return sorted((p.name for p in root.glob("*.safetensors") if "anima" in p.name.lower()), key=str.lower)


def _list_style_bases() -> list[dict]:
    return ([{"name": n, "arch": ""} for n in _list_krea_base_models()] + [{"name": n, "arch": "sdxl"} for n in _list_sdxl_checkpoints()]
            + [{"name": n, "arch": "anima"} for n in _list_anima_models()])


# merged after the folder loop above, so adding a style never creates folders
STUDIO2_OVERRIDES_FILE = DATA_DIR / "studio2_overrides.json"
CIVITAI_CONFIG_FILE = DATA_DIR / "civitai_config.json"


def _load_civitai_key() -> str:
    if CIVITAI_CONFIG_FILE.exists():
        try:
            d = json.loads(CIVITAI_CONFIG_FILE.read_text(encoding="utf-8"))
            return str(d.get("api_key", "") or "").strip()
        except Exception:
            pass
    return ""


def _civitai_thumb(url: str) -> str:
    if not url:
        return ""
    return re.sub(r"/original=true/", "/width=450/", url)


def _civitai_search(query: str = "", model_type: str = "LORA", base_model: str = "", sort: str = "Highest Rated", page: int = 1, cursor: str = "", nsfw: bool = False) -> dict:
    import urllib.parse
    nsfw = False  # Always restrict Civitai search to SFW models and previews
    params = [("limit", "20")]
    if query:
        params.append(("query", query))
        if cursor:
            params.append(("cursor", cursor))
    else:
        params.append(("page", str(max(1, page))))
    if model_type and model_type != "All":
        params.append(("types", model_type))
    if base_model:
        params.append(("baseModels", base_model))
    if sort:
        params.append(("sort", sort))
    params.append(("nsfw", "false"))
    url = "https://civitai.com/api/v1/models?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": "Mozilla/5.0"}
    api_key = _load_civitai_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8"))
    items_out = []
    for m in (data.get("items") or []):
        if m.get("nsfw"):
            continue
        vers_out = []
        for v in (m.get("modelVersions") or [])[:5]:
            imgs = []
            for im in (v.get("images") or []):
                u = str(im.get("url") or "").strip()
                nsfw_lvl = int(im.get("nsfwLevel", 1) or 1)
                if u and im.get("type", "image") == "image" and not im.get("nsfw") and nsfw_lvl <= 1:
                    imgs.append({"url": _civitai_thumb(u), "full": u, "nsfwLevel": nsfw_lvl})
            files = []
            for f in (v.get("files") or []):
                if f.get("downloadUrl"):
                    files.append({
                        "name": str(f.get("name") or "").strip(),
                        "size_mb": round(float(f.get("sizeKB") or 0) / 1024.0, 1),
                        "downloadUrl": str(f.get("downloadUrl")),
                        "primary": bool(f.get("primary")),
                    })
            if files:
                vers_out.append({
                    "id": v.get("id"),
                    "name": v.get("name") or "",
                    "baseModel": v.get("baseModel") or "",
                    "trainedWords": v.get("trainedWords") or [],
                    "images": imgs[:4],
                    "files": files,
                })
        if not vers_out:
            continue
        thumb = ""
        for v in vers_out:
            if v["images"]:
                thumb = v["images"][0]["url"]
                break
        stats = m.get("stats") or {}
        items_out.append({
            "id": m.get("id"),
            "name": m.get("name") or "",
            "type": m.get("type") or "",
            "nsfw": bool(m.get("nsfw")),
            "creator": (m.get("creator") or {}).get("username") or "",
            "downloads": stats.get("downloadCount", 0),
            "rating": stats.get("rating", 0),
            "thumb": thumb,
            "versions": vers_out,
        })
    meta = data.get("metadata") or {}
    return {"items": items_out, "nextPage": meta.get("nextPage"), "nextCursor": meta.get("nextCursor"), "currentPage": meta.get("currentPage", page)}


def _run_civitai_download_job(job_id: str, url: str, filename: str, model_type: str) -> None:
    sub_dir = "checkpoints" if str(model_type).lower() == "checkpoint" else "loras"
    target_dir = MODELS_ROOT / sub_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    dest = target_dir / safe_name
    part = target_dir / f"{safe_name}.part"
    with JOBS_LOCK:
        JOBS[job_id]["status"] = "running"
        JOBS[job_id]["started_at"] = time.time()
        JOBS[job_id]["step_text"] = "Đang kết nối Civitai..."
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        api_key = _load_civitai_key()
        dl_url = url
        if api_key and "token=" not in dl_url:
            sep = "&" if "?" in dl_url else "?"
            dl_url = f"{dl_url}{sep}token={api_key}"
        req = urllib.request.Request(dl_url, headers=headers)
        with urllib.request.urlopen(req, timeout=120) as r:
            ctype = str(r.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "application/json" in ctype:
                raise RuntimeError("Civitai yêu cầu đăng nhập — hãy nhập Civitai API Key ở góc trên rồi tải lại!")
            total = int(r.headers.get("Content-Length") or 0)
            downloaded = 0
            first_chunk = True
            with open(part, "wb") as f:
                while True:
                    chunk = r.read(1024 * 512)
                    if not chunk:
                        break
                    if first_chunk:
                        first_chunk = False
                        low = chunk[:64].lstrip().lower()
                        if low.startswith(b"<!doctype") or low.startswith(b"<html") or low.startswith(b"{"):
                            raise RuntimeError("Civitai trả về trang đăng nhập/lỗi — hãy nhập Civitai API Key rồi tải lại!")
                        if safe_name.lower().endswith(".safetensors") and len(chunk) >= 9:
                            import struct
                            hdr_len = struct.unpack("<Q", chunk[:8])[0]
                            if hdr_len > 100_000_000 or chunk[8:9] != b"{":
                                raise RuntimeError("File tải về không phải safetensors hợp lệ (có thể cần Civitai API Key).")
                    f.write(chunk)
                    downloaded += len(chunk)
                    pct = int(downloaded * 100 / total) if total > 0 else 0
                    mb_done = round(downloaded / (1024 * 1024), 1)
                    mb_tot = round(total / (1024 * 1024), 1) if total > 0 else "?"
                    with JOBS_LOCK:
                        JOBS[job_id]["progress"] = pct
                        JOBS[job_id]["step_text"] = f"{mb_done}/{mb_tot} MB"
        if dest.exists():
            dest.unlink()
        part.rename(dest)
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "done"
            JOBS[job_id]["progress"] = 100
            JOBS[job_id]["finished_at"] = time.time()
            JOBS[job_id]["result"] = {"filename": safe_name, "folder": sub_dir, "path": str(dest)}
    except Exception as e:
        try:
            if part.exists():
                part.unlink()
        except Exception:
            pass
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["finished_at"] = time.time()
            JOBS[job_id]["error"] = f"Lỗi tải từ Civitai: {e}"


def _load_studio2_overrides() -> dict:
    if STUDIO2_OVERRIDES_FILE.exists():
        try:
            data = json.loads(STUDIO2_OVERRIDES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_studio2_overrides(data: dict) -> None:
    STUDIO2_OVERRIDES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


for _ck, _cv in _load_custom_styles().items():
    if _ck not in BUILTIN_STUDIO2_KEYS and isinstance(_cv, dict) and _cv.get("label") and _cv.get("base_model"):
        STUDIO2_STYLES[_ck] = {"label": _cv["label"], "branch": _cv.get("branch", "real"), "base_model": _cv["base_model"], "trigger": _cv.get("trigger", ""),
                               "default_loras": _cv.get("default_loras", []), "custom": True}
        if _cv.get("arch"):
            STUDIO2_STYLES[_ck]["arch"] = _cv["arch"]
        if _cv.get("hint"):
            STUDIO2_STYLES[_ck]["hint"] = _cv["hint"]

for _ok, _ov in _load_studio2_overrides().items():
    if _ok in STUDIO2_STYLES and isinstance(_ov, dict):
        for _f in ("label", "branch", "base_model", "arch", "trigger", "hint"):
            if _f in _ov:
                STUDIO2_STYLES[_ok][_f] = _ov[_f]

STUDIO2_ASPECT_RATIOS = {
    "9:16 (Portrait Widescreen)": (832, 1472),
    "16:9 (Widescreen)": (1472, 832),
    "1:1 (Square)": (1024, 1024),
    "2:3 (Portrait Photo)": (960, 1440),
    "3:2 (Photo)": (1440, 960),
    "3:4 (Portrait Standard)": (1024, 1360),
    "4:3 (Standard)": (1360, 1024),
    "21:9 (Ultrawide)": (1536, 656),
}

H3_VIDEO_RATIOS = {
    "16:9 (960×544 → 1920×1088)": (960, 544),
    "9:16 (544×960 → 1088×1920)": (544, 960),
    "1:1 (704×704 → 1408×1408)": (704, 704),
    "4:3 (832×624 → 1664×1248)": (832, 624),
    "3:4 (624×832 → 1248×1664)": (624, 832),
}
H3_VIDEO_DURATIONS = {
    "3s (73 frames)": 73,
    "5s (124 frames)": 124,
    "7s (175 frames)": 175,
    "8s (192 frames)": 192,
    "10s (241 frames)": 241,
}


OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_TEXT_MODEL = os.environ.get("OLLAMA_TEXT_MODEL", "qwen2.5:7b")


def _ollama_generate(
    prompt_text: str,
    model: str = OLLAMA_TEXT_MODEL,
    max_tokens: int = 1600,
    temperature: float = 0.3,
    json_mode: bool = False,
    keep_alive: str = "2m",
    timeout: int = 90,
) -> str:
    payload = {
        "model": model,
        "prompt": prompt_text,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {"temperature": temperature, "num_predict": max_tokens},
    }
    if json_mode:
        payload["format"] = "json"
    req = urllib.request.Request(
        OLLAMA_URL + "/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("response", "")).strip()


def _h3_llm_generate(prompt_text: str, max_length: int = 1600, temperature: float = 0.3, json_mode: bool = False) -> str:
    """Use local Ollama qwen2.5:7b first for speed & quality; fallback to ComfyUI Qwen3-VL if unavailable."""
    try:
        out = _ollama_generate(prompt_text, max_tokens=max_length, temperature=temperature, json_mode=json_mode)
        if out:
            return out
    except Exception:
        pass
    return _qwen_generate(prompt_text, max_length=max_length, temperature=temperature)


def _h3_translate_if_vi(text: str, role_hint: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    if any(ord(ch) > 127 for ch in t):
        try:
            res = _h3_llm_generate(
                f"Translate and polish this {role_hint} description into concise, natural English for a MiniMax H3 video prompt. "
                f"Output ONLY the English text:\n{t}",
                max_length=240,
                temperature=0.25,
                json_mode=False,
            )
            if res and res.strip():
                return res.strip()
        except Exception:
            pass
    return t


def h3_video_build_prompt(params: dict) -> dict:
    has_char = bool(params.get("has_char_img", True))
    has_bg = bool(params.get("has_bg_img", False))
    dur_label = str(params.get("duration", "5s (124 frames)")).split(" ", 1)[0]
    ar_label = str(params.get("aspect_ratio", "16:9")).split(" ", 1)[0]
    try:
        dur_sec = float(dur_label.rstrip("s"))
    except Exception:
        dur_sec = 5.0

    idea_text = str(params.get("idea_text", "") or "").strip()
    raw_lines = {
        "1": str(params.get("char_line", "") or "").strip(),
        "2": str(params.get("bg_line", "") or "").strip(),
        "3": str(params.get("action_line", "") or "").strip(),
        "4": str(params.get("camera_line", "") or "").strip(),
        "5": str(params.get("lighting_line", "") or "").strip(),
        "6": str(params.get("audio_line", "") or "").strip(),
        "7": str(params.get("music_line", "") or "").strip(),
    }

    lines_en = {}
    lines_vi = {}
    storyboard = []
    eye_life_line = "Wet living eyes with warm catchlights, subtle micro-saccades, eyes reach the target before the head turns, natural blink timing tied to breath, controlled stillness that is chosen and alive."
    b1 = round(dur_sec * 0.22, 1)
    b2 = round(dur_sec * 0.50, 1)
    b3 = round(dur_sec * 0.78, 1)
    beat_windows = [
        f"0.0-{b1:g}s",
        f"{b1:g}-{b2:g}s",
        f"{b2:g}-{b3:g}s",
        f"{b3:g}-{dur_sec:g}s",
    ]

    extra_refs = [r for r in (params.get("extra_refs") or []) if isinstance(r, dict) and r.get("has_img", True)]
    total_ref_pics = (1 if has_char else 0) + (1 if has_bg else 0) + len(extra_refs)

    ai_ok = False
    if idea_text or any(raw_lines.values()) or params.get("ai_fill", True):
        try:
            if idea_text:
                user_spec = (
                    f"User's unified video idea (preserve any <Picture n> tags exactly; {total_ref_pics} reference image(s) uploaded as <Picture 1>..<{f'Picture {total_ref_pics}' if total_ref_pics else 'none'}>):\n"
                    f"{idea_text}\n"
                    "Expand this idea into all 7 fields (lines_en & lines_vi 1..7) and 4 sequential storyboard beats."
                )
            else:
                user_spec = (
                    "User 7 lines (translate Vietnamese to English, auto-fill [EMPTY] lines to harmonize):\n"
                    f"1 (Character <Picture 1> appearance/outfit): {raw_lines['1'] or '[EMPTY - AUTO FILL]'}\n"
                    f"2 (Environment / Background <Picture 2>): {raw_lines['2'] or '[EMPTY - AUTO FILL]'}\n"
                    f"3 (Action & Expression): {raw_lines['3'] or '[EMPTY - AUTO FILL]'}\n"
                    f"4 (Camera angle & movement): {raw_lines['4'] or '[EMPTY - AUTO FILL]'}\n"
                    f"5 (Lighting, color & 90s/atmosphere): {raw_lines['5'] or '[EMPTY - AUTO FILL]'}\n"
                    f"6 (Ambient soundscape / SFX): {raw_lines['6'] or '[EMPTY - AUTO FILL]'}\n"
                    f"7 (Music, use 'No music.' if none/khong): {raw_lines['7'] or '[EMPTY - use No music.]'}"
                )
            combined_user_in = " ".join([idea_text] + list(raw_lines.values()))
            has_dialogue_req = bool(re.search(
                r'(?:<d>|voiceover|dialogue|lời thoại|thoại|nói rằng|nói:|nói câu|hát|thì thầm|hét lên|kêu lên|says:|speaks|whispers|["“”「」])',
                combined_user_in,
                re.I,
            ))
            dialogue_rule = (
                "(3) Dialogue/voiceover requested: assign speaker IDs (S1), (S2) with voice timbre outside <d>, and put ONLY [Language] + actual spoken words inside <d>...</d> ONLY in the specific beat where the character speaks. NEVER put placeholder '...' inside <d>.\n"
                if has_dialogue_req
                else "(3) NO dialogue and NO voiceover: describe pure physical acting, breathing, and foley SFX only. NEVER write (S1), (S2), voiceover, or <d> tags anywhere.\n"
            )
            llm_prompt = (
                f"You are an expert film director writing an official MiniMax-H3 video prompt ({dur_label}, {ar_label}, ref_images={total_ref_pics}) "
                "following BOTH the official MiniMax-H3 Video Prompt Writing Guide (T2VA/I2VA) AND the Living Actor Director Skill.\n"
                "STRICT RULES:\n"
                "(1) Visual style & initial framing at the start of Shot 1 (e.g. 'Cinematic, live-action, a medium shot frames...'). Preserve <Picture 1>, <Picture 2>... tags exactly.\n"
                "(2) Camera motion (`camera_en` / `camera_vi`): describe ONLY framing & natural 3D camera movement (Push In, Pull Out, Pan Left/Right, Truck Left/Right, Tilt Up/Down, Arc Shot, Tracking Shot, Static Shot, Zoom In/Out, POV, handheld follow). Do NOT put eye/acting notes inside camera fields.\n"
                f"{dialogue_rule}"
                "(4) Living Actor acting (`acting_en` / `acting_vi`): write 2-3 vivid, specific sentences per beat showing concrete physical body mechanics, prop/weapon weight, hair/cloth inertia, breathing, and subtle facial muscle cues (never generic labels like 'happy/sad' or robotic buzzwords). Each beat MUST advance the story forward without repeating previous beats, and `acting_en` MUST accurately match `acting_vi`.\n"
                "(5) `eye_life`: write 1 concise sentence in NATURAL ENGLISH ONLY describing the character's living gaze, catchlights, and natural blink rhythm (NEVER Vietnamese, NEVER hyphenated jargon like 'eyes-lead-head').\n"
                "(6) `sfx_en` / `sfx_vi`: describe concrete ambient & foley sounds for EVERY beat (wind, footsteps, cloth rustle, weapon whoosh, crackle, breath — NEVER write 'N/A' in beat SFX).\n"
                "(7) Strictly POSITIVE phrasing in visual descriptions (never 'no/not/never/motionless'). Use 'N/A' for line 7 (music) if no background music is wanted.\n"
                "(8) 100% natural Vietnamese for `lines_vi`, `title_vi`, `acting_vi`, `camera_vi`, `sfx_vi` — ZERO Chinese characters, ZERO awkward machine-translated phrases.\n"
                f"(9) Break the full {dur_sec:g}s timeline into EXACTLY 4 distinct progressive beats: Beat 1 ({beat_windows[0]} setup/anticipation), Beat 2 ({beat_windows[1]} action launch), Beat 3 ({beat_windows[2]} climax/peak impact), Beat 4 ({beat_windows[3]} aftermath/resolve).\n"
                f"{user_spec}\n"
                'Output ONLY valid JSON: {"lines_en":{"1":"...","2":"...","3":"...","4":"...","5":"...","6":"...","7":"..."},'
                '"lines_vi":{"1":"...","2":"...","3":"...","4":"...","5":"...","6":"...","7":"..."},'
                '"eye_life":"...",'
                '"storyboard":['
                f'{{"time":"{beat_windows[0]}","title_vi":"Mở cảnh & Chuẩn bị","acting_en":"...","acting_vi":"...","camera_en":"...","camera_vi":"...","sfx_en":"...","sfx_vi":"..."}},'
                f'{{"time":"{beat_windows[1]}","title_vi":"Kích hoạt hành động","acting_en":"...","acting_vi":"...","camera_en":"...","camera_vi":"...","sfx_en":"...","sfx_vi":"..."}},'
                f'{{"time":"{beat_windows[2]}","title_vi":"Cao trào & Điểm nhấn","acting_en":"...","acting_vi":"...","camera_en":"...","camera_vi":"...","sfx_en":"...","sfx_vi":"..."}},'
                f'{{"time":"{beat_windows[3]}","title_vi":"Dư âm & Khép nhịp","acting_en":"...","acting_vi":"...","camera_en":"...","camera_vi":"...","sfx_en":"...","sfx_vi":"..."}}'
                ']}'
            )
            raw_json = _h3_llm_generate(llm_prompt, max_length=2200, temperature=0.35, json_mode=True)
            m = re.search(r"\{.*\}", raw_json, re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed.get("lines_en"), dict):
                    for k in ("1", "2", "3", "4", "5", "6", "7"):
                        lines_en[k] = str(parsed["lines_en"].get(k, "")).strip()
                        lines_vi[k] = str((parsed.get("lines_vi") or {}).get(k, "")).strip()
                    if parsed.get("eye_life"):
                        cand_eye = str(parsed["eye_life"]).strip()
                        cand_eye = _h3_translate_if_vi(cand_eye, "natural cinematic English eye life description")
                        if cand_eye:
                            eye_life_line = cand_eye
                    if isinstance(parsed.get("storyboard"), list):
                        clean_sb = []
                        for b in parsed["storyboard"]:
                            if not isinstance(b, dict) or not b.get("acting_en"):
                                continue
                            a_en = str(b.get("acting_en", "")).strip()
                            # Strip any hallucinated placeholder <d>...</d> or unwanted voiceover boilerplate
                            a_en = re.sub(r'[^.]*?<d>\s*(?:\.{2,}|…)?\s*</d>[^.]*\.?\s*', '', a_en, flags=re.I).strip()
                            if not has_dialogue_req:
                                a_en = re.sub(r'[^.]*?\(S\d+\)[^.]*?(?:voiceover|says|speaks)[^.]*\.?\s*', '', a_en, flags=re.I).strip()
                            b["acting_en"] = a_en or str(b.get("acting_en", "")).strip()
                            if str(b.get("sfx_en", "")).strip().upper() in ("", "N/A", "NONE"):
                                b["sfx_en"] = lines_en.get("6") or "Subtle natural ambient atmosphere and cloth movement."
                            if str(b.get("sfx_vi", "")).strip().upper() in ("", "N/A", "NONE"):
                                b["sfx_vi"] = lines_vi.get("6") or "Âm thanh không gian tự nhiên và tiếng sột soạt nhẹ."
                            clean_sb.append(b)
                        storyboard = clean_sb
                    ai_ok = True
        except Exception:
            ai_ok = False

    if not ai_ok:
        fallback_action = raw_lines["3"] or idea_text
        lines_en = {
            "1": _h3_translate_if_vi(raw_lines["1"], "character appearance and outfit") or "Young East Asian woman in her early 20s with natural hair and casual outfit",
            "2": _h3_translate_if_vi(raw_lines["2"], "environment and setting") or "a sunlit nostalgic street corner with warm afternoon atmosphere",
            "3": _h3_translate_if_vi(fallback_action, "character action and expression") or "skips lightly with a relaxed, unguarded smile, hair swaying in the breeze",
            "4": _h3_translate_if_vi(raw_lines["4"], "camera angle and movement") or "handheld amateur tracking camera, natural subtle micro-jiggle",
            "5": _h3_translate_if_vi(raw_lines["5"], "lighting and atmosphere") or "warm 1990s film color grading, soft halation, natural afternoon sunlight",
            "6": _h3_translate_if_vi(raw_lines["6"], "ambient soundscape") or "distant street traffic, light footsteps, soft breeze",
            "7": "No music." if raw_lines["7"].lower() in ("", "không", "khong", "none", "no") else _h3_translate_if_vi(raw_lines["7"], "background music"),
        }
        lines_vi = {k: (raw_lines[k] or lines_en[k]) for k in ("1", "2", "3", "4", "5", "6", "7")}

    default_beats = [
        {
            "time": beat_windows[0],
            "title_vi": "Mở cảnh & Nhịp thở tự nhiên",
            "acting_en": f"<Picture 1> settles into the opening posture with steady chest rise, natural weight distribution, and wet living eyes catching the light; {lines_en['3'].rstrip('.')}.",
            "acting_vi": f"Nhân vật vào thế mở cảnh, nhịp thở đều, trọng lượng cơ thể tự nhiên, ánh mắt có hồn bắt sáng; {lines_vi['3']}.",
            "camera_en": lines_en["4"],
            "camera_vi": lines_vi["4"],
            "sfx_en": lines_en["6"],
            "sfx_vi": lines_vi["6"],
        },
        {
            "time": beat_windows[1],
            "title_vi": "Kích hoạt hành động & Ánh mắt dẫn hướng",
            "acting_en": "Eyes flick toward the focal target first, then head and shoulders follow with natural inertia as fabric and loose hair shift subtly; hands adjust props with tactile weight.",
            "acting_vi": "Mắt liếc về mục tiêu trước rồi đầu và vai mới xoay theo quán tính tự nhiên, vải áo và tóc lay nhẹ, tay thao tác đạo cụ có trọng lượng thật.",
            "camera_en": "Motivated subtle handheld follow movement matching the character's shift.",
            "camera_vi": "Máy quay cầm tay bám nhẹ theo chuyển động đổi tư thế của nhân vật.",
            "sfx_en": "Crisp fabric rustle and subtle prop handling foley.",
            "sfx_vi": "Tiếng sột soạt vải áo và tiếng chạm đạo cụ rõ nét.",
        },
        {
            "time": beat_windows[2],
            "title_vi": "Cao trào vi biểu cảm",
            "acting_en": "A quick half-breath triggers an authentic FACS micro-expression — brow muscles soften, eye corners crinkle warmly, and lip corners lift mid-exhale while holding alert presence.",
            "acting_vi": "Một nhịp hít nhẹ kích hoạt vi biểu cảm tự nhiên — cơ mày thả lỏng, khóe mắt ánh lên và khóe môi khẽ nâng giữa nhịp thở.",
            "camera_en": "Gentle push-in or steady hold to frame the facial micro-expression.",
            "camera_vi": "Đẩy máy nhẹ hoặc giữ khung ổn định để bắt trọn vi biểu cảm khuôn mặt.",
            "sfx_en": "Soft breath intake and ambient room tone.",
            "sfx_vi": "Tiếng hít thở khẽ và âm nền không gian tự nhiên.",
        },
        {
            "time": beat_windows[3],
            "title_vi": "Dư âm & Khép nhịp",
            "acting_en": "Natural blink tied to a slow exhale as posture settles smoothly into the motivated light, leaving loose hair and clothing to come to rest organically.",
            "acting_vi": "Chớp mắt tự nhiên theo nhịp thở ra chậm rãi, dáng người lắng xuống hòa vào ánh sáng chủ đạo, tóc và áo khép nhịp tự nhiên.",
            "camera_en": "Camera eases into a calm lingering hold.",
            "camera_vi": "Máy quay hãm nhịp chậm lại, giữ khung hình lắng đọng cuối cảnh.",
            "sfx_en": lines_en["6"],
            "sfx_vi": lines_vi["6"],
        },
    ]
    if len(storyboard) < 4:
        for i in range(len(storyboard), 4):
            storyboard.append(default_beats[i])

    char_en, bg_en, action_en, cam_en, light_en, audio_en, music_en = (
        lines_en["1"], lines_en["2"], lines_en["3"], lines_en["4"], lines_en["5"], lines_en["6"], lines_en["7"]
    )
    if music_en.lower().strip(".") in ("", "none", "no", "no music", "n/a", "không", "khong"):
        music_en = "N/A"

    extra_refs = [r for r in (params.get("extra_refs") or []) if isinstance(r, dict) and r.get("has_img", True)]
    has_any_ref = has_char or has_bg or bool(extra_refs)
    char_ref = "<Picture 1>" if has_char else char_en
    bg_ref = f"<Picture {2 if has_char else 1}>" if has_bg else bg_en

    # Official MiniMax-H3 Prompt Structure (VIDEO_PROMPT_WRITING_GUIDE_base_en.md):
    # Part 1: Alignment instruction (I2VA) if reference image(s) present
    header_line = ""
    if has_any_ref:
        header_line = "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"

    # Part 2: integrated_multimodal_description ([Shot 1] ... continuous timeline + Eye Life + 3D camera motion)
    shot1_anchor = (
        f"[Shot 1] Cinematic, live-action, {ar_label} framing. "
        f"{char_ref} ({char_en.rstrip('.')}) is positioned in {bg_ref} ({bg_en.rstrip('.')}) under {light_en.rstrip('.')}. "
        f"{eye_life_line.rstrip('.')}."
    )
    timeline_parts = [shot1_anchor]
    for idx, b in enumerate(storyboard):
        a_str = str(b.get("acting_en", "")).strip().rstrip(".")
        c_str = str(b.get("camera_en", "")).strip().rstrip(".")
        if not a_str:
            continue
        seg = f"{a_str}."
        if c_str:
            seg += f" {c_str}."
        timeline_parts.append(seg)

    integrated_desc = " ".join(timeline_parts)
    soundscape_txt = f"{audio_en.rstrip('.')}."

    full_prompt = (
        f"{header_line}"
        f"integrated_multimodal_description: {integrated_desc}\n\n"
        f"overall_soundscape: {soundscape_txt}\n\n"
        f"non_diegetic_music: {music_en}"
    )
    return {
        "prompt": full_prompt,
        "lines_en": lines_en,
        "lines_vi": lines_vi,
        "eye_life": eye_life_line,
        "storyboard": storyboard,
    }


def h3_translate_storyboard_beats(beats: list, eye_life: str = "") -> dict:
    """Translate Vietnamese storyboard fields (acting_vi, camera_vi, sfx_vi, eye_life) to Living Actor Director English."""
    clean_beats = []
    for b in (beats or []):
        if not isinstance(b, dict):
            continue
        clean_beats.append({
            "time": str(b.get("time", "")).strip(),
            "title_vi": str(b.get("title_vi", "")).strip(),
            "acting_vi": str(b.get("acting_vi", "")).strip(),
            "acting_en": str(b.get("acting_en", "")).strip(),
            "camera_vi": str(b.get("camera_vi", "")).strip(),
            "camera_en": str(b.get("camera_en", "")).strip(),
            "sfx_vi": str(b.get("sfx_vi", "")).strip(),
            "sfx_en": str(b.get("sfx_en", "")).strip(),
        })
    eye_life_out = str(eye_life or "").strip()

    try:
        items_txt = "\n".join(
            f"Beat {i+1} ({b['time']}): acting_vi={b['acting_vi']} | camera_vi={b['camera_vi']} | sfx_vi={b['sfx_vi']}"
            for i, b in enumerate(clean_beats)
        )
        llm_prompt = (
            "Translate the Vietnamese storyboard beats below into vivid, natural English for a MiniMax H3 video prompt "
            "(Living Actor Director Skill: observable physical behavior, FACS micro-expressions, inertia, strictly POSITIVE constraints).\n"
            + (f"Eye Life (if Vietnamese, translate to English; if already English, keep/polish): {eye_life_out}\n" if eye_life_out else "")
            + items_txt
            + '\nOutput ONLY valid JSON: {"eye_life":"...","beats":[{"acting_en":"...","camera_en":"...","sfx_en":"..."}]}'
        )
        raw_json = _h3_llm_generate(llm_prompt, max_length=1400, temperature=0.25, json_mode=True)
        parsed = _parse_json_obj(raw_json)
        if isinstance(parsed.get("beats"), list) and len(parsed["beats"]) == len(clean_beats):
            for i, tr in enumerate(parsed["beats"]):
                if not isinstance(tr, dict):
                    continue
                if tr.get("acting_en"):
                    clean_beats[i]["acting_en"] = str(tr["acting_en"]).strip()
                if tr.get("camera_en"):
                    clean_beats[i]["camera_en"] = str(tr["camera_en"]).strip()
                if tr.get("sfx_en"):
                    clean_beats[i]["sfx_en"] = str(tr["sfx_en"]).strip()
            if parsed.get("eye_life"):
                eye_life_out = str(parsed["eye_life"]).strip()
            return {"beats": clean_beats, "eye_life": eye_life_out}
    except Exception:
        pass

    for b in clean_beats:
        if b["acting_vi"]:
            b["acting_en"] = _h3_translate_if_vi(b["acting_vi"], "character acting and physical micro-expression")
        if b["camera_vi"]:
            b["camera_en"] = _h3_translate_if_vi(b["camera_vi"], "camera movement and framing")
        if b["sfx_vi"]:
            b["sfx_en"] = _h3_translate_if_vi(b["sfx_vi"], "ambient foley sound effect")
    if eye_life_out:
        eye_life_out = _h3_translate_if_vi(eye_life_out, "eye life and micro-saccades")
    return {"beats": clean_beats, "eye_life": eye_life_out}


def _free_comfy_memory(unload_models: bool = True) -> dict:
    """Unload cached ComfyUI & Ollama models and free VRAM/RAM before heavy video/upscale jobs."""
    import gc
    ok = False
    if unload_models:
        try:
            ps_req = urllib.request.urlopen(OLLAMA_URL + "/api/ps", timeout=3)
            ps_data = json.loads(ps_req.read().decode("utf-8"))
            for m in ps_data.get("models", []):
                mname = m.get("name")
                if mname:
                    ureq = urllib.request.Request(
                        OLLAMA_URL + "/api/generate",
                        data=json.dumps({"model": mname, "prompt": "", "keep_alive": 0}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                    )
                    urllib.request.urlopen(ureq, timeout=5).read()
        except Exception:
            pass
    try:
        req = urllib.request.Request(
            COMFY_URL + "/free",
            data=json.dumps({"unload_models": unload_models, "free_memory": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            ok = resp.status == 200
    except Exception:
        pass
    gc.collect()
    time.sleep(0.8)
    return {"ok": ok, "unload_models": unload_models}


def build_h3_video_graph(
    prompt_text: str,
    char_img: str,
    bg_img: str,
    width: int,
    height: int,
    length: int,
    seed: int,
    prefix: str,
    upscale_2x: bool = True,
    extra_refs: list | None = None,
) -> dict:
    img_list = [x.strip() for x in (char_img, bg_img, *(extra_refs or [])) if x and str(x).strip()]
    g = {
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "MiniMax-H3_DenoMix_ref2va_pruned_int8_v3.safetensors", "weight_dtype": "default"}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "type": "minimax", "device": "default"}},
        "186": {"class_type": "DenoPromptText", "inputs": {"text": prompt_text}},
    }
    r2v_inputs = {
        "clip": ["128", 0],
        "vae": ["119", 0],
        "audio_vae": ["120", 0],
        "prompt": ["186", 0],
        "width": width,
        "height": height,
        "length": length,
        "ref_image_size": "max",
    }
    if img_list:
        g["142"] = {"class_type": "DenoMiniMaxH3ReferenceImageLoader", "inputs": {"image_paths": "\n".join(img_list)}}
        r2v_inputs["ref_images"] = ["142", 0]

    g.update({
        "141": {"class_type": "DenoMiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "195": {"class_type": "DenoTextEncoderUnload", "inputs": {"positive_conditioning": ["141", 0], "text_encoder": ["128", 0]}},
        "191": {"class_type": "ModelAttentionBackend", "inputs": {"model": ["127", 0], "attention": "comfy kitchen attention"}},
        "192": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["191", 0], "lora_name": "pika_h3_flex_ref2va_v1_avg_rank_55_bf16.safetensors", "strength_model": 1.0}},
        "193": {"class_type": "MiniMaxH3SigmaShift", "inputs": {"model": ["192", 0], "shift_video": 12.0, "shift_audio": 3.0}},
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["193", 0], "conditioning": ["195", 0]}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "184": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "lcm"}},
        "400": {"class_type": "ManualSigmas", "inputs": {"sigmas": "1, 0.972972972973, 0.923076923077, 0.8, 0.571428571429, 0.333333333333, 0"}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {
                "noise": ["129", 0],
                "guider": ["126", 0],
                "sampler": ["184", 0],
                "sigmas": ["400", 0],
                "latent_image": ["141", 1],
            },
        },
        "8107": {"class_type": "VRAM_Debug", "inputs": {"any_input": ["125", 1], "empty_cache": True, "gc_collect": True, "unload_all_models": True}},
    })

    if upscale_2x:
        g.update({
            "5211": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["8107", 0]}},
            "5201": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": "minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors"}},
            "5202": {"class_type": "MiniMaxH3LatentUpscaleWithModel", "inputs": {"model": ["5201", 0], "samples": ["5211", 0], "width": width * 2, "height": height * 2}},
            "5212": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["5202", 0], "audio_latent": ["5211", 1]}},
            "7400": {"class_type": "H3SparseAttentionAdvanced", "inputs": {"model": ["191", 0], "video_budget": 0.15, "early_steps": 0, "early_kv": 0.5, "late_steps": 0, "late_kv": 0.35, "backend": "Kitchen INT8 64Q x 64KV (Quality)", "early_schedule": "Ramp", "video_token_order": "1x8x8"}},
            "7401": {"class_type": "H3MemoryOptimization", "inputs": {"model": ["7400", 0], "fused_qkv": "auto", "mlp_memory": "auto", "chunk_rows": 4096, "preserve_precision": True, "precision_mode": "Preserve native", "qkv_streaming_mode": "Auto", "embedding_memory_mode": "Auto", "kitchen_v_memory_mode": "Standard"}},
            "199": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["7401", 0], "lora_name": "minimax_h3_dmd_ref2va_8step_turbo_pruned.safetensors", "strength_model": 1.0}},
            "200": {"class_type": "MiniMaxH3SigmaShift", "inputs": {"model": ["199", 0], "shift_video": 12.0, "shift_audio": 3.0}},
            "185": {"class_type": "BasicScheduler", "inputs": {"model": ["200", 0], "scheduler": "simple", "steps": 8, "denoise": 1.0}},
            "194": {"class_type": "SplitSigmas", "inputs": {"sigmas": ["185", 0], "step": 7}},
            "109": {
                "class_type": "DenoMiniMaxH3TiledSampler",
                "inputs": {
                    "model": ["200", 0],
                    "positive": ["195", 0],
                    "latent": ["5212", 0],
                    "sigmas": ["194", 1],
                    "seed": seed,
                    "tile_width": 896,
                    "tile_height": 704,
                    "overlap_x": 256,
                    "overlap_y": 320,
                },
            },
            "8105": {"class_type": "VRAM_Debug", "inputs": {"any_input": ["109", 0], "empty_cache": True, "gc_collect": True, "unload_all_models": True}},
            "8103": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["8105", 0]}},
        })
    else:
        g["8103"] = {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["8107", 0]}}

    g.update({
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["8103", 1], "vae": ["120", 0]}},
        "8106": {"class_type": "VAEDecode", "inputs": {"samples": ["8103", 0], "vae": ["119", 0]}},
        "144": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["8106", 0],
                "audio": ["121", 0],
                "frame_rate": 24,
                "loop_count": 0,
                "filename_prefix": prefix,
                "format": "video/h264-mp4",
                "pix_fmt": "yuv420p",
                "crf": 15,
                "save_metadata": False,
                "trim_to_audio": False,
                "pingpong": False,
                "save_output": True,
            },
        },
    })
    return g


def _load_studio2_loras() -> dict:
    if STUDIO2_LORAS_FILE.exists():
        try:
            data = json.loads(STUDIO2_LORAS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _list_available_loras() -> list[str]:
    lora_root = MODELS_ROOT / "loras"
    if not lora_root.exists():
        return []
    out = []
    for p in lora_root.rglob("*.safetensors"):
        rel = p.relative_to(lora_root).as_posix()
        if rel.startswith(".") or "/." in rel:
            continue
        out.append(rel)
    return sorted(out, key=lambda x: x.lower())


OUTFIT_SWAP_FIXED_PROMPT_REF = (
    "Dress the person in Picture 1 in the exact outfit and clothing shown in Picture 2. "
    "Replace their current top, jacket, dress, and skirt/pants with the complete garments, fabric texture, and colors from Picture 2. "
    "Keep the person's exact face, hairstyle, skin tone, body pose, lighting, and background from Picture 1."
)
OUTFIT_SWAP_FIXED_PROMPT_DESC = (
    "Replace ONLY the outfit and clothing of the person in <Picture 1> with: {outfit_desc}. "
    "Keep the person's exact face, facial features, expression, hairstyle, skin tone, pose, body proportions, "
    "and background from <Picture 1> completely unchanged. Seamless natural lighting and realistic fabric drape."
)

BG_SWAP_FIXED_PROMPT_REF = (
    "Keep the exact same person from Picture 1 (preserving their exact face, hairstyle, outfit, clothing, and body pose) "
    "and place them seamlessly into the background environment and setting of Picture 2. "
    "Match the natural lighting, shadows, and color atmosphere of Picture 2 harmoniously onto the person."
)
BG_SWAP_FIXED_PROMPT_DESC = (
    "Keep the exact same person from Picture 1 (preserving their exact face, hairstyle, outfit, clothing, and body pose), "
    "and replace ONLY the background and environment with: {bg_desc}. "
    "Match natural lighting, rim light, shadows, and atmospheric depth seamlessly onto the person."
)


def _generate_bg_variations(hint: str, count: int) -> list[str]:
    """Generate `count` distinct plain-text English scene variations strictly faithful to `hint`."""
    n = max(1, min(int(count or 1), 12))
    h = (hint or "").strip() or "scenic cinematic outdoor environment"
    prompt = (
        f"Translate and expand the user's scene request into EXACTLY {n} distinct English variations.\n"
        f"USER REQUEST (Vietnamese or English): {h}\n\n"
        "STRICT RULES:\n"
        "- EVERY single variation MUST faithfully keep ALL subjects, actions, props, animals, and location mentioned in USER REQUEST.\n"
        "- Do NOT replace the requested location or invent unrelated places.\n"
        "- Differentiate the variations ONLY by camera angle, time of day, lighting mood, or minor natural details matching USER REQUEST.\n"
        "- Each element MUST be a single plain English sentence string (NOT a nested object).\n"
        f'Return ONLY a valid JSON array of {n} strings: ["variation 1", "variation 2", ...].'
    )
    raw = _ollama_generate(prompt, max_tokens=700, temperature=0.55)
    if not raw:
        raw = _qwen_generate(prompt, max_length=600, temperature=0.55)
    items: list[str] = []
    m = re.search(r"\[[\s\S]*\]", raw or "")
    if m:
        try:
            arr = json.loads(m.group(0))
            if isinstance(arr, list):
                for x in arr:
                    if isinstance(x, str) and x.strip():
                        items.append(x.strip())
                    elif isinstance(x, dict):
                        s = " ".join(str(v).strip() for v in x.values() if isinstance(v, str) and v.strip())
                        if s:
                            items.append(s)
        except Exception:
            pass
    if len(items) < n:
        fallback_moods = [
            "in warm golden-hour afternoon sunlight with soft bokeh",
            "in soft gentle morning daylight with dappled tree shadows",
            "in bright crisp natural daylight with vivid colors",
            "under soft late-afternoon backlit rim light",
            "in calm overcast diffused natural light",
            "with dreamy shallow depth-of-field background",
        ]
        while len(items) < n:
            items.append(f"{h}, {fallback_moods[len(items) % len(fallback_moods)]}")
    return items[:n]


def _generate_outfit_variations(hint: str, count: int) -> list[str]:
    """Generate `count` distinct plain-text English outfit descriptions matching `hint` using Ollama/Qwen."""
    n = max(1, min(int(count or 1), 12))
    h = (hint or "").strip() or "stylish modern casual fashion outfit"
    prompt = (
        f"You are a fashion stylist. Based on this outfit theme/hint: '{h}', "
        f"create EXACTLY {n} distinct, creative, detailed English outfit descriptions (clothing, colors, fabrics, layers, footwear/accessories). "
        "CRITICAL: Each element in the JSON array MUST be a single plain English sentence string (NOT a nested JSON object). "
        'Output ONLY valid JSON: {"outfits": ["A sleek ...", "A tailored ..."]}'
    )
    def _flatten(val) -> str:
        if isinstance(val, str):
            return val.strip()
        if isinstance(val, dict):
            parts = [_flatten(v) for v in val.values()]
            return ", ".join(p for p in parts if p)
        if isinstance(val, list):
            parts = [_flatten(v) for v in val]
            return ", ".join(p for p in parts if p)
        return str(val or "").strip()
    try:
        raw = _h3_llm_generate(prompt, max_length=900, temperature=0.65, json_mode=True)
        parsed = _parse_json_obj(raw)
        arr = parsed.get("outfits")
        if isinstance(arr, list):
            cleaned = [_flatten(x) for x in arr if _flatten(x)]
            if len(cleaned) >= n:
                return cleaned[:n]
            while cleaned and len(cleaned) < n:
                cleaned.append(cleaned[len(cleaned) % len(cleaned)] + f", variation {len(cleaned) + 1}")
            if cleaned:
                return cleaned[:n]
    except Exception:
        pass
    base_en = _h3_translate_if_vi(h, "fashion outfit")
    return [f"{base_en} (distinct style variation #{i + 1})" for i in range(n)]


PIXAROMA_PRESETS_PATH = COMFY_DIR / "custom_nodes" / "ComfyUI-Pixaroma" / "assets" / "ai_prompt_presets.json"

PIXAROMA_6PART_INSTRUCTION = (
    "Write ONE rich, cinematic English image prompt structured smoothly in the Pixaroma 6-section prose style: "
    "**Overall Overview** (medium, mood, composition), **Subject** (detailed face, hair, expression, makeup), "
    "**Attire and Accessories** (fabrics, colors, textures, jewelry, footwear), **Pose and Interaction** (posture, hands, gaze, props), "
    "**Setting and Background** (foreground, midground, distant backdrop details), and **Light, Shadow, and Atmosphere** "
    "(light direction, skin translucency, color palette, lens bokeh/depth). "
    "Write vividly and naturally without negative phrasing. Output ONLY the final prompt text."
)

PIXAROMA_7LINE_TEMPLATES = [
    {
        "id": "px_mountain_stream",
        "name": "🏔️ Suối Núi Cao Nguyên (Pixaroma Signature)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "medium full-body editorial portrait, centered foreground composition with expansive layered mountain landscape behind, 50mm lens, natural depth of field",
            "2": "young woman with delicate features, fresh natural makeup, long slightly wavy brown hair falling over shoulders, wearing an off-white blouse with a neckline bow, soft warm pink knitted cardigan with dark brown buttons, white openwork-patterned skirt spreading over the rocks, comfortable beige ankle boots",
            "3": "sitting in a relaxed posture on a rock beside a mountain stream, hands folded gently atop her skirt, leaning slightly forward, gazing directly into the camera",
            "4": "sweet beaming confident smile, pink tassel earrings echoing her cardigan, beside a small stacked stone cairn on the rocks",
            "5": "high-mountain valley with a clear rushing stream cascading over rocks with white spray behind her, green meadow to the left with a distant brown yak grazing on a hillside, rolling rocky peaks and dense green coniferous forests under a deep blue sky with pristine white clouds",
            "6": "bright abundant yet soft natural sunlight lending translucent fair quality to skin and crisp fabric textures, rich vibrant color saturation, serene airy atmosphere",
            "7": "lowres, bad anatomy, bad hands, blurry, plastic skin, oversaturated, watermark, text",
        },
        "lines_vi": {
            "1": "Chân dung trung toàn thân, bố cục chủ thể giữa tiền cảnh với dãy núi nhiều lớp phía sau, ống kính 50mm, độ sâu trường ảnh tự nhiên",
            "2": "Cô gái trẻ đường nét thanh tú, trang điểm tự nhiên, tóc nâu dài hơi xoăn xõa vai, mặc áo blouse trắng ngà thắt nơ cổ, áo cardigan len hồng ấm nút nâu đậm, chân váy trắng họa tiết đục lỗ xòe trên đá, bốt cổ thấp màu be",
            "3": "Ngồi thư thái trên tảng đá cạnh dòng suối núi, hai tay đan nhẹ đặt trên váy, hơi nghiêng người về phía trước, nhìn thẳng vào ống kính",
            "4": "Nụ cười rạng rỡ tự tin, đeo bông tai tua rua màu hồng đồng bộ áo cardigan, bên cạnh có tháp đá nhỏ xếp chồng tự nhiên",
            "5": "Thung lũng núi cao với dòng suối trong vắt đổ qua đá tung bọt trắng phía sau, đồng cỏ xanh bên trái có bò yak nâu gặm cỏ trên sườn đồi xa, dãy núi đá trập trùng và rừng thông xanh rậm dưới bầu trời xanh thẳm mây trắng",
            "6": "Ánh nắng tự nhiên rực rỡ nhưng dịu nhẹ làm da trong trẻo và nổi rõ chất liệu vải, độ bão hòa màu tươi tắn, không khí thanh bình tràn sức sống",
            "7": "Ảnh mờ, lỗi giải phẫu, lỗi tay, da nhựa, cháy sáng, chữ/watermark",
        },
    },
    {
        "id": "px_jp3d_railway_sunset",
        "name": "🌅 Đường Ray Hoàng Hôn Nhật Bản 3D (Cooke Lens)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "Japanese-style 3D cinematic still image, semi-realistic aesthetic, medium shot half-body portrait, soft-focus Cooke lens wide aperture with heavy creamy foreground bokeh",
            "2": "mature woman with long flowing wavy white hair blowing gently in the breeze, wearing a crisp white button-up shirt paired with a flowing red, white, and pink patterned skirt",
            "3": "standing beside an old rural railway track, one hand gently brushing windblown strands of hair away from her face, looking toward the camera",
            "4": "gentle warm serene smile, soft natural eye catchlights, sunlit glowing hair strands",
            "5": "vintage weathered countryside train tracks lined with tall wild grass heavily blurred in the foreground, warm nostalgic rural horizon",
            "6": "radiant golden sunset backlighting with soft global illumination, glowing rim light on white hair, warm vivid bokeh orbs, dreamy cinematic atmosphere",
            "7": "lowres, bad anatomy, bad hands, harsh shadows, flat lighting, watermark, text",
        },
        "lines_vi": {
            "1": "Ảnh tĩnh 3D phong cách Nhật Bản bán tả thực điện ảnh, khung trung cảnh bán thân, chất ống kính Cooke khẩu lớn xóa phông mềm mại",
            "2": "Người phụ nữ trưởng thành tóc trắng dài gợn sóng bay trong gió, mặc áo sơ mi trắng kết hợp chân váy họa tiết đỏ-trắng-hồng",
            "3": "Đứng cạnh đường ray tàu hỏa nông thôn cổ kính, một tay nhẹ nhàng vén lọn tóc bay trước gió, ánh mắt nhìn về ống kính",
            "4": "Nụ cười dịu dàng ấm áp, ánh sáng long lanh trong mắt, từng sợi tóc bắt sáng rực rỡ",
            "5": "Đường ray cũ giữa vùng quê, cỏ dại tiền cảnh xóa phông mịt mờ tạo bokeh ấm áp, đường chân trời hoài niệm",
            "6": "Ánh nắng hoàng hôn vàng rực chiếu ngược kết hợp ánh sáng toàn cục mềm, viền sáng lấp lánh trên tóc, không khí mơ màng điện ảnh",
            "7": "Ảnh mờ, lỗi giải phẫu, lỗi tay, bóng gắt, ánh sáng phẳng, watermark",
        },
    },
    {
        "id": "px_sunlit_jk_street",
        "name": "✨ Phố Nắng Ngược Sáng Editorial (JK Uniform)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "full-body candid street editorial photograph, 85mm f/1.4 shallow depth of field, centered walking composition with sparkling bokeh",
            "2": "young East Asian woman with long dark tousled wavy hair, wearing a crisp short-sleeve white collared blouse with a black ribbon bow tie, high-waisted black pleated mini skirt, black socks and dark loafers, carrying a black leather shoulder bag and a folded cream cardigan over one arm",
            "3": "walking casually forward along a sunlit urban sidewalk, relaxed natural posture, looking directly toward the camera",
            "4": "soft charming smile, delicate natural makeup, windswept hair glowing around her shoulders",
            "5": "glass storefront windows glittering with warm reflected sunlight on the left, softly blurred European-style city street with distant pedestrians and trees on the right",
            "6": "strong golden afternoon backlighting creating luminous hair rim light, sparkling lens flare bokeh dots on the glass, warm airy film-like color tones",
            "7": "lowres, bad anatomy, cropped legs, extra fingers, plastic skin, watermark, text",
        },
        "lines_vi": {
            "1": "Ảnh chụp thời trang đường phố toàn thân tự nhiên, ống kính 85mm f/1.4 xóa phông sâu, bố cục bước đi giữa khung với bokeh lấp lánh",
            "2": "Cô gái châu Á trẻ tóc đen dài hơi rối bồng bềnh, mặc áo sơ mi trắng ngắn tay thắt nơ đen, chân váy xếp ly đen cạp cao, tất đen và giày loafer tối màu, đeo túi da đen và vắt áo cardigan kem trên tay",
            "3": "Bước đi tự nhiên dọc vỉa hè ngập nắng, dáng thả lỏng thanh thoát, nhìn thẳng vào máy ảnh",
            "4": "Nụ cười dịu ngọt tự nhiên, trang điểm trong trẻo, mái tóc bay trong gió bắt sáng quanh vai",
            "5": "Cửa kính cửa hàng bên trái lấp lánh ánh nắng phản chiếu, phố xá mờ ảo với người đi bộ và hàng cây phía xa bên phải",
            "6": "Ánh nắng chiều ngược sáng tạo viền sáng rực quanh tóc, đốm bokeh lung linh trên mặt kính, tông màu phim ấm áp trong trẻo",
            "7": "Ảnh mờ, lỗi giải phẫu, cắt chân, thừa ngón, da nhựa, watermark",
        },
    },
    {
        "id": "px_rainy_cafe_bluehour",
        "name": "☕ Quán Cà Phê Đêm Mưa (Blue Hour Cinema)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "cinematic medium close-up film still, 50mm anamorphic lens, intimate shallow depth of field, rule of thirds framing",
            "2": "young woman in her mid-twenties with shoulder-length dark brown hair tucked behind one ear, wearing an oversized warm camel wool turtleneck sweater",
            "3": "seated at a wooden cafe table beside a rain-streaked glass window, both hands gently cradling a steaming ceramic latte cup, head turned slightly toward the camera",
            "4": "calm thoughtful gentle smile, subtle silver hoop earrings, authentic skin texture with fine natural pores",
            "5": "cozy dimly lit vintage cafe interior with warm tungsten pendant lamps, raindrops and blurred city neon bokeh glowing across the dark blue evening street outside the window",
            "6": "contrasting warm amber indoor key light and cool blue-hour twilight rim light from the window, soft cinematic shadows, natural film grain",
            "7": "lowres, bad anatomy, bad hands, waxy skin, harsh flash, watermark, text",
        },
        "lines_vi": {
            "1": "Khung hình điện ảnh trung cận, ống kính anamorphic 50mm, độ sâu trường ảnh mỏng ấm cúng, bố cục 1/3",
            "2": "Cô gái trẻ khoảng 25 tuổi tóc nâu đậm ngang vai vén một bên tai, mặc áo len cổ lọ dáng rộng màu nâu lạc đà ấm áp",
            "3": "Ngồi bên bàn gỗ cạnh khung cửa kính đọng hạt mưa, hai tay ôm nhẹ tách cà phê gốm bốc khói, hơi quay đầu nhìn máy ảnh",
            "4": "Nụ cười trầm lắng dịu dàng, khuyên tai tròn bạc mảnh, làn da chân thực có kết cấu tự nhiên",
            "5": "Không gian quán cà phê cổ ấm cúng với đèn thả vàng dịu, bên ngoài cửa kính là phố đêm mưa xanh thẫm với bokeh đèn neon mờ ảo",
            "6": "Tương phản giữa ánh sáng đèn vàng ấm trong quán và ánh sáng xanh giờ chạng vạng từ cửa sổ, bóng mềm điện ảnh, hạt phim nhẹ",
            "7": "Ảnh mờ, lỗi giải phẫu, lỗi tay, da sáp, đèn flash gắt, watermark",
        },
    },
    {
        "id": "px_studio_chiaroscuro",
        "name": "🎬 Chân Dung Studio Điện Ảnh (ARRI 85mm)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "high-fashion editorial close-up portrait, ARRI Alexa 85mm f/1.8 lens, razor-sharp focus on eyes with silky background falloff",
            "2": "poised young woman with sleek dark hair styled in a loose low bun with soft face-framing strands, wearing a structured black velvet tailored blazer over a silk camisole",
            "3": "angled three-quarters to the camera with shoulders relaxed, chin slightly lifted, steady confident gaze directly into the lens",
            "4": "composed enigmatic expression with softly parted lips, minimalist gold drop earrings, luminous realistic skin texture",
            "5": "minimalist dark charcoal textured studio backdrop with subtle volumetric haze catching a single beam of light",
            "6": "dramatic Rembrandt chiaroscuro key light sculpting cheekbones, delicate silver rim light separating hair and shoulders from the dark background, rich cinematic tonal depth",
            "7": "lowres, plastic skin, airbrushed, bad anatomy, flat lighting, watermark, text",
        },
        "lines_vi": {
            "1": "Chân dung cận mặt thời trang cao cấp, ống kính ARRI Alexa 85mm f/1.8, nét sắc vào đôi mắt với phông mờ mượt",
            "2": "Cô gái trẻ thanh lịch búi tóc đen thấp lơi kèm vài lọn tóc mai mềm, mặc áo blazer nhung đen cắt may sắc sảo bên ngoài áo lụa",
            "3": "Đứng nghiêng 3/4 với bờ vai thả lỏng, cằm hơi nâng nhẹ, ánh mắt tự tin sâu lắng nhìn thẳng ống kính",
            "4": "Biểu cảm điềm tĩnh cuốn hút, môi khẽ hé nhẹ, khuyên tai vàng giọt nước tối giản, kết cấu da chân thực sống động",
            "5": "Phông nền studio màu than chì tối giản có bề mặt mịn cùng làn khói nhẹ bắt tia sáng đơn",
            "6": "Ánh sáng Rembrandt tương phản đậm nghệ thuật điêu khắc gò má, viền sáng bạc tách tóc và vai khỏi nền tối, chiều sâu tông màu điện ảnh",
            "7": "Ảnh mờ, da nhựa, mịn quá đà, lỗi giải phẫu, ánh sáng phẳng, watermark",
        },
    },
    {
        "id": "px_forest_morning_mist",
        "name": "🌿 Rừng Sương Mai Cổ Tích (Ethereal Sunlight)",
        "category": "Pixaroma 6-Part",
        "lines_en": {
            "1": "dreamy medium full-body fantasy-realism portrait, 50mm lens, balanced natural framing surrounded by lush foliage",
            "2": "young woman with long flowing chestnut hair adorned with tiny wild white blossoms, wearing a flowing ivory linen dress with lace trim and puffed sleeves",
            "3": "standing gracefully in a mossy forest clearing, one hand lightly touching a fern frond, turning her head gently toward the camera",
            "4": "serene ethereal smile, dew-kissed natural glow, delicate woven leather bracelet",
            "5": "ancient sunlit pine and oak woodland carpeted in emerald ferns and soft morning mist drifting between towering tree trunks",
            "6": "golden morning sunbeams piercing through the canopy in volumetric god rays, dappled warm light across her dress and hair, enchanting peaceful mood",
            "7": "lowres, bad anatomy, bad hands, oversaturated neon green, plastic skin, watermark, text",
        },
        "lines_vi": {
            "1": "Chân dung trung toàn thân tả thực pha cổ tích mơ màng, ống kính 50mm, bố cục cân đối giữa tán cây xanh mướt",
            "2": "Cô gái trẻ tóc hạt dẻ dài bồng bềnh cài vài bông hoa trắng nhỏ, mặc váy linen màu ngà dáng bay viền ren tay bồng",
            "3": "Đứng duyên dáng giữa khoảng rừng rêu xanh, một tay khẽ chạm tán lá dương xỉ, nhẹ nhàng quay đầu nhìn máy ảnh",
            "4": "Nụ cười thanh thoát như sương mai, làn da ửng sáng tự nhiên, vòng tay da đan tinh tế",
            "5": "Khu rừng thông và sồi cổ thụ phủ thảm dương xỉ xanh ngọc, màn sương sáng mỏng bảng lảng giữa những thân cây cao vút",
            "6": "Tia nắng sớm vàng óng xuyên qua tán lá tạo luồng sáng volumetric, đốm nắng loang nhẹ trên váy và tóc, không khí yên bình kỳ ảo",
            "7": "Ảnh mờ, lỗi giải phẫu, lỗi tay, xanh neon gắt, da nhựa, watermark",
        },
    },
]


def get_pixaroma_library() -> dict:
    """Load official ComfyUI-Pixaroma LLM prompt presets + curated 7-line Pixaroma templates."""
    presets = []
    try:
        if PIXAROMA_PRESETS_PATH.exists():
            raw = json.loads(PIXAROMA_PRESETS_PATH.read_text(encoding="utf-8"))
            for p in (raw.get("presets") or []):
                if not isinstance(p, dict):
                    continue
                name = str(p.get("name", "")).strip()
                formula = str(p.get("formula", "")).strip()
                note = str(p.get("note", "")).strip()
                nl = name.lower()
                if name and formula and nl.startswith("krea 2") and "qwen3-vl" in nl:
                    presets.append({"name": name, "note": note, "formula": formula})
    except Exception:
        pass
    return {
        "templates": PIXAROMA_7LINE_TEMPLATES,
        "presets": presets,
        "pixaroma_path_exists": PIXAROMA_PRESETS_PATH.exists(),
    }


def _attach_face_refine_to_graph(
    g: dict,
    img_ref: list,
    model_ref: list,
    clip_ref: list,
    vae_ref: list,
    pos_ref: list,
    neg_ref: list,
    seed: int,
    steps: int = 8,
    cfg_val: float = 1.0,
    sampler_name: str = "euler",
    scheduler: str = "simple",
    denoise: float = 0.35,
) -> list:
    """Attach verified AILab_Yolo (bbox\\face_yolov8n.pt, slot 2 MASK) -> MaskToSEGS -> DetailerForEach."""
    g["950"] = {
        "class_type": "AILab_Yolo",
        "inputs": {
            "images": img_ref,
            "model": "bbox\\face_yolov8n.pt",
            "mask_count": "all",
        },
    }
    g["951"] = {
        "class_type": "MaskToSEGS",
        "inputs": {
            "mask": ["950", 2],
            "combined": False,
            "crop_factor": 2.5,
            "bbox_fill": True,
            "drop_size": 10,
            "contour_fill": False,
        },
    }
    g["952"] = {
        "class_type": "DetailerForEach",
        "inputs": {
            "image": img_ref,
            "segs": ["951", 0],
            "model": model_ref,
            "clip": clip_ref,
            "vae": vae_ref,
            "guide_size": 768,
            "guide_size_for": True,
            "max_size": 1024,
            "seed": int(seed) + 77,
            "steps": int(steps),
            "cfg": float(cfg_val),
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "positive": pos_ref,
            "negative": neg_ref,
            "denoise": max(0.15, min(0.75, float(denoise))),
            "feather": 15,
            "noise_mask": True,
            "force_inpaint": True,
            "wildcard": "",
            "cycle": 1,
        },
    }
    return ["952", 0]


def build_studio2_face_refine_graph(
    image_filename: str,
    style_key: str,
    prompt_text: str,
    seed: int,
    loras: list[dict],
    prefix: str,
    denoise: float = 0.35,
    negative_prompt: str = "",
) -> dict:
    """Standalone Face Refine graph for an existing image using its style's base model + LoRAs."""
    cfg = STUDIO2_STYLES.get(style_key) or STUDIO2_STYLES.get("mj_v2") or STUDIO2_STYLES["real"]
    arch = cfg.get("arch", "krea2")
    face_prompt = (prompt_text or "").strip() or "detailed natural human face, realistic skin pores, clear expressive eyes, sharp facial features"
    _trig = cfg.get("trigger", "")
    if _trig and _trig.strip(", ") not in face_prompt:
        face_prompt = f"{_trig}{face_prompt}"

    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_filename}},
    }

    if arch == "mj_v2":
        g["197"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
        g["201"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
        g["215"] = {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}}
        m_ref = ["215", 0]
        next_nid = 206
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            g[str(next_nid)] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {"model": m_ref, "lora_name": lname, "strength_model": float(item.get("strength", 0.6))},
            }
            m_ref = [str(next_nid), 0]
            next_nid += 1
        g["199"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["197", 0], "text": face_prompt}}
        g["216"] = {
            "class_type": "ConditioningKrea2Rebalance",
            "inputs": {
                "conditioning": ["199", 0],
                "preset": "balanced",
                "per_layer_weights": "1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 2.5, 5.0, 1.1, 4.0, 1.0",
                "multiplier": 1.0,
                "normalize_mean": True,
            },
        }
        g["200"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["199", 0]}}
        out_ref = _attach_face_refine_to_graph(
            g, ["1", 0], m_ref, ["197", 0], ["201", 0], ["216", 0], ["200", 0],
            seed=seed, steps=8, cfg_val=1.0, sampler_name="euler", scheduler="simple", denoise=denoise,
        )
    elif arch in ("sdxl", "anima"):
        is_anima = arch == "anima"
        if is_anima:
            g["2"] = {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}}
            g["3"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": ANIMA_TEXT_ENCODER, "type": "stable_diffusion", "device": "default"}}
            g["4"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
            m_ref, clip_ref, vae_ref = ["2", 0], ["3", 0], ["4", 0]
        else:
            g["2"] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": cfg["base_model"]}}
            m_ref, clip_ref, vae_ref = ["2", 0], ["2", 1], ["2", 2]
        nid = 20
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            st = float(item.get("strength", 1.0))
            if is_anima:
                g[str(nid)] = {"class_type": "LoraLoader", "inputs": {"model": m_ref, "clip": clip_ref, "lora_name": lname, "strength_model": st, "strength_clip": st}}
                clip_ref = [str(nid), 1]
            else:
                g[str(nid)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": m_ref, "lora_name": lname, "strength_model": st}}
            m_ref = [str(nid), 0]
            nid += 1
        g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_ref, "text": face_prompt}}
        neg_t = (negative_prompt or "").strip() or cfg.get("negative") or "lowres, bad anatomy, bad face, blurry, worst quality, low quality"
        g["6"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_ref, "text": neg_t}}
        out_ref = _attach_face_refine_to_graph(
            g, ["1", 0], m_ref, clip_ref, vae_ref, ["5", 0], ["6", 0],
            seed=seed,
            steps=int(cfg.get("steps", 8)) if is_anima else 20,
            cfg_val=float(cfg.get("cfg", 1.0)) if is_anima else 5.0,
            sampler_name=cfg.get("sampler", "euler") if is_anima else "euler_ancestral",
            scheduler=cfg.get("scheduler", "simple") if is_anima else "normal",
            denoise=denoise,
        )
    else:
        # Krea 2 default (also fallback for qwen_edit_2511)
        base_m = cfg["base_model"] if arch != "qwen_edit_2511" else STUDIO2_STYLES["real"]["base_model"]
        g["2"] = {"class_type": "UNETLoader", "inputs": {"unet_name": base_m, "weight_dtype": "default"}}
        g["3"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
        g["4"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
        m_ref = ["2", 0]
        nid = 20
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            g[str(nid)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": m_ref, "lora_name": lname, "strength_model": float(item.get("strength", 1.0))}}
            m_ref = [str(nid), 0]
            nid += 1
        g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["3", 0], "text": face_prompt}}
        g["6"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}}
        out_ref = _attach_face_refine_to_graph(
            g, ["1", 0], m_ref, ["3", 0], ["4", 0], ["5", 0], ["6", 0],
            seed=seed, steps=8, cfg_val=1.0,
            sampler_name=cfg.get("sampler", "euler"),
            scheduler=cfg.get("scheduler", "simple"),
            denoise=denoise,
        )

    g["11"] = {"class_type": "SaveImage", "inputs": {"images": out_ref, "filename_prefix": prefix}}
    return g


def build_style_filter_graph(
    image_filename: str,
    style_key: str,
    prompt_text: str,
    seed: int,
    loras: list[dict],
    prefix: str,
    denoise: float = 0.30,
    negative_prompt: str = "",
) -> dict:
    """
    Low-denoise Img2Img Style + LoRA Filter graph.
    Preserves original image composition/face/pose while applying the selected
    Style checkpoint + LoRAs + color/texture mood.
    Supports Krea 2 (Flux2 Klein), MJ v2, SDXL, and Anima.
    """
    cfg = STUDIO2_STYLES.get(style_key) or STUDIO2_STYLES.get("real")
    arch = cfg.get("arch", "krea2")
    den = max(0.08, min(0.75, float(denoise or 0.30)))
    base_prompt = (prompt_text or "").strip() or (
        "masterpiece, best quality, exact same subject, face, pose, outfit and composition, "
        "refined lighting, cohesive color grading, rich fine texture and clarity"
    )
    _trig = cfg.get("trigger", "")
    if _trig and _trig.strip(", ") not in base_prompt:
        base_prompt = f"{_trig}{base_prompt}"

    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_filename}},
    }

    if arch == "mj_v2":
        g["197"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
        g["201"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
        g["215"] = {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}}
        m_ref = ["215", 0]
        next_nid = 206
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            g[str(next_nid)] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {"model": m_ref, "lora_name": lname, "strength_model": float(item.get("strength", 0.6))},
            }
            m_ref = [str(next_nid), 0]
            next_nid += 1
        g["199"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["197", 0], "text": base_prompt}}
        g["216"] = {
            "class_type": "ConditioningKrea2Rebalance",
            "inputs": {
                "conditioning": ["199", 0],
                "preset": "balanced",
                "per_layer_weights": "1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 2.5, 5.0, 1.1, 4.0, 1.0",
                "multiplier": 1.0,
                "normalize_mean": True,
            },
        }
        g["200"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["199", 0]}}
        vae_ref, pos_ref, neg_ref = ["201", 0], ["216", 0], ["200", 0]
        steps, cfg_val, sampler_name, scheduler = 12, 1.0, "euler", "simple"
    elif arch in ("sdxl", "anima"):
        is_anima = arch == "anima"
        if is_anima:
            g["2"] = {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}}
            g["3"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": ANIMA_TEXT_ENCODER, "type": "stable_diffusion", "device": "default"}}
            g["4"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
            m_ref, clip_ref, vae_ref = ["2", 0], ["3", 0], ["4", 0]
        else:
            g["2"] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": cfg["base_model"]}}
            m_ref, clip_ref, vae_ref = ["2", 0], ["2", 1], ["2", 2]
        nid = 20
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            st = float(item.get("strength", 1.0))
            if is_anima:
                g[str(nid)] = {"class_type": "LoraLoader", "inputs": {"model": m_ref, "clip": clip_ref, "lora_name": lname, "strength_model": st, "strength_clip": st}}
                clip_ref = [str(nid), 1]
            else:
                g[str(nid)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": m_ref, "lora_name": lname, "strength_model": st}}
            m_ref = [str(nid), 0]
            nid += 1
        g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_ref, "text": base_prompt}}
        neg_t = (negative_prompt or "").strip() or cfg.get("negative") or "lowres, bad anatomy, blurry, worst quality, low quality, artifacts"
        g["6"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_ref, "text": neg_t}}
        pos_ref, neg_ref = ["5", 0], ["6", 0]
        if is_anima:
            steps = max(12, int(cfg.get("steps", 8)))
            cfg_val = float(cfg.get("cfg", 1.0))
            sampler_name = cfg.get("sampler", "euler")
            scheduler = cfg.get("scheduler", "simple")
        else:
            steps, cfg_val, sampler_name, scheduler = 24, 5.5, "euler_ancestral", "normal"
    else:
        # Krea 2 default (also fallback for qwen_edit_2511)
        base_m = cfg["base_model"] if arch != "qwen_edit_2511" else STUDIO2_STYLES["real"]["base_model"]
        g["2"] = {"class_type": "UNETLoader", "inputs": {"unet_name": base_m, "weight_dtype": "default"}}
        g["3"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
        g["4"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
        m_ref = ["2", 0]
        nid = 20
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            g[str(nid)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": m_ref, "lora_name": lname, "strength_model": float(item.get("strength", 1.0))}}
            m_ref = [str(nid), 0]
            nid += 1
        g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["3", 0], "text": base_prompt}}
        g["6"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}}
        vae_ref, pos_ref, neg_ref = ["4", 0], ["5", 0], ["6", 0]
        steps = 12
        cfg_val = 1.0
        sampler_name = cfg.get("sampler", "euler")
        scheduler = cfg.get("scheduler", "simple")

    g["8"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["1", 0], "vae": vae_ref}}
    g["9"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": m_ref,
            "positive": pos_ref,
            "negative": neg_ref,
            "latent_image": ["8", 0],
            "seed": int(seed),
            "steps": int(steps),
            "cfg": float(cfg_val),
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "denoise": float(den),
        },
    }
    g["10"] = {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": vae_ref}}
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": prefix}}
    return g


# ==================== CUSTOM VIDEO WORKFLOW MANAGER ====================
_OBJ_INFO_NODE_CACHE = {}  # ctype -> (ts, dict_or_None)


def _get_comfy_object_info(node_types=None, force: bool = False) -> dict:
    """Fetch per-node ComfyUI /object_info/{class_type} cleanly (fast, no giant payload timeout)."""
    now = time.time()
    out = {}
    if not node_types:
        return out
    missing_fetch = []
    for ct in set(str(x).strip() for x in node_types if str(x).strip()):
        cached = _OBJ_INFO_NODE_CACHE.get(ct)
        if not force and cached and (now - cached[0]) < 60.0:
            if cached[1] is not None:
                out[ct] = cached[1]
        else:
            missing_fetch.append(ct)

    def _fetch_one(ct: str):
        try:
            url = f"{COMFY_URL}/object_info/{urllib.parse.quote(ct, safe='')}"
            req = urllib.request.Request(url, headers={"User-Agent": "XuongAnh/1.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            if isinstance(d, dict) and ct in d:
                return ct, d[ct]
        except Exception:
            pass
        return ct, None

    if missing_fetch:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(8, len(missing_fetch))) as ex:
            for ct, val in ex.map(_fetch_one, missing_fetch):
                _OBJ_INFO_NODE_CACHE[ct] = (now, val)
                if val is not None:
                    out[ct] = val
    return out


def _collect_wf_node_types(raw_wf: dict) -> set[str]:
    types = set()
    if isinstance(raw_wf, dict):
        if isinstance(raw_wf.get("nodes"), list):
            for n in raw_wf["nodes"]:
                if isinstance(n, dict) and n.get("type"):
                    types.add(str(n["type"]).strip())
        else:
            for v in raw_wf.values():
                if isinstance(v, dict) and v.get("class_type"):
                    types.add(str(v["class_type"]).strip())
    return types


def _is_widget_spec(spec) -> bool:
    """Return True if a ComfyUI /object_info input spec corresponds to a UI widget value."""
    if not isinstance(spec, list) or not spec:
        return False
    first = spec[0]
    if isinstance(first, list):
        return True  # Combo dropdown
    if isinstance(first, str) and first.upper() in ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"):
        return True
    return False


def _convert_ui_workflow_to_api(raw_wf: dict, obj_info: dict) -> tuple[dict, str, list[str]]:
    """
    Accept either ComfyUI API JSON ({id: {class_type, inputs}}) or UI JSON ({nodes: [...], links: [...]}).
    Returns (api_graph, format_label, warnings).
    """
    warnings = []
    # 1. Detect API format directly
    if "nodes" not in raw_wf or not isinstance(raw_wf.get("nodes"), list):
        api_graph = {}
        for k, v in raw_wf.items():
            if isinstance(v, dict) and v.get("class_type"):
                api_graph[str(k)] = {
                    "class_type": str(v["class_type"]),
                    "inputs": dict(v.get("inputs") or {}),
                    "_meta": dict(v.get("_meta") or {}),
                }
        return api_graph, "api", warnings

    # 2. Convert UI JSON -> API JSON using /object_info
    nodes = raw_wf.get("nodes") or []
    links = raw_wf.get("links") or []
    link_map = {}  # link_id -> (origin_node_id, origin_slot)
    for lk in links:
        if isinstance(lk, list) and len(lk) >= 4:
            link_map[lk[0]] = (str(lk[1]), int(lk[2]))

    node_by_id = {str(n.get("id")): n for n in nodes if isinstance(n, dict) and n.get("id") is not None}

    def _virtual_var_name(node_dict: dict, prefix: str) -> str:
        wv = node_dict.get("widgets_values")
        if isinstance(wv, list) and wv and str(wv[0]).strip():
            return str(wv[0]).strip()
        if isinstance(wv, dict):
            for v in wv.values():
                if str(v).strip():
                    return str(v).strip()
        t = str(node_dict.get("title") or "").strip()
        if t.startswith(prefix):
            return t[len(prefix):].strip()
        return t

    # Pre-index KJNodes SetNode wireless variables (var_name -> link_id of upstream input)
    set_var_links = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        if str(n.get("type", "")).strip() == "SetNode" and int(n.get("mode", 0) or 0) not in (2, 4):
            vname = _virtual_var_name(n, "Set_")
            in_arr = n.get("inputs") or []
            for inp_s in in_arr:
                if isinstance(inp_s, dict) and inp_s.get("link") is not None:
                    if vname:
                        set_var_links[vname] = inp_s["link"]
                    break

    # Resolve Reroute, GetNode/SetNode wireless links, bypassed nodes (mode=4), and PrimitiveNode
    def resolve_link(lk_id, depth=0):
        if depth > 24 or lk_id not in link_map:
            return None
        oid, oslot = link_map[lk_id]
        onode = node_by_id.get(oid)
        if not onode:
            return [oid, oslot]
        otype = str(onode.get("type", "")).strip()
        omode = int(onode.get("mode", 0) or 0)
        if otype == "Reroute":
            in_arr = onode.get("inputs") or []
            if in_arr and in_arr[0].get("link") is not None:
                return resolve_link(in_arr[0]["link"], depth + 1)
            return None
        if otype == "GetNode":
            vname = _virtual_var_name(onode, "Get_")
            src_lk = set_var_links.get(vname)
            if src_lk is not None:
                return resolve_link(src_lk, depth + 1)
            return None
        if otype == "PrimitiveNode":
            wv = onode.get("widgets_values")
            if isinstance(wv, list) and wv:
                return ("__SCALAR__", wv[0])
            return None
        if omode == 4:  # Bypassed node -> pass through first matching input link
            in_arr = onode.get("inputs") or []
            if oslot < len(in_arr) and in_arr[oslot].get("link") is not None:
                return resolve_link(in_arr[oslot]["link"], depth + 1)
            for inp_s in in_arr:
                if isinstance(inp_s, dict) and inp_s.get("link") is not None:
                    return resolve_link(inp_s["link"], depth + 1)
            return None
        if omode == 2:  # Muted node -> disconnect cleanly
            return None
        return [oid, oslot]

    skip_types = {
        "Note", "MarkdownNote", "Reroute", "PrimitiveNode", "Label (rgthree)",
        "GetNode", "SetNode", "Anything Everywhere",
        "Fast Groups Bypasser (rgthree)", "Fast Groups Muter (rgthree)",
    }
    api_graph = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id"))
        ctype = str(n.get("type", "")).strip()
        mode = int(n.get("mode", 0) or 0)
        if not ctype or ctype in skip_types or mode in (2, 4):
            continue

        info = obj_info.get(ctype) if isinstance(obj_info, dict) else None
        in_spec = {}
        if isinstance(info, dict):
            inp_def = info.get("input") or {}
            for grp in ("required", "optional"):
                for fn, fspec in (inp_def.get(grp) or {}).items():
                    in_spec[fn] = fspec
        else:
            warnings.append(f"Node '{ctype}' (#{nid}) chưa cài trong ComfyUI.")

        # Map linked inputs first
        inputs_out = {}
        linked_names = set()
        for inp_slot in (n.get("inputs") or []):
            if not isinstance(inp_slot, dict):
                continue
            iname = inp_slot.get("name")
            lk_id = inp_slot.get("link")
            if iname and lk_id is not None:
                resolved = resolve_link(lk_id)
                if isinstance(resolved, tuple) and len(resolved) == 2 and resolved[0] == "__SCALAR__":
                    inputs_out[iname] = resolved[1]
                    linked_names.add(iname)
                elif resolved:
                    inputs_out[iname] = resolved
                    linked_names.add(iname)

        # Map widgets_values to non-linked widget inputs in spec order
        wvals = n.get("widgets_values")
        if isinstance(wvals, dict):
            for wk, wv in wvals.items():
                if wk not in linked_names:
                    inputs_out[wk] = wv
        elif isinstance(wvals, list) and in_spec:
            w_idx = 0
            for fn, fspec in in_spec.items():
                if not _is_widget_spec(fspec):
                    continue
                if fn in linked_names:
                    # ComfyUI sometimes omits or includes widget slot for linked widget; skip if widget exists
                    continue
                if w_idx >= len(wvals):
                    break
                val = wvals[w_idx]
                w_idx += 1
                inputs_out[fn] = val
                # ComfyUI inserts an extra UI-only control_after_generate widget right after seed/noise_seed
                if fn in ("seed", "noise_seed") and w_idx < len(wvals) and str(wvals[w_idx]) in ("fixed", "increment", "decrement", "randomize"):
                    w_idx += 1

        title = str(n.get("title") or "").strip()
        api_graph[nid] = {
            "class_type": ctype,
            "inputs": inputs_out,
            "_meta": {"title": title or ctype},
        }

    if raw_wf.get("definitions", {}).get("subgraphs"):
        warnings.append("Workflow chứa Subgraph — nếu chạy lỗi hãy bấm File → Export (API) trong ComfyUI rồi nạp lại.")
    return api_graph, "ui_converted", warnings


def _inspect_video_workflow(graph: dict, obj_info: dict) -> dict:
    """Auto-detect editable Prompts, Images, Models, LoRAs, Video Params, and Missing Nodes/Models."""
    prompts = []
    images = []
    models = []
    loras = []
    params = []
    missing_nodes = []
    missing_models = []
    seen_missing_nodes = set()

    model_field_hints = (
        "unet_name", "ckpt_name", "model", "model_name", "diffusion_model",
        "clip_name", "clip_name1", "clip_name2", "vae_name", "t5_name", "gguf_name",
    )
    param_defs = {
        "aspect_ratio": ("Tỉ lệ khung hình", "select"),
        "megapixels": ("Độ phân giải (MP)", "float"),
        "resolution": ("Độ phân giải", "select"),
        "duration": ("Thời lượng (giây)", "float"),
        "seconds": ("Thời lượng (giây)", "float"),
        "width": ("Chiều rộng (Width)", "int"),
        "height": ("Chiều cao (Height)", "int"),
        "length": ("Số khung hình (Length)", "int"),
        "num_frames": ("Số khung hình (Frames)", "int"),
        "frame_rate": ("FPS", "float"),
        "fps": ("FPS", "float"),
        "steps": ("Steps", "int"),
        "cfg": ("CFG", "float"),
        "denoise": ("Denoise", "float"),
        "shift": ("Shift", "float"),
        "seed": ("Seed", "int"),
        "noise_seed": ("Seed", "int"),
        "sampler_name": ("Sampler", "select"),
        "scheduler": ("Scheduler", "select"),
    }

    def get_field_options(ctype: str, fname: str) -> list:
        info = obj_info.get(ctype) if isinstance(obj_info, dict) else None
        if not isinstance(info, dict):
            return []
        inp_def = info.get("input") or {}
        for grp in ("required", "optional"):
            spec = (inp_def.get(grp) or {}).get(fname)
            if isinstance(spec, list) and spec:
                if isinstance(spec[0], list):
                    return [str(x) for x in spec[0]]
                if str(spec[0]).upper() == "COMBO" and len(spec) > 1 and isinstance(spec[1], dict) and isinstance(spec[1].get("options"), list):
                    return [str(x) for x in spec[1]["options"]]
        return []

    for nid, node in (graph or {}).items():
        if not isinstance(node, dict):
            continue
        ctype = str(node.get("class_type", "")).strip()
        clow = ctype.lower()
        title = str((node.get("_meta") or {}).get("title") or ctype).strip()
        tlow = title.lower()
        inps = node.get("inputs") or {}

        if obj_info and ctype and ctype not in obj_info and ctype not in seen_missing_nodes:
            seen_missing_nodes.add(ctype)
            missing_nodes.append(ctype)

        # 1. Images (LoadImage / LoadImageMask)
        if clow in ("loadimage", "loadimagemask") or ("loadimage" in clow and "image" in inps):
            if isinstance(inps.get("image"), str) or "image" in inps:
                images.append({
                    "node_id": str(nid),
                    "field": "image",
                    "title": title,
                    "class_type": ctype,
                    "value": str(inps.get("image", "")) if not isinstance(inps.get("image"), list) else "",
                })
            continue

        # 2. LoRA nodes
        if "lora" in clow:
            name_field = None
            str_field = None
            clip_field = None
            for fk, fv in inps.items():
                if isinstance(fv, list):
                    continue
                fkl = fk.lower()
                if fkl in ("lora_name", "lora", "lora_path") or ("lora" in fkl and isinstance(fv, str)):
                    name_field = fk
                elif fkl in ("strength_model", "strength", "weight"):
                    str_field = fk
                elif fkl == "strength_clip":
                    clip_field = fk
            if name_field:
                cur_val = str(inps.get(name_field, ""))
                opts = get_field_options(ctype, name_field)
                exists = (not opts) or (cur_val in opts) or (cur_val in ("", "None", "none"))
                if not exists:
                    missing_models.append({"type": "LoRA", "name": cur_val, "node": title})
                loras.append({
                    "node_id": str(nid),
                    "title": title,
                    "class_type": ctype,
                    "name_field": name_field,
                    "strength_field": str_field or "",
                    "clip_strength_field": clip_field or "",
                    "name": cur_val,
                    "strength": float(inps.get(str_field, 1.0)) if str_field and not isinstance(inps.get(str_field), list) else 1.0,
                    "options": opts,
                    "exists": exists,
                })
            continue

        # 3. Prompts
        is_prompt_node = any(k in clow for k in ("cliptextencode", "textencode", "prompt", "multiline", "string"))
        if is_prompt_node:
            for fk in ("text", "prompt", "positive_prompt", "negative_prompt", "string", "value"):
                if fk in inps and isinstance(inps[fk], str):
                    role = "negative" if ("neg" in fk.lower() or "neg" in tlow) else "positive"
                    prompts.append({
                        "node_id": str(nid),
                        "field": fk,
                        "title": title,
                        "role": role,
                        "value": inps[fk],
                    })

        # 4. Models (Loader nodes or model filename fields)
        for fk, fv in inps.items():
            if not isinstance(fv, str):
                continue
            fkl = fk.lower()
            if fkl in model_field_hints or ("loader" in clow and any(h in fkl for h in ("name", "model", "ckpt", "vae", "clip"))):
                opts = get_field_options(ctype, fk)
                if opts or fkl in model_field_hints:
                    exists = (not opts) or (fv in opts) or (fv in ("", "None", "none"))
                    if not exists:
                        missing_models.append({"type": "Model", "name": fv, "node": title})
                    models.append({
                        "node_id": str(nid),
                        "field": fk,
                        "title": title,
                        "class_type": ctype,
                        "value": fv,
                        "options": opts,
                        "exists": exists,
                    })

        # 5. Video / Sampler parameters
        # Also catch PrimitiveInt / PrimitiveFloat / INTConstant / FloatConstant used for duration/resolution
        if clow in ("primitiveint", "primitivefloat", "intconstant", "floatconstant") and "value" in inps and isinstance(inps["value"], (int, float)):
            is_int_prim = "int" in clow
            lbl_p = title
            if any(k in tlow for k in ("时长", "秒", "duration", "sec")):
                lbl_p = "⏱️ Thời lượng (giây)"
            elif any(k in tlow for k in ("宽", "width")):
                lbl_p = "Chiều rộng (Width)"
            elif any(k in tlow for k in ("高", "height")):
                lbl_p = "Chiều cao (Height)"
            params.append({
                "node_id": str(nid),
                "field": "value",
                "title": title,
                "label": lbl_p,
                "type": "int" if is_int_prim else "float",
                "value": inps["value"],
                "options": [],
            })
        for fk, fv in inps.items():
            if isinstance(fv, list):
                continue
            fkl = fk.lower()
            if fkl in param_defs:
                lbl, ptype = param_defs[fkl]
                opts = get_field_options(ctype, fk) if ptype == "select" else []
                params.append({
                    "node_id": str(nid),
                    "field": fk,
                    "title": title,
                    "label": lbl,
                    "type": ptype,
                    "value": fv,
                    "options": opts,
                })

    # Put Duration, Aspect Ratio, Resolution (MP / Width / Height) first for quick access
    _prio = {"value": 0, "duration": 0, "seconds": 0, "aspect_ratio": 1, "megapixels": 2, "resolution": 2, "width": 3, "height": 4, "length": 5, "num_frames": 5, "fps": 6, "frame_rate": 6}
    params.sort(key=lambda p: _prio.get(p["field"].lower(), 20))

    return {
        "node_count": len(graph or {}),
        "prompts": prompts,
        "images": images,
        "models": models,
        "loras": loras,
        "params": params,
        "missing_nodes": missing_nodes,
        "missing_models": missing_models,
    }


def _sanitize_video_wf_graph(graph: dict, obj_info: dict) -> None:
    """
    Auto-repair common UI->API conversion mismatches before sending to ComfyUI:
    1. Strip unknown UI-only nodes (like Chinese group muters) that aren't in ComfyUI.
    2. Disconnect unused LoadImage nodes whose default author filename doesn't exist in COMFY_IN.
    3. Validate scalar inputs against /object_info specs (type, min/max, COMBO options) and
       auto-repair invalid/shifted values to the node's official default value.
    """
    # 1. Remove nodes whose class_type doesn't exist in ComfyUI (e.g. UI-only group muters)
    if obj_info:
        for nid in list(graph.keys()):
            ctype = str((graph.get(nid) or {}).get("class_type", "")).strip()
            if ctype and ctype not in obj_info:
                graph.pop(nid, None)

    # 2. Identify LoadImage nodes whose image file does NOT exist in COMFY_IN
    missing_img_nids = set()
    for nid, node in list(graph.items()):
        if not isinstance(node, dict):
            continue
        ctype = str(node.get("class_type", "")).strip().lower()
        if ctype in ("loadimage", "loadimagemask"):
            img_val = (node.get("inputs") or {}).get("image")
            if isinstance(img_val, str):
                p = COMFY_IN / img_val
                if not img_val.strip() or not p.exists():
                    missing_img_nids.add(str(nid))

    if missing_img_nids:
        for nid in missing_img_nids:
            graph.pop(nid, None)
        # Disconnect any link referencing those missing LoadImage nodes
        for nid, node in graph.items():
            inps = (node or {}).get("inputs") or {}
            for fk in list(inps.keys()):
                fv = inps[fk]
                if isinstance(fv, list) and len(fv) >= 1 and str(fv[0]) in missing_img_nids:
                    inps.pop(fk, None)

    # 3. Validate & auto-repair scalar inputs against /object_info
    for nid, node in graph.items():
        if not isinstance(node, dict):
            continue
        ctype = str(node.get("class_type", "")).strip()
        info = obj_info.get(ctype) if isinstance(obj_info, dict) else None
        if not isinstance(info, dict):
            continue
        inps = node.get("inputs") or {}
        inp_def = info.get("input") or {}
        spec_map = {}
        for grp in ("required", "optional"):
            for fn, fspec in (inp_def.get(grp) or {}).items():
                spec_map[fn] = fspec

        for fk in list(inps.keys()):
            fv = inps[fk]
            if isinstance(fv, list):
                # Drop dangling link if target node was removed
                if fv and str(fv[0]) not in graph:
                    inps.pop(fk, None)
                continue
            # Never overwrite a valid freshly-uploaded LoadImage file with cached /object_info opts[0]!
            if ctype.lower() in ("loadimage", "loadimagemask") and fk == "image" and isinstance(fv, str) and (COMFY_IN / fv).exists():
                continue
            spec = spec_map.get(fk)
            if not isinstance(spec, list) or not spec:
                continue
            first = spec[0]
            meta = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if isinstance(first, list):
                opts = first
                if opts and fv not in opts:
                    inps[fk] = meta.get("default") if meta.get("default") in opts else opts[0]
            elif isinstance(first, str):
                ft = first.upper()
                if ft == "COMBO":
                    opts = meta.get("options") or []
                    if opts and fv not in opts:
                        inps[fk] = meta.get("default") if meta.get("default") in opts else opts[0]
                elif ft == "FLOAT":
                    try:
                        val = float(fv)
                        if "min" in meta and val < float(meta["min"]):
                            val = float(meta.get("default", meta["min"]))
                        if "max" in meta and val > float(meta["max"]):
                            val = float(meta.get("default", meta["max"]))
                        inps[fk] = val
                    except Exception:
                        inps[fk] = float(meta.get("default", 0.0))
                elif ft == "INT":
                    try:
                        val = int(round(float(fv)))
                        if "min" in meta and val < int(meta["min"]):
                            val = int(meta.get("default", meta["min"]))
                        if "max" in meta and val > int(meta["max"]):
                            val = int(meta.get("default", meta["max"]))
                        inps[fk] = val
                    except Exception:
                        inps[fk] = int(meta.get("default", 0))
                elif ft == "BOOLEAN":
                    if not isinstance(fv, bool):
                        inps[fk] = bool(meta.get("default", False))
                elif ft == "STRING":
                    if not isinstance(fv, str):
                        inps[fk] = str(meta.get("default", ""))

        # 4. Fill any missing REQUIRED scalar / COMBO / COMFY_DYNAMICCOMBO_V3 inputs with defaults
        for fn, fspec in (inp_def.get("required") or {}).items():
            if fn in inps or not isinstance(fspec, list) or not fspec:
                continue
            first = fspec[0]
            meta = fspec[1] if len(fspec) > 1 and isinstance(fspec[1], dict) else {}
            if isinstance(first, list) and first:
                inps[fn] = meta.get("default") if meta.get("default") in first else first[0]
            elif isinstance(first, str):
                ft = first.upper()
                if ft == "COMFY_DYNAMICCOMBO_V3":
                    opts = meta.get("options") or []
                    if opts and isinstance(opts[0], dict):
                        opt0 = opts[0]
                        inps[fn] = opt0.get("key", "")
                        sub_req = (opt0.get("inputs") or {}).get("required") or {}
                        for sub_k, sub_spec in sub_req.items():
                            full_k = f"{fn}.{sub_k}"
                            if full_k not in inps and isinstance(sub_spec, list) and len(sub_spec) > 1 and isinstance(sub_spec[1], dict):
                                if "default" in sub_spec[1]:
                                    inps[full_k] = sub_spec[1]["default"]
                elif ft == "COMBO":
                    opts = meta.get("options") or []
                    if opts:
                        inps[fn] = meta.get("default") if meta.get("default") in opts else opts[0]
                elif ft == "FLOAT":
                    inps[fn] = float(meta.get("default", 0.0))
                elif ft == "INT":
                    inps[fn] = int(meta.get("default", 0))
                elif ft == "BOOLEAN":
                    inps[fn] = bool(meta.get("default", False))
                elif ft == "STRING":
                    inps[fn] = str(meta.get("default", ""))


def _apply_video_wf_overrides(graph: dict, overrides: dict, seed_random: bool = True) -> tuple[str, int, str]:
    """Apply user prompt/model/LoRA/param overrides onto a workflow graph copy. Returns (prompt_summary, seed_used, ar_txt)."""
    prompt_summary = ""
    seed_used = random.randint(10000, 999999999)
    width_val = None
    height_val = None

    for key, val in (overrides or {}).items():
        # key format: "<node_id>::<field>"
        if "::" not in str(key):
            continue
        nid, field = str(key).split("::", 1)
        if nid not in graph or not isinstance(graph[nid], dict):
            continue
        inps = graph[nid].setdefault("inputs", {})
        if isinstance(inps.get(field), list):
            continue  # Never overwrite a wired link
        inps[field] = val
        fl = field.lower()
        if fl in ("text", "prompt", "positive_prompt") and isinstance(val, str) and val.strip() and not prompt_summary:
            prompt_summary = val.strip()
        if fl in ("seed", "noise_seed"):
            try:
                seed_used = int(val)
            except Exception:
                pass
        if fl == "width":
            width_val = val
        if fl == "height":
            height_val = val

    # If seed_random is True, randomize every non-linked seed/noise_seed in the graph
    if seed_random:
        seed_used = random.randint(10000, 999999999)
        for nid, node in graph.items():
            inps = (node or {}).get("inputs") or {}
            for sf in ("seed", "noise_seed"):
                if sf in inps and not isinstance(inps[sf], list):
                    inps[sf] = seed_used

    ar_txt = f"{width_val}×{height_val}" if (width_val and height_val) else "Custom"
    return prompt_summary, seed_used, ar_txt


def _save_video_workflow(wf_rec: dict) -> None:
    VIDEO_WF_DIR.mkdir(parents=True, exist_ok=True)
    fp = VIDEO_WF_DIR / f"{wf_rec['id']}.json"
    fp.write_text(json.dumps(wf_rec, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_video_workflow(wf_id: str) -> dict | None:
    safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "", str(wf_id or "").strip())
    if not safe_id:
        return None
    fp = VIDEO_WF_DIR / f"{safe_id}.json"
    if not fp.exists():
        return None
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return None


def _list_video_workflows() -> list[dict]:
    VIDEO_WF_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for fp in sorted(VIDEO_WF_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            out.append({
                "id": d.get("id", fp.stem),
                "name": d.get("name", fp.stem),
                "format": d.get("format", "api"),
                "node_count": len(d.get("graph") or {}),
                "created_at": d.get("created_at", ""),
            })
        except Exception:
            continue
    return out


def build_h3_latent_2x_upscale_graph(
    video_in_name: str,
    target_w: int,
    target_h: int,
    prefix: str,
    seed: int = 42,
    prompt_text: str = "",
) -> dict:
    """
    MiniMax H3 Latent 3D 2x Upscale (Cách 2):
    VHS_LoadVideo -> VAEEncode -> MiniMaxH3LatentUpscaleWithModel (2x) ->
    LTXVConcatAVLatent -> DenoMiniMaxH3TiledSampler (1-step turbo refine) ->
    VAEDecode -> VHS_VideoCombine (preserving original audio).
    """
    p_txt = (prompt_text or "").strip() or (
        "High definition crisp detailed video, natural textures, sharp facial features, clean smooth motion."
    )
    return {
        "10": {"class_type": "VHS_LoadVideo", "inputs": {"video": video_in_name, "force_rate": 0, "custom_width": 0, "custom_height": 0, "frame_load_cap": 0, "skip_first_frames": 0, "select_every_nth": 1, "format": "None"}},
        "11": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "12": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "13": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "type": "minimax", "device": "default"}},
        "14": {"class_type": "UNETLoader", "inputs": {"unet_name": "MiniMax-H3_DenoMix_ref2va_pruned_int8_v3.safetensors", "weight_dtype": "default"}},
        "15": {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["11", 0]}},
        "16": {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["10", 2], "vae": ["12", 0]}},
        "17": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": "minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors"}},
        "18": {"class_type": "MiniMaxH3LatentUpscaleWithModel", "inputs": {"model": ["17", 0], "samples": ["15", 0], "width": int(target_w), "height": int(target_h)}},
        "19": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["18", 0], "audio_latent": ["16", 0]}},
        "20": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["13", 0], "text": p_txt}},
        "21": {"class_type": "H3SparseAttentionAdvanced", "inputs": {"model": ["14", 0], "video_budget": 0.15, "early_steps": 0, "early_kv": 0.5, "late_steps": 0, "late_kv": 0.35, "backend": "Kitchen INT8 64Q x 64KV (Quality)", "early_schedule": "Ramp", "video_token_order": "1x8x8"}},
        "22": {"class_type": "H3MemoryOptimization", "inputs": {"model": ["21", 0], "fused_qkv": "auto", "mlp_memory": "auto", "chunk_rows": 4096, "preserve_precision": True, "precision_mode": "Preserve native", "qkv_streaming_mode": "Auto", "embedding_memory_mode": "Auto", "kitchen_v_memory_mode": "Standard"}},
        "23": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["22", 0], "lora_name": "minimax_h3_dmd_ref2va_8step_turbo_pruned.safetensors", "strength_model": 1.0}},
        "24": {"class_type": "MiniMaxH3SigmaShift", "inputs": {"model": ["23", 0], "shift_video": 12.0, "shift_audio": 3.0}},
        "25": {"class_type": "BasicScheduler", "inputs": {"model": ["24", 0], "scheduler": "simple", "steps": 8, "denoise": 1.0}},
        "26": {"class_type": "SplitSigmas", "inputs": {"sigmas": ["25", 0], "step": 7}},
        "27": {"class_type": "DenoMiniMaxH3TiledSampler", "inputs": {"model": ["24", 0], "positive": ["20", 0], "latent": ["19", 0], "sigmas": ["26", 1], "seed": int(seed), "tile_width": 896, "tile_height": 704, "overlap_x": 256, "overlap_y": 320}},
        "28": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["27", 0]}},
        "29": {"class_type": "VAEDecode", "inputs": {"samples": ["28", 0], "vae": ["11", 0]}},
        "30": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["29", 0], "audio": ["10", 2], "frame_rate": 24, "loop_count": 0, "filename_prefix": prefix, "format": "video/h264-mp4", "pix_fmt": "yuv420p", "crf": 17, "save_metadata": True, "trim_to_audio": False, "pingpong": False, "save_output": True}},
    }


_FACE_YOLO_MODEL = None
_FACE_YOLO_PATH = MODELS_ROOT / "ultralytics" / "bbox" / "face_yolov8n.pt"


def _crop_head_hair_ref(image_filename: str) -> str:
    """
    Crop a full-body / half-body reference image down to ONLY head + face + hair
    (removing shirt, bow tie, bag, skirt, etc.) so Krea2 Identity Edit keeps identity
    without copying the reference outfit when keep_ref_outfit=False.
    Runs on CPU (~0.15s, zero VRAM) and caches result in COMFY_IN.
    """
    global _FACE_YOLO_MODEL
    fn = str(image_filename or "").strip()
    if not fn or fn.startswith("headcrop_"):
        return fn
    src = COMFY_IN / fn
    if not src.exists():
        return fn
    out_name = f"headcrop_{src.stem}.png"
    out_path = COMFY_IN / out_name
    if out_path.exists():
        return out_name
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB")
        W, H = im.size
        box = None
        if _FACE_YOLO_PATH.exists():
            try:
                if _FACE_YOLO_MODEL is None:
                    from ultralytics import YOLO
                    _FACE_YOLO_MODEL = YOLO(str(_FACE_YOLO_PATH))
                res = _FACE_YOLO_MODEL.predict(im, device="cpu", conf=0.25, verbose=False)
                if res and len(res) > 0 and res[0].boxes is not None and len(res[0].boxes) > 0:
                    # Pick largest face box (in case of character sheet with close-up + small views)
                    best = None
                    best_area = -1.0
                    for b in res[0].boxes.xyxy.tolist():
                        area = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
                        if area > best_area:
                            best_area = area
                            best = b
                    if best is not None:
                        x1, y1, x2, y2 = best
                        fw = x2 - x1
                        fh = y2 - y1
                        cx1 = int(max(0, x1 - fw * 0.90))
                        cy1 = int(max(0, y1 - fh * 0.85))
                        cx2 = int(min(W, x2 + fw * 0.90))
                        cy2 = int(min(H, y2 + fh * 0.30))
                        if (cy2 - cy1) < H * 0.82 or (cx2 - cx1) < W * 0.82:
                            box = (cx1, cy1, cx2, cy2)
            except Exception:
                box = None
        if box is None and H > W * 1.15:
            # Fallback for tall full-body image if YOLO missed face: keep top 42% (head & hair)
            box = (0, 0, W, int(H * 0.42))
        if box is not None and (box[2] - box[0]) >= 64 and (box[3] - box[1]) >= 64:
            im.crop(box).save(out_path, format="PNG")
            return out_name
    except Exception:
        pass
    return fn


def _crop_single_view_from_sheet(image_filename: str) -> str:
    """
    If the reference image is a multi-view Character Sheet (2+ detected faces),
    automatically crop ONE clean full-body single-person view (preferring the
    front-facing full-body standing figure) so Flux2 Klein / Krea2 ReferenceLatent
    never reproduces a multi-panel Character Sheet layout.
    Returns original filename if it's already a single-person image.
    """
    global _FACE_YOLO_MODEL
    fn = str(image_filename or "").strip()
    if not fn or fn.startswith("singleview_"):
        return fn
    src = COMFY_IN / fn
    if not src.exists():
        return fn
    out_name = f"singleview_{src.stem}.png"
    out_path = COMFY_IN / out_name
    if out_path.exists():
        return out_name
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB")
        W, H = im.size
        if not _FACE_YOLO_PATH.exists():
            return fn
        if _FACE_YOLO_MODEL is None:
            from ultralytics import YOLO
            _FACE_YOLO_MODEL = YOLO(str(_FACE_YOLO_PATH))
        res = _FACE_YOLO_MODEL.predict(im, device="cpu", conf=0.22, verbose=False)
        boxes = []
        if res and len(res) > 0 and res[0].boxes is not None and len(res[0].boxes) > 0:
            for b in res[0].boxes.xyxy.tolist():
                x1, y1, x2, y2 = b
                fw, fh = max(1.0, x2 - x1), max(1.0, y2 - y1)
                boxes.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "cx": (x1 + x2) / 2.0, "fw": fw, "fh": fh, "area": fw * fh})
        if len(boxes) < 2:
            return fn

        # Separate huge close-up portrait face from full-body standing faces
        areas = sorted([b["area"] for b in boxes])
        max_area = areas[-1]
        small_boxes = [b for b in boxes if b["area"] < max_area * 0.45]
        if small_boxes:
            # Sheet with close-up + full-body views -> pick leftmost full-body (front view)
            small_boxes.sort(key=lambda b: b["cx"])
            target = small_boxes[0]
        else:
            # Sheet with N similar-sized views -> pick middle (or leftmost if 2)
            boxes.sort(key=lambda b: b["cx"])
            target = boxes[len(boxes) // 2] if len(boxes) >= 3 else boxes[0]

        tx1, ty1, tx2, ty2 = target["x1"], target["y1"], target["x2"], target["y2"]
        tcx, tfw, tfh = target["cx"], target["fw"], target["fh"]
        half_w = max(tfw * 2.5, tfh * 2.1)
        cx1 = max(0.0, tcx - half_w)
        cx2 = min(float(W), tcx + half_w)

        # Clamp strictly so no neighboring face bleeds into our single-character panel
        for ob in boxes:
            if ob is target:
                continue
            if ob["cx"] < tcx:
                mid = (ob["x2"] + tx1) / 2.0
                if ob["area"] > target["area"] * 2.2:
                    # Huge close-up on the left -> stay strictly to the right of its right edge
                    mid = max(mid, ob["x2"] + tfw * 0.35)
                cx1 = max(cx1, mid)
            elif ob["cx"] > tcx:
                mid = (tx2 + ob["x1"]) / 2.0
                cx2 = min(cx2, mid)

        cy1 = max(0.0, ty1 - tfh * 1.4)
        cy2 = float(H)
        ix1, iy1, ix2, iy2 = int(round(cx1)), int(round(cy1)), int(round(cx2)), int(round(cy2))
        if (ix2 - ix1) >= 128 and (iy2 - iy1) >= 192 and (ix2 - ix1) < int(W * 0.85):
            im.crop((ix1, iy1, ix2, iy2)).save(out_path, format="PNG")
            return out_name
    except Exception:
        pass
    return fn


_HAIR_COLOR_RE = re.compile(
    r"\b(?:long\s+|short\s+|flowing\s+|wavy\s+|curly\s+|straight\s+|tousled\s+|windblown\s+){0,3}"
    r"(?:white|silver|silver-white|black|dark\s+brown|brown|dark|blonde|golden|red|pink|chestnut|auburn|ginger|grey|gray)"
    r"(?:[- ]black|[- ]brown|[- ]blonde)?\s+hair\b",
    re.IGNORECASE,
)


def _adapt_prompt_for_ref(prompt_text: str, keep_ref_outfit: bool) -> tuple[str, bool]:
    """
    Strip conflicting subject/hair (and outfit when keep_ref_outfit=True) tokens from a prompt
    so diffusion models don't blend prompt hair/clothes with the reference image.
    Returns (adapted_prompt, is_structured_clean).
    """
    txt = (prompt_text or "").strip()
    if not txt:
        return txt, True

    has_px = bool(re.search(r"\*\*Subject:\*\*", txt, re.IGNORECASE))
    if has_px:
        # Replace **Subject:** section completely so no conflicting age/face/hair leaks in
        txt = re.sub(
            r"(\*\*Subject:\*\*)[\s\S]*?(?=\n\s*\*\*[A-Z]|\Z)",
            r"\1 The exact same character from the reference image, preserving their identical face, eyes, hair color, hairstyle, headwear, and distinctive features.\n\n",
            txt,
            flags=re.IGNORECASE,
        )
        if keep_ref_outfit:
            txt = re.sub(
                r"(\*\*Attire and Accessories:\*\*)[\s\S]*?(?=\n\s*\*\*[A-Z]|\Z)",
                r"\1 Wearing the exact same outfit, clothing, ribbons, stockings, footwear, and accessories shown in the reference image.\n\n",
                txt,
                flags=re.IGNORECASE,
            )
        # Scrub any leftover hair-color mentions in other sections (e.g. "rim light glows on her white hair")
        txt = _HAIR_COLOR_RE.sub("hair", txt)
        txt = re.sub(r"\b(?:mature woman|young woman|young man|old man|East Asian woman)\b", "the character from the reference image", txt, flags=re.IGNORECASE)
        return txt.strip(), True

    # Unstructured free-form prompt: scrub hair colors and signal caller to let Qwen3-VL strip conflicting traits if needed
    cleaned = _HAIR_COLOR_RE.sub("hair", txt)
    return cleaned, False


def build_studio2_graph(
    style_key: str,
    prompt_text: str,
    seed: int,
    width: int,
    height: int,
    loras: list[dict],
    prefix: str,
    use_ai_prompt: bool = False,
    idea_text: str = "",
    ref_filename: str = "",
    denoise: float = 0.75,
    negative_prompt: str = "",
    adv_pose_filename: str = "",
    adv_char_filename: str = "",
    force_size: bool = False,
    hires_override=None,
    face_refine: bool = False,
    face_refine_denoise: float = 0.35,
    use_pixaroma: bool = False,
    keep_ref_outfit: bool = False,
    raw_ref: bool = False,
) -> dict:
    cfg = STUDIO2_STYLES.get(style_key, STUDIO2_STYLES["real"])
    _default_k2_hr = {"mode": "pixel", "scale": 1.5, "steps": 6, "denoise": 0.28}
    _is_krea2_style = cfg.get("arch") not in ("sdxl", "qwen_edit_2511", "anima")
    if hires_override is not None:
        # per-request 2nd-pass settings ({} or False = off, True = style/Krea2 default)
        if hires_override is True:
            cfg = {**cfg, "hires": cfg.get("hires") or _default_k2_hr}
        else:
            cfg = {**cfg, "hires": hires_override or None}
    elif cfg.get("hires") is None and _is_krea2_style:
        cfg = {**cfg, "hires": _default_k2_hr}
    _trig = cfg.get("trigger", "")
    if _trig and prompt_text and _trig.strip(", ") not in prompt_text:
        prompt_text = f"{_trig}{prompt_text}"
    if cfg.get("arch") == "qwen_edit_2511":
        q_prompt = (prompt_text or "").strip()
        if not q_prompt or q_prompt == "Editorial portrait photograph, natural lighting":
            q_prompt = "transform the image to realistic photograph,"
        g = {
            "37": {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}},
            "38": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
            "39": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        }
        m_ref = ["37", 0]
        next_nid = 169
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            nid = str(next_nid)
            next_nid += 1
            g[nid] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {
                    "model": m_ref,
                    "lora_name": lname,
                    "strength_model": float(item.get("strength", 1.0)),
                },
            }
            m_ref = [nid, 0]
        g["66"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": m_ref, "shift": 3}}
        g["75"] = {"class_type": "CFGNorm", "inputs": {"model": ["66", 0], "strength": 1}}
        eff_img = (ref_filename or adv_char_filename or "").strip()
        if eff_img:
            if not raw_ref:
                if not keep_ref_outfit:
                    eff_img = _crop_head_hair_ref(eff_img)
                q_prompt, _ = _adapt_prompt_for_ref(q_prompt, keep_ref_outfit)
                if keep_ref_outfit:
                    q_prompt = (
                        "The exact same character and exact same outfit from the reference image, "
                        f"placed into this scene: {q_prompt}"
                    )
                else:
                    q_prompt = (
                        "The exact same character (face, hair, features) from the reference image, "
                        f"wearing the outfit and in the scene described here: {q_prompt}"
                    )
            g["78"] = {"class_type": "LoadImage", "inputs": {"image": eff_img}}
            g["301"] = {
                "class_type": "LayerUtility: ImageScaleByAspectRatio V2",
                "inputs": {
                    "image": ["78", 0],
                    "aspect_ratio": "original",
                    "proportional_width": 1,
                    "proportional_height": 1,
                    "fit": "crop",
                    "method": "nearest",
                    "round_to_multiple": "None",
                    "scale_to_side": "longest",
                    "scale_to_length": 1536,
                    "background_color": "#000000",
                },
            }
            if force_size:
                g["88"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            else:
                g["88"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["301", 0], "vae": ["39", 0]}}
            g["110"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["38", 0], "vae": ["39", 0], "image1": ["301", 0], "prompt": q_prompt}}
            latent_ref = ["88", 0]
        else:
            g["88"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            g["110"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["38", 0], "vae": ["39", 0], "prompt": q_prompt}}
            latent_ref = ["88", 0]
        g["77"] = {"class_type": "TextEncodeQwenImageEdit", "inputs": {"clip": ["38", 0], "vae": ["39", 0], "prompt": str(negative_prompt or "")}}
        g["325"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["110", 0], "reference_latents_method": "index_timestep_zero"}}
        g["326"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["77", 0], "reference_latents_method": "index_timestep_zero"}}
        g["3"] = {
            "class_type": "KSampler",
            "inputs": {
                "model": ["75", 0],
                "positive": ["325", 0],
                "negative": ["326", 0],
                "latent_image": latent_ref,
                "seed": seed,
                "steps": 4,
                "cfg": 1,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1,
            },
        }
        g["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["39", 0]}}
        q_out = ["8", 0]
        if face_refine:
            q_out = _attach_face_refine_to_graph(
                g, q_out, ["75", 0], ["38", 0], ["39", 0], ["325", 0], ["326", 0],
                seed=seed, steps=4, cfg_val=1.0, sampler_name="euler", scheduler="simple", denoise=face_refine_denoise,
            )
        g["11"] = {"class_type": "SaveImage", "inputs": {"images": q_out, "filename_prefix": prefix}}
        return g

    if cfg.get("arch") == "mj_v2":
        g = {
            "197": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
            "201": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
            "215": {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}},
        }
        m_ref = ["215", 0]
        next_nid = 206
        for item in (loras or []):
            if not isinstance(item, dict) or not item.get("enabled", True):
                continue
            lname = str(item.get("name", "")).strip()
            if not lname:
                continue
            nid = str(next_nid)
            next_nid += 1
            g[nid] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {
                    "model": m_ref,
                    "lora_name": lname,
                    "strength_model": float(item.get("strength", 0.6)),
                },
            }
            m_ref = [nid, 0]
        mj_need_ai = bool((use_ai_prompt and idea_text.strip()) or (use_pixaroma and not (ref_filename and len(prompt_text.strip()) > 120) and (idea_text.strip() or prompt_text.strip())))
        if mj_need_ai:
            src_idea = idea_text.strip() or prompt_text.strip()
            extra_note = f" Also incorporate: {prompt_text}." if (idea_text.strip() and prompt_text.strip()) else ""
            if use_pixaroma:
                mj_gen_prompt = (
                    f"{PIXAROMA_6PART_INSTRUCTION}\n"
                    f"Target aesthetic: ultra-detailed cinematic Midjourney-style image with rich atmosphere, natural lighting, and fine textures.{extra_note}\n"
                    f"User idea/input: {src_idea}"
                )
            else:
                mj_gen_prompt = (
                    "Expand the following idea into one ultra-detailed, cinematic Midjourney-style AI image prompt "
                    "with rich atmosphere, dramatic lighting, fine textures, and editorial composition."
                    f"{extra_note} Output ONLY the final prompt text.\nIdea: {src_idea}"
                )
            g["3"] = {
                "class_type": "TextGenerate",
                "inputs": {
                    "clip": ["197", 0],
                    "prompt": mj_gen_prompt,
                    "max_length": 650 if use_pixaroma else 420,
                    "sampling_mode": "on",
                    "sampling_mode.temperature": 0.45 if use_pixaroma else 0.55,
                    "sampling_mode.top_k": 40,
                    "sampling_mode.top_p": 0.9,
                    "sampling_mode.min_p": 0.05,
                    "sampling_mode.repetition_penalty": 1.05,
                    "sampling_mode.seed": seed,
                },
            }
            text_ref = ["3", 0]
            if _trig:
                g["309"] = {"class_type": "StringConcatenate", "inputs": {"string_a": _trig, "string_b": text_ref, "delimiter": ""}}
                text_ref = ["309", 0]
            g["60"] = {"class_type": "PreviewAny", "inputs": {"source": text_ref}}
        else:
            text_ref = prompt_text or "A cinematic dark-fantasy editorial portrait, dramatic chiaroscuro lighting, fine film grain, ultra-detailed"

        mj_id_lora = (
            "krea2_identity_edit_v2.safetensors"
            if (MODELS_ROOT / "loras" / "krea2_identity_edit_v2.safetensors").exists()
            else (
                "krea2_identity_edit_v1_2_r64.safetensors"
                if (MODELS_ROOT / "loras" / "krea2_identity_edit_v1_2_r64.safetensors").exists()
                else ""
            )
        )
        mj_has_pose = bool(adv_pose_filename)
        mj_eff_char = (adv_char_filename or ref_filename or "").strip()
        if mj_eff_char and not keep_ref_outfit:
            mj_eff_char = _crop_head_hair_ref(mj_eff_char)
        mj_has_char = bool(mj_eff_char)
        mj_use_id = bool(mj_id_lora) and (mj_has_pose or mj_has_char)

        g["198"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
        m_ref_fr = m_ref

        if mj_use_id:
            if mj_has_pose and mj_has_char:
                g["241"] = {"class_type": "LoadImage", "inputs": {"image": adv_pose_filename}}
                g["245"] = {"class_type": "LoadImage", "inputs": {"image": mj_eff_char}}
                g["243"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["241", 0], "vae": ["201", 0]}}
                g["246"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["245", 0], "vae": ["201", 0]}}
                enc_p = (
                    f"Replace the pose figure in image 1 with the character from image 2, strictly keeping the exact pose "
                    f"from image 1. Remove all sketch lines and blank background. {text_ref}"
                    if isinstance(text_ref, str)
                    else text_ref
                )
                g["199"] = {
                    "class_type": "Krea2EditGroundedEncode",
                    "inputs": {"clip": ["197", 0], "prompt": enc_p, "image": ["241", 0], "image_b": ["245", 0], "grounding_px": 768},
                }
                mj_patch_extra = {
                    "source_latent_b": ["246", 0],
                    "source_image_b": ["245", 0],
                    "ref_position_a": "aligned (trained)",
                    "ref_position": "beside (right of target)",
                    "ref_boost_a": 1.0,
                    "ref_boost": 1.15,
                }
            elif mj_has_pose:
                g["241"] = {"class_type": "LoadImage", "inputs": {"image": adv_pose_filename}}
                g["243"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["241", 0], "vae": ["201", 0]}}
                enc_p = (
                    f"Replace the anatomical pose sketch completely with: {text_ref}. "
                    f"Completely remove all sketch outlines, joint circles, and blank background."
                    if isinstance(text_ref, str)
                    else text_ref
                )
                g["199"] = {
                    "class_type": "Krea2EditGroundedEncode",
                    "inputs": {"clip": ["197", 0], "prompt": enc_p, "image": ["241", 0], "grounding_px": 768},
                }
                mj_patch_extra = {"ref_position": "aligned (trained)", "ref_boost": 1.0}
            else:
                g["241"] = {"class_type": "LoadImage", "inputs": {"image": mj_eff_char}}
                g["243"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["241", 0], "vae": ["201", 0]}}
                if isinstance(text_ref, str):
                    adapted, is_clean = _adapt_prompt_for_ref(text_ref, keep_ref_outfit)
                    if is_clean:
                        mj_enc_p = adapted
                    else:
                        outfit_rule = (
                            "REPLACE all clothing/outfit/accessories in the prompt with the EXACT outfit/clothing from the reference image."
                            if keep_ref_outfit
                            else "KEEP the clothing/outfit requested in the prompt, replacing ONLY the person's face, hair color, hairstyle, and headwear/ears/tail with the reference image."
                        )
                        g["248"] = {
                            "class_type": "TextGenerate",
                            "inputs": {
                                "clip": ["197", 0],
                                "image": ["241", 0],
                                "prompt": (
                                    "Rewrite the prompt below for the EXACT character shown in the reference image. "
                                    f"{outfit_rule} Keep the exact pose, framing, setting, and lighting from the prompt. "
                                    "Do NOT mention any conflicting hair color or old clothes. Output ONLY the final English prompt.\n"
                                    f"Prompt: {adapted}"
                                ),
                                "max_length": 300,
                                "sampling_mode": "on",
                                "sampling_mode.temperature": 0.2,
                                "sampling_mode.top_k": 40,
                                "sampling_mode.top_p": 0.9,
                                "sampling_mode.min_p": 0.05,
                                "sampling_mode.repetition_penalty": 1.05,
                                "sampling_mode.seed": seed,
                            },
                        }
                        mj_enc_p = ["248", 0]
                        g["60"] = {"class_type": "PreviewAny", "inputs": {"source": mj_enc_p}}
                else:
                    mj_enc_p = text_ref
                g["199"] = {
                    "class_type": "Krea2EditGroundedEncode",
                    "inputs": {"clip": ["197", 0], "prompt": mj_enc_p, "image": ["241", 0], "grounding_px": 768},
                }
                mj_patch_extra = {"ref_position": "beside (right of target)", "ref_boost": 1.35 if keep_ref_outfit else 0.95}

            g["250"] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {"model": m_ref, "lora_name": mj_id_lora, "strength_model": 1.0 if keep_ref_outfit else 0.90},
            }
            g["251"] = {
                "class_type": "Krea2EditModelPatch",
                "inputs": {
                    "model": ["250", 0],
                    "source_latent": ["243", 0],
                    "vae": ["201", 0],
                    "source_image": ["241", 0],
                    "target_latent": ["198", 0],
                    "fit_mode": "fit",
                    **mj_patch_extra,
                },
            }
            m_ref = ["251", 0]
        else:
            g["199"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["197", 0], "text": text_ref}}

        g["216"] = {
            "class_type": "ConditioningKrea2Rebalance",
            "inputs": {
                "conditioning": ["199", 0],
                "preset": "balanced",
                "per_layer_weights": "1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 2.5, 5.0, 1.1, 4.0, 1.0",
                "multiplier": 1.0,
                "normalize_mean": True,
            },
        }
        g["200"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["199", 0]}}
        g["202"] = {
            "class_type": "KSampler",
            "inputs": {
                "model": m_ref,
                "positive": ["216", 0],
                "negative": ["200", 0],
                "latent_image": ["198", 0],
                "seed": seed,
                "steps": 8,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        }
        g["203"] = {"class_type": "VAEDecode", "inputs": {"samples": ["202", 0], "vae": ["201", 0]}}
        mj_out = ["203", 0]
        _mj_hr = cfg.get("hires")
        if _mj_hr:
            if _mj_hr.get("mode") == "latent":
                g["253"] = {"class_type": "LatentUpscaleBy", "inputs": {"samples": ["202", 0], "upscale_method": "bilinear", "scale_by": float(_mj_hr.get("scale", 1.5))}}
            else:
                g["252"] = {"class_type": "ImageScaleBy", "inputs": {"image": ["203", 0], "upscale_method": "lanczos", "scale_by": float(_mj_hr.get("scale", 1.5))}}
                g["253"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["252", 0], "vae": ["201", 0]}}
            g["254"] = {"class_type": "KSampler", "inputs": {**g["202"]["inputs"], "latent_image": ["253", 0], "seed": seed + 1,
                        "steps": int(_mj_hr.get("steps", 6)), "denoise": float(_mj_hr.get("denoise", 0.28))}}
            g["255"] = {"class_type": "VAEDecode", "inputs": {"samples": ["254", 0], "vae": ["201", 0]}}
            mj_out = ["255", 0]
        if face_refine:
            mj_out = _attach_face_refine_to_graph(
                g, mj_out, m_ref_fr, ["197", 0], ["201", 0], ["216", 0], ["200", 0],
                seed=seed, steps=8, cfg_val=1.0, sampler_name="euler", scheduler="simple", denoise=face_refine_denoise,
            )
        g["11"] = {"class_type": "SaveImage", "inputs": {"images": mj_out, "filename_prefix": prefix}}
        return g

    is_anima = cfg.get("arch") == "anima"
    if is_anima and prompt_text and not re.search(r"(^|,)\s*(safe|sensitive|nsfw|explicit)\s*(,|$)", prompt_text.lower()):
        # Anima reads a Danbooru rating tag; with none it drifts toward nudity, so default to "safe"
        prompt_text = f"safe, {prompt_text}"
    # Anima (Cosmos-based anime model, Danbooru tags) follows the SDXL path downstream: text prompt + negative, no reference image
    is_sdxl = cfg.get("arch") == "sdxl" or is_anima
    need_ai_expand = bool((use_ai_prompt and idea_text.strip()) or (use_pixaroma and not (ref_filename and len(prompt_text.strip()) > 120) and (idea_text.strip() or prompt_text.strip())))
    if is_anima:
        g = {
            "1": {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}},
            "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": ANIMA_TEXT_ENCODER, "type": "stable_diffusion", "device": "default"}},
            "9": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        }
        clip_ref = ["2", 0]
        vae_ref = ["9", 0]
        if need_ai_expand:
            g["4"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
            qwen_clip_ref = ["4", 0]
    elif is_sdxl:
        g = {
            "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": cfg["base_model"]}},
        }
        clip_ref = ["1", 1]
        vae_ref = ["1", 2]
        if need_ai_expand:
            g["4"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}}
            qwen_clip_ref = ["4", 0]
    else:
        g = {
            "1": {"class_type": "UNETLoader", "inputs": {"unet_name": cfg["base_model"], "weight_dtype": "default"}},
            "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
            "9": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        }
        clip_ref = ["4", 0]
        vae_ref = ["9", 0]
        qwen_clip_ref = ["4", 0]

    if need_ai_expand:
        style_hint = cfg.get("hint") or (
            "35mm cinema film still, dramatic motivated cinematic lighting, natural skin texture, shallow depth of field"
            if style_key == "absolute_cine"
            else (
                "photorealistic editorial photography, natural lighting, authentic skin texture"
                if (cfg.get("branch", "real") == "real" or style_key == "real")
                else "high-quality anime illustration, masterpiece, vibrant lighting"
            )
        )
        clean_idea = idea_text.strip() or prompt_text.strip()
        if ref_filename and not is_sdxl:
            clean_idea = re.sub(r"<Picture\s*\d+>", "the person from the reference image", clean_idea)
        extra_note = f" Also incorporate: {prompt_text}." if (idea_text.strip() and prompt_text.strip()) else ""
        if use_pixaroma:
            expand_prompt = (
                f"{PIXAROMA_6PART_INSTRUCTION}\n"
                f"Target visual style: {style_hint}.{extra_note}\n"
                f"User idea/input: {clean_idea}"
            )
        else:
            expand_prompt = (
                f"Expand the following idea into one rich, detailed English AI image prompt in {style_hint} style. "
                f"Include subject, appearance, pose, clothing, lighting, camera angle, and background.{extra_note} "
                f"Output ONLY the final prompt text.\nIdea: {clean_idea}"
            )
        tg_inputs = {
            "clip": qwen_clip_ref,
            "prompt": expand_prompt,
            "max_length": 650 if use_pixaroma else 360,
            "sampling_mode": "on",
            "sampling_mode.temperature": 0.45 if use_pixaroma else 0.55,
            "sampling_mode.top_k": 40,
            "sampling_mode.top_p": 0.9,
            "sampling_mode.min_p": 0.05,
            "sampling_mode.repetition_penalty": 1.05,
            "sampling_mode.seed": seed,
        }
        if ref_filename and not is_sdxl:
            g["41"] = {"class_type": "LoadImage", "inputs": {"image": ref_filename}}
            tg_inputs["image"] = ["41", 0]
            outfit_rule = (
                "Keep their EXACT outfit/clothing from the reference image unchanged."
                if keep_ref_outfit
                else "Change their clothing/outfit to match the user's requested prompt/idea while keeping their face and hair."
            )
            tg_inputs["prompt"] = (
                f"Look at the person in the reference image (their face, hair, and identity). "
                f"Write one rich, detailed English AI image prompt in {style_hint} style that places THIS EXACT PERSON "
                f"into the requested scene/action: {clean_idea}.{extra_note} "
                f"{outfit_rule} "
                f"Output ONLY the final prompt text."
            )
        g["3"] = {"class_type": "TextGenerate", "inputs": tg_inputs}
        text_ref = ["3", 0]
        if _trig:
            g["309"] = {"class_type": "StringConcatenate", "inputs": {"string_a": _trig, "string_b": text_ref, "delimiter": ""}}
            text_ref = ["309", 0]
    else:
        text_ref = prompt_text or ("masterpiece, high score, great score, absurdres, 1girl" if is_sdxl else "Editorial portrait photograph, natural lighting")
        if ref_filename and not is_sdxl:
            text_ref = re.sub(r"<Picture\s*\d+>", "the person in the reference image", text_ref)

    id_lora_name = (
        "krea2_identity_edit_v2.safetensors"
        if (MODELS_ROOT / "loras" / "krea2_identity_edit_v2.safetensors").exists()
        else (
            "krea2_identity_edit_v1_2_r64.safetensors"
            if (MODELS_ROOT / "loras" / "krea2_identity_edit_v1_2_r64.safetensors").exists()
            else ""
        )
    )
    has_pose_img = bool(adv_pose_filename) and not is_sdxl
    eff_char_img = adv_char_filename or ref_filename
    if eff_char_img and not is_sdxl and not keep_ref_outfit and not raw_ref:
        eff_char_img = _crop_head_hair_ref(eff_char_img)
    has_char_img = bool(eff_char_img) and not is_sdxl
    use_krea2_id = bool(id_lora_name) and (has_pose_img or has_char_img) and not (raw_ref and float(denoise) < 0.95)

    if use_krea2_id:
        if has_pose_img and has_char_img:
            g["41"] = {"class_type": "LoadImage", "inputs": {"image": adv_pose_filename}}
            g["45"] = {"class_type": "LoadImage", "inputs": {"image": eff_char_img}}
            g["7"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            g["43"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["41", 0], "vae": vae_ref}}
            g["46"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["45", 0], "vae": vae_ref}}
            encode_prompt = (
                f"Replace the pose figure in image 1 with the character from image 2, strictly keeping the exact pose "
                f"from image 1. Remove all sketch lines and blank background. {text_ref}"
            )
            g["5"] = {
                "class_type": "Krea2EditGroundedEncode",
                "inputs": {
                    "clip": clip_ref,
                    "prompt": encode_prompt,
                    "image": ["41", 0],
                    "image_b": ["45", 0],
                    "grounding_px": 768,
                },
            }
            patch_inputs_extra = {
                "source_latent_b": ["46", 0],
                "source_image_b": ["45", 0],
                "ref_position_a": "aligned (trained)",
                "ref_position": "beside (right of target)",
                "ref_boost_a": 1.0,
                "ref_boost": 1.15,
            }
        elif has_pose_img:
            g["41"] = {"class_type": "LoadImage", "inputs": {"image": adv_pose_filename}}
            g["7"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            g["43"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["41", 0], "vae": vae_ref}}
            encode_prompt = (
                f"Replace the anatomical pose sketch completely with: {text_ref}. "
                f"Completely remove all sketch outlines, joint circles, and blank background."
            )
            g["5"] = {
                "class_type": "Krea2EditGroundedEncode",
                "inputs": {
                    "clip": clip_ref,
                    "prompt": encode_prompt,
                    "image": ["41", 0],
                    "grounding_px": 768,
                },
            }
            patch_inputs_extra = {
                "ref_position": "aligned (trained)",
                "ref_boost": 1.0,
            }
        else:
            if "41" not in g:
                g["41"] = {"class_type": "LoadImage", "inputs": {"image": eff_char_img}}
            g["7"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            g["43"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["41", 0], "vae": vae_ref}}
            if isinstance(text_ref, str):
                if raw_ref:
                    k2_enc_p = text_ref
                else:
                    adapted, is_clean = _adapt_prompt_for_ref(text_ref, keep_ref_outfit)
                    if is_clean:
                        k2_enc_p = adapted
                    else:
                        outfit_rule = (
                            "REPLACE all clothing/outfit/accessories in the prompt with the EXACT outfit/clothing from the reference image."
                            if keep_ref_outfit
                            else "KEEP the clothing/outfit requested in the prompt, replacing ONLY the person's face, hair color, hairstyle, and headwear/ears/tail with the reference image."
                        )
                        g["48"] = {
                            "class_type": "TextGenerate",
                            "inputs": {
                                "clip": qwen_clip_ref,
                                "image": ["41", 0],
                                "prompt": (
                                    "Rewrite the prompt below for the EXACT character shown in the reference image. "
                                    f"{outfit_rule} Keep the exact pose, framing, setting, and lighting from the prompt. "
                                    "Do NOT mention any conflicting hair color or old clothes. Output ONLY the final English prompt.\n"
                                    f"Prompt: {adapted}"
                                ),
                                "max_length": 300,
                                "sampling_mode": "on",
                                "sampling_mode.temperature": 0.2,
                                "sampling_mode.top_k": 40,
                                "sampling_mode.top_p": 0.9,
                                "sampling_mode.min_p": 0.05,
                                "sampling_mode.repetition_penalty": 1.05,
                                "sampling_mode.seed": seed,
                            },
                        }
                        k2_enc_p = ["48", 0]
                        text_ref = k2_enc_p
            else:
                k2_enc_p = text_ref
            g["5"] = {
                "class_type": "Krea2EditGroundedEncode",
                "inputs": {
                    "clip": clip_ref,
                    "prompt": k2_enc_p,
                    "image": ["41", 0],
                    "grounding_px": 768,
                },
            }
            patch_inputs_extra = {
                "ref_position": "beside (right of target)",
                "ref_boost": 1.35 if keep_ref_outfit else 0.95,
            }
        g["6"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}}
        latent_ref = ["7", 0]
        eff_denoise = 1.0
    else:
        g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": clip_ref, "text": text_ref}}
        if is_sdxl:
            neg_text = negative_prompt.strip() or cfg.get("negative") or "lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry"
            g["6"] = {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "clip": clip_ref,
                    "text": neg_text,
                },
            }
        else:
            g["6"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}}
        if ref_filename:
            if "41" not in g:
                g["41"] = {"class_type": "LoadImage", "inputs": {"image": ref_filename}}
            g["42"] = {"class_type": "ImageScale", "inputs": {"image": ["41", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"}}
            g["43"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["42", 0], "vae": vae_ref}}
            latent_ref = ["43", 0]
            eff_denoise = float(denoise)
        else:
            g["7"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
            latent_ref = ["7", 0]
            eff_denoise = 1.0
    g["60"] = {"class_type": "PreviewAny", "inputs": {"source": text_ref}}

    model_ref = ["1", 0]
    nid = 20
    for item in loras or []:
        if not item.get("enabled", True):
            continue
        lname = str(item.get("name", "")).strip()
        if not lname:
            continue
        strength = float(item.get("strength", 1.0))
        if is_anima:
            g[str(nid)] = {
                "class_type": "LoraLoader",
                "inputs": {"model": model_ref, "clip": clip_ref, "lora_name": lname, "strength_model": strength, "strength_clip": strength},
            }
            clip_ref = [str(nid), 1]
        else:
            g[str(nid)] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {"model": model_ref, "lora_name": lname, "strength_model": strength},
            }
        model_ref = [str(nid), 0]
        nid += 1
    if is_anima:
        for _k in ("5", "6"):
            if g.get(_k, {}).get("class_type") == "CLIPTextEncode":
                g[_k]["inputs"]["clip"] = clip_ref

    if use_krea2_id:
        g[str(nid)] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": id_lora_name, "strength_model": 1.0 if keep_ref_outfit else 0.90},
        }
        model_ref = [str(nid), 0]
        nid += 1
        g[str(nid)] = {
            "class_type": "Krea2EditModelPatch",
            "inputs": {
                "model": model_ref,
                "source_latent": ["43", 0],
                "vae": vae_ref,
                "source_image": ["41", 0],
                "target_latent": ["7", 0],
                "fit_mode": "fit",
                **patch_inputs_extra,
            },
        }
        model_ref = [str(nid), 0]

    is_photo_turbo = "photographic_turbo" in str(cfg.get("base_model", "")).lower()
    default_k2_sampler = "euler" if is_photo_turbo else "er_sde"
    default_k2_sched = "simple" if is_photo_turbo else "beta"
    g["8"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": model_ref,
            "positive": ["5", 0],
            "negative": ["6", 0],
            "latent_image": latent_ref,
            "seed": seed,
            "steps": int(cfg.get("steps", 8)) if is_anima else (26 if is_sdxl else 8),
            "cfg": float(cfg.get("cfg", 1.0)) if is_anima else (5.0 if is_sdxl else 1.0),
            "sampler_name": cfg.get("sampler", "euler") if is_anima else ("euler_ancestral" if is_sdxl else cfg.get("sampler", default_k2_sampler)),
            "scheduler": cfg.get("scheduler", "simple") if is_anima else ("normal" if is_sdxl else cfg.get("scheduler", default_k2_sched)),
            "denoise": eff_denoise,
        },
    }
    _final = ["8", 0]
    _hr = cfg.get("hires")
    if _hr and eff_denoise >= 0.999:
        # second pass like the Anima author's 二采: latent upscale, then a short low-denoise resample
        if _hr.get("mode") == "pixel":
            # decode → lanczos resize in pixel space → re-encode: no latent-interpolation blur
            g["14"] = {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": vae_ref}}
            g["15"] = {"class_type": "ImageScaleBy", "inputs": {"image": ["14", 0], "upscale_method": "lanczos", "scale_by": float(_hr.get("scale", 1.5))}}
            g["12"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["15", 0], "vae": vae_ref}}
        else:
            g["12"] = {"class_type": "LatentUpscaleBy", "inputs": {"samples": ["8", 0], "upscale_method": "bilinear", "scale_by": float(_hr.get("scale", 1.5))}}
        g["13"] = {"class_type": "KSampler", "inputs": {**g["8"]["inputs"], "latent_image": ["12", 0], "seed": seed + 1,
                   "steps": int(_hr.get("steps", 6)), "denoise": float(_hr.get("denoise", 0.2))}}
        _final = ["13", 0]
    g["10"] = {"class_type": "VAEDecode", "inputs": {"samples": _final, "vae": vae_ref}}
    final_img_ref = ["10", 0]
    if face_refine:
        k8 = g["8"]["inputs"]
        final_img_ref = _attach_face_refine_to_graph(
            g, final_img_ref, model_ref, clip_ref, vae_ref, ["5", 0], ["6", 0],
            seed=seed,
            steps=int(k8["steps"]),
            cfg_val=float(k8["cfg"]),
            sampler_name=str(k8["sampler_name"]),
            scheduler=str(k8["scheduler"]),
            denoise=face_refine_denoise,
        )
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": final_img_ref, "filename_prefix": prefix}}
    return g


def _qwen_generate(prompt_text: str, image_name: str = "", max_length: int = 512, temperature: float = 0.25, seed: int | None = None) -> str:
    g = {
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
    }
    tg_inputs = {
        "clip": ["4", 0],
        "prompt": prompt_text,
        "max_length": max_length,
        "sampling_mode": "on",
        "sampling_mode.temperature": temperature,
        "sampling_mode.top_k": 40,
        "sampling_mode.top_p": 0.9,
        "sampling_mode.min_p": 0.05,
        "sampling_mode.repetition_penalty": 1.05,
        "sampling_mode.seed": seed if seed is not None else random.randint(1, 999999),
    }
    if image_name:
        g["10"] = {"class_type": "LoadImage", "inputs": {"image": image_name}}
        tg_inputs["image"] = ["10", 0]
    g["20"] = {"class_type": "TextGenerate", "inputs": tg_inputs}
    g["60"] = {"class_type": "PreviewAny", "inputs": {"source": ["20", 0]}}
    outs = run_comfy_graph(g)
    if "60" in outs and "text" in outs["60"]:
        t = outs["60"]["text"]
        return (t[0] if isinstance(t, list) else str(t)).strip()
    return ""


def _parse_json_obj(raw: str) -> dict:
    m = re.search(r"\{[\s\S]*\}", raw or "")
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def studio2_adv_analyze(mode: str, image_name: str, user_override: str = "") -> dict:
    if mode == "char":
        override_rule = (
            f" CRITICAL OVERRIDE: The user explicitly requested these modifications/details: '{user_override}'. "
            f"You MUST replace any conflicting traits from the image (such as clothing color, outfit, or accessories) with the user's requested details while keeping the person's facial identity, hair, and age from the image."
            if user_override.strip()
            else ""
        )
        prompt = (
            "Analyze ONLY the person's identity, age, facial features, skin tone, hair, and clothing in this image. "
            "COMPLETELY IGNORE and DO NOT mention body pose, hand positions, camera angle, or background/environment."
            f"{override_rule}\n"
            'Return ONLY valid JSON with two keys: {"en": "<concise English subject+outfit clause>", "vi": "<natural Vietnamese translation>"}.'
        )
    elif mode == "pose":
        prompt = (
            "Analyze ONLY the human body pose, posture, head tilt, gaze direction, arm/elbow/wrist angles, hand gestures, "
            "finger positions, leg/foot stance, and action in this image. "
            "COMPLETELY IGNORE and DO NOT mention clothing, hair, facial identity, age, lighting, background, mannequin lines, or wireframe grids.\n"
            'Return ONLY valid JSON with two keys: {"en": "<concise English pose+action clause>", "vi": "<natural Vietnamese translation>"}.'
        )
    else:
        prompt = (
            "Analyze ONLY the background environment, setting, architecture, props, weather, and spatial atmosphere in this image. "
            "COMPLETELY IGNORE and DO NOT mention any person, face, clothing, or pose.\n"
            'Return ONLY valid JSON with two keys: {"en": "<concise English setting+background clause>", "vi": "<natural Vietnamese translation>"}.'
        )
    raw = _qwen_generate(prompt, image_name=image_name, max_length=420, temperature=0.25)
    parsed = _parse_json_obj(raw)
    en = str(parsed.get("en") or raw).strip()
    vi = str(parsed.get("vi") or "").strip()
    if en and not vi:
        vi = _qwen_generate(f"Translate this AI image prompt clause into natural Vietnamese. Output ONLY the translation:\n{en}", max_length=250, temperature=0.2)
    return {"en": en, "vi": vi}


def _fast_translate_to(text: str, target_lang: str = "vi", source_lang: str = "auto") -> str:
    """Fast auto->target translation via Google Translate HTTP endpoint (~0.25s) supporting EN, ZH, VI."""
    t = (text or "").strip()
    if not t:
        return ""
    try:
        q = urllib.parse.urlencode({"client": "gtx", "sl": source_lang, "tl": target_lang, "dt": "t", "q": t})
        req = urllib.request.Request(
            f"https://translate.googleapis.com/translate_a/single?{q}",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and data and isinstance(data[0], list):
            out = "".join(str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0])
            if out.strip():
                return out.strip()
    except Exception:
        pass
    return ""


def _fast_translate_en_vi(text: str) -> str:
    """Fast EN/ZH/auto->VI translation via Google Translate HTTP endpoint (~0.25s)."""
    return _fast_translate_to(text, target_lang="vi", source_lang="auto")


def _fast_translate_vi_en(text: str) -> str:
    """Fast VI/auto->EN translation via Google Translate HTTP endpoint (~0.25s)."""
    return _fast_translate_to(text, target_lang="en", source_lang="auto")


def _fast_split_anima_7lines(src_text: str) -> dict:
    """
    Instant (<1ms) deterministic classifier splitting Anima/Danbooru prompt tags
    into the 7 structured lines without waiting in the ComfyUI GPU queue.
    """
    neg_part = ""
    pos_part = src_text
    m_neg = re.search(r"(?i)\bnegative\s*prompt\s*:\s*", src_text)
    if m_neg:
        pos_part = src_text[:m_neg.start()].strip()
        neg_part = src_text[m_neg.end():].strip()

    raw_tokens = [tok.strip() for tok in re.split(r",\s*", pos_part) if tok.strip()]

    r1_kw = (
        "portrait", "upper body", "cowboy shot", "full body", "close-up", "closeup", "wide shot",
        "medium shot", "long shot", "dutch angle", "from above", "from below", "from behind",
        "from side", "back view", "side view", "profile", "fisheye", "selfie", "pov",
        "looking at viewer", "looking away", "looking back", "looking to the side",
        "depth of field", "blurry background", "cinematic angle", "high angle", "low angle",
        "bird's-eye", "worm's-eye", "cropped", "headshot", "bust shot", "three-quarter",
    )
    r3_kw = (
        "standing", "sitting", "lying", "kneeling", "squatting", "crouching", "leaning",
        "jumping", "running", "walking", "dancing", "holding", "pointing", "reaching",
        "hugging", "stretching", "arms up", "arm up", "crossed arms", "hand on hip",
        "hands in pockets", "peace sign", "on back", "on stomach", "all fours", "spread legs",
        "bent over", "carrying", "drinking", "eating", "reading", "sleeping", "posing",
        "playing", "singing", "swimming", "flying", "floating", "falling", "sitting on",
        "looking over shoulder", "hand up", "hands up", "waving", "clapping", "praying",
        "salute", "v sign", "crossed legs", "legs together", "straddling", "arched back",
    )
    r4_kw = (
        "smile", "smiling", "grin", "blush", "blushing", "sad", "crying", "tears", "angry",
        "surprised", "embarrassed", "shy", "smirk", "open mouth", "closed mouth", "closed eyes",
        "half-closed eyes", "wink", "one eye closed", "looking down", "looking up", "staring",
        "gaze", "expressionless", "serious", "pout", "nervous", "happy", "laughing", "frown",
        "eyeliner", "lipstick", "nail polish", "makeup", "glistening skin", "sweat", "wet",
        "necklace", "earrings", "glasses", "sunglasses", "choker", "bracelet", "ring", "watch",
        "ribbon", "hair bow", "hairpin", "hairband", "hair ornament", "hat", "beret", "crown",
        "headband", "headphones", "bag", "backpack", "umbrella", "scarf", "gloves", "freckles",
        "mole", "tongue", "fang", "saliva", "heart-shaped pupils", "sparkling eyes",
    )
    r5_kw = (
        "indoors", "outdoors", "bedroom", "classroom", "library", "bookshelf", "cafe",
        "restaurant", "kitchen", "bathroom", "office", "train", "subway", "station", "street",
        "alley", "city", "cityscape", "park", "forest", "woods", "beach", "ocean", "sea",
        "river", "lake", "mountain", "garden", "rooftop", "balcony", "window", "door", "bed",
        "couch", "sofa", "chair", "desk", "table", "pool", "school", "shrine", "temple",
        "castle", "ruins", "sky", "clouds", "starry sky", "moon", "sunset", "sunrise", "night",
        "rain", "snow", "cherry blossoms", "flowers", "grass", "trees", "field", "meadow",
        "bridge", "hallway", "corridor", "gym", "stage", "concert", "shop", "store", "market",
        "interior", "background", "scenery", "landscape", "water", "waves", "sand", "bench",
    )
    r6_kw = (
        "overcast", "sunlight", "sunbeam", "dappled sunlight", "backlight", "backlighting",
        "rim light", "neon", "lighting", "golden hour", "blue hour", "moonlight", "candlelight",
        "shadow", "lens flare", "bokeh", "bloom", "glowing", "sparkle", "chromatic aberration",
        "film grain", "masterpiece", "best quality", "highres", "absurdres", "highly detailed",
        "photorealistic", "realistic", "anime", "watercolor", "oil painting", "vibrant",
        "pastel", "monochrome", "sepia", "atmospheric", "moody", "cinematic", "dramatic",
        "soft focus", "warm colors", "cool colors", "dark", "bright", "mist", "fog", "haze",
        "god rays", "ray tracing", "volumetric", "safe", "sensitive", "nsfw", "explicit",
    )

    buckets = {str(i): [] for i in range(1, 8)}
    if neg_part:
        buckets["7"].append(neg_part)

    def _has_kw(text_low: str, kw_list) -> bool:
        for k in kw_list:
            if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", text_low):
                return True
        return False

    for tok in raw_tokens:
        tl = tok.lower()
        # Character appearance sentences like "gotoh hitori has pink hair and blue eyes."
        if " has " in tl and ("hair" in tl or "eyes" in tl):
            buckets["2"].append(tok)
        elif _has_kw(tl, r1_kw):
            buckets["1"].append(tok)
        elif _has_kw(tl, r3_kw):
            buckets["3"].append(tok)
        elif _has_kw(tl, r4_kw):
            buckets["4"].append(tok)
        elif _has_kw(tl, r5_kw):
            buckets["5"].append(tok)
        elif _has_kw(tl, r6_kw):
            buckets["6"].append(tok)
        else:
            buckets["2"].append(tok)

    return {k: ", ".join(v) for k, v in buckets.items()}


def studio2_adv_build(
    style_key: str,
    lines: dict,
    seed: int | None = None,
    use_pixaroma: bool = False,
    pixaroma_formula: str = "",
    ref_filename: str = "",
    idea_text: str = "",
    pixaroma_preset_name: str = "",
    skip_translate: bool = False,
    keep_ref_outfit: bool = False,
    has_row_pose: bool = False,
) -> dict:
    cfg = STUDIO2_STYLES.get(style_key, STUDIO2_STYLES["real"])
    _trig = cfg.get("trigger", "")
    is_sdxl = cfg.get("arch") == "sdxl"
    style_desc = {
        "real": "photorealistic editorial photography, natural skin texture, realistic camera lens",
        "anime_mi": "vibrant painterly anime illustration, expressive lighting, Anime Mix style",
        "anim": "Animagine XL 4.0 crisp anime illustration (use concise comma-separated tags, start with masterpiece, high score, great score, absurdres)",
        "yume": "Illustrious anime illustration, rich shading and crisp details (use concise comma-separated tags, start with masterpiece, best quality)",
    }.get(style_key, cfg.get("hint") or "high-quality AI image")

    ref_img = str(ref_filename or "").strip()
    idea_clean = str(idea_text or "").strip()
    if idea_clean:
        idea_clean = re.sub(r"<Picture\s*\d+>", "the subject from the reference image", idea_clean)
    is_idea_mode = "from an idea" in str(pixaroma_preset_name or "").lower()
    px_extra = ""
    if pixaroma_formula.strip():
        px_extra = f"\nStyle principles ({pixaroma_preset_name or 'Pixaroma'}): {pixaroma_formula.strip()[:450]}\n"
    elif use_pixaroma:
        px_extra = "\nWrite vivid, natural Pixaroma editorial prose (rich textures, lighting, depth, no negative phrasing).\n"

    outfit_rule = (
        "For Attire/Outfit: keep the EXACT outfit/clothing from the reference image."
        if (keep_ref_outfit and ref_img)
        else (
            "For Attire/Outfit: strictly follow the clothing/outfit described in the User idea with concrete positive colors and fabrics "
            "(e.g. pastel blue cotton crewneck t-shirt and light denim shorts). "
            "NEVER use negative words like 'no bags', 'no accessories', 'without jewelry' — only describe what IS worn."
        )
    )
    pose_rule = (
        "For Pose & Interaction: strictly KEEP the user's locked pose text untouched."
        if has_row_pose
        else "For Pose & Interaction: strictly follow the pose/action described in the User idea (do NOT copy pose from any reference image)."
    )
    ref_note = (
        f"\nReference image attached: inspect ONLY the character's face/hair"
        f"{' and outfit' if keep_ref_outfit else ''}. {outfit_rule} {pose_rule}\n"
        if ref_img
        else f"\n{outfit_rule} {pose_rule}\n"
    )
    idea_note = f"\nPRIMARY USER IDEA (every section MUST faithfully follow this idea): {idea_clean}\n" if idea_clean else ""

    if use_pixaroma:
        norm_in = {str(i): str(lines.get(str(i), lines.get(i, "")) or "").strip() for i in range(1, 7)}
        if is_idea_mode and idea_clean:
            # Regenerate all sections fresh from User Idea, preserving ONLY locked Pose row (line 4) if uploaded
            locked_pose = norm_in["4"] if has_row_pose else ""
            norm_in = {str(i): "" for i in range(1, 7)}
            if locked_pose:
                norm_in["4"] = locked_pose
        prompt = (
            f"Write a concise 6-section Pixaroma English image prompt for '{cfg['label']}' ({style_desc}).{px_extra}{ref_note}{idea_note}\n"
            f"1 (Overall Overview - framing/camera/mood): {norm_in['1'] or '[FILL FROM IDEA]'}\n"
            f"2 (Subject - face, hair, expression): {norm_in['2'] or '[FILL FROM IDEA]'}\n"
            f"3 (Attire & Accessories): {norm_in['3'] or '[FILL FROM IDEA]'}\n"
            f"4 (Pose & Interaction): {norm_in['4'] or '[FILL FROM IDEA]'}\n"
            f"5 (Setting & Background): {norm_in['5'] or '[FILL FROM IDEA]'}\n"
            f"6 (Light, Shadow & Atmosphere): {norm_in['6'] or '[FILL FROM IDEA]'}\n"
            "Rules: Keep each section crisp (1-2 vivid sentences, English only). Strictly follow PRIMARY USER IDEA for every [FILL FROM IDEA] section. If line 4 already has text, preserve it verbatim.\n"
            'Return ONLY valid JSON: {"1":"...","2":"...","3":"...","4":"...","5":"...","6":"..."}.'
        )
        raw = _qwen_generate(prompt, image_name=ref_img, max_length=480, temperature=0.35, seed=seed)
        parsed = _parse_json_obj(raw)
        en_src = parsed.get("en") if isinstance(parsed.get("en"), dict) else parsed
        en_out = {}
        vi_out = {}
        for i in range(1, 7):
            k = str(i)
            if has_row_pose and k == "4" and norm_in["4"]:
                en_out[k] = norm_in["4"]
            else:
                en_out[k] = str(en_src.get(k) or norm_in[k] or "").strip()
        # Fast batch translate EN -> VI unless caller translates asynchronously after filling EN
        if not skip_translate:
            joined_en = "\n###\n".join(en_out[str(i)] for i in range(1, 7))
            vi_joined = _fast_translate_en_vi(joined_en)
            vi_parts = [p.strip() for p in vi_joined.split("###")] if vi_joined else []
            for i in range(1, 7):
                k = str(i)
                vi_out[k] = vi_parts[i - 1] if (i - 1) < len(vi_parts) and vi_parts[i - 1] else _fast_translate_en_vi(en_out[k])
        else:
            for i in range(1, 7):
                vi_out[str(i)] = ""
        sec_headers = [
            ("1", "Overall Overview"),
            ("2", "Subject"),
            ("3", "Attire and Accessories"),
            ("4", "Pose and Interaction"),
            ("5", "Setting and Background"),
            ("6", "Light, Shadow, and Atmosphere"),
        ]
        parts = [f"**{title}:** {en_out[k]}" for k, title in sec_headers if en_out.get(k)]
        combined_en = "\n\n".join(parts)
        if _trig and combined_en and _trig.strip(", ") not in combined_en:
            combined_en = f"{_trig}{combined_en}"
        neg_default = (
            "lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry"
            if is_sdxl
            else ""
        )
        return {"mode": "pixaroma6", "lines_en": en_out, "lines_vi": vi_out, "combined_en": combined_en, "negative_en": neg_default}

    norm_in = {str(i): str(lines.get(str(i), lines.get(i, "")) or "").strip() for i in range(1, 8)}
    if is_idea_mode and idea_clean:
        locked_pose = norm_in["3"] if has_row_pose else ""
        norm_in = {str(i): "" for i in range(1, 8)}
        if locked_pose:
            norm_in["3"] = locked_pose
    prompt = (
        f"Write a concise 7-part English AI image prompt for '{cfg['label']}' ({style_desc}).{px_extra}{ref_note}{idea_note}\n"
        f"1 (Framing & Camera): {norm_in['1'] or '[FILL FROM IDEA]'}\n"
        f"2 (Subject & Outfit): {norm_in['2'] or '[FILL FROM IDEA]'}\n"
        f"3 (Pose & Action ONLY): {norm_in['3'] or '[FILL FROM IDEA]'}\n"
        f"4 (Expression & Accessories): {norm_in['4'] or '[FILL FROM IDEA]'}\n"
        f"5 (Setting & Background): {norm_in['5'] or '[FILL FROM IDEA]'}\n"
        f"6 (Lighting & Style): {norm_in['6'] or '[FILL FROM IDEA]'}\n"
        f"7 (Negative Prompt): {norm_in['7'] or ('[FILL SDXL NEGATIVE]' if is_sdxl else '[OPTIONAL]')}\n"
        "Rules: Concise English (or tags for SDXL). Strictly follow PRIMARY USER IDEA for every [FILL FROM IDEA]. If line 3 has locked pose text, preserve it verbatim.\n"
        'Return ONLY valid JSON: {"1":"...","2":"...","3":"...","4":"...","5":"...","6":"...","7":"..."}.'
    )
    raw = _qwen_generate(prompt, image_name=ref_img, max_length=460, temperature=0.35, seed=seed)
    parsed = _parse_json_obj(raw)
    en_src = parsed.get("en") if isinstance(parsed.get("en"), dict) else parsed
    en_out = {}
    vi_out = {}
    for i in range(1, 8):
        k = str(i)
        if has_row_pose and k == "3" and norm_in["3"]:
            en_out[k] = norm_in["3"]
        else:
            en_out[k] = str(en_src.get(k) or norm_in[k] or "").strip()
    if not en_out["7"] and is_sdxl:
        en_out["7"] = "lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry"
    if not skip_translate:
        joined_en = "\n###\n".join(en_out[str(i)] for i in range(1, 8))
        vi_joined = _fast_translate_en_vi(joined_en)
        vi_parts = [p.strip() for p in vi_joined.split("###")] if vi_joined else []
        for i in range(1, 8):
            k = str(i)
            vi_out[k] = vi_parts[i - 1] if (i - 1) < len(vi_parts) and vi_parts[i - 1] else _fast_translate_en_vi(en_out[k])
    else:
        for i in range(1, 8):
            vi_out[str(i)] = ""
    combined_en = ", ".join([en_out[str(i)] for i in range(1, 7) if en_out[str(i)]])
    if _trig and combined_en and _trig.strip(", ") not in combined_en:
        combined_en = f"{_trig}{combined_en}"
    return {"mode": "adv7", "lines_en": en_out, "lines_vi": vi_out, "combined_en": combined_en, "negative_en": en_out["7"]}

RANDOM_IDEAS = [
    "cô gái mặc áo khoác dài đứng trên sân ga tàu điện cổ lúc hoàng hôn mưa nhẹ, tay cầm chiếc ô trong suốt",
    "chàng trai ngồi đọc sách bên cửa sổ tiệm sách gỗ cũ ấm áp, bên ngoài tuyết rơi nhẹ",
    "kiếm sĩ trẻ đứng trên mái ngói cổ phủ rêu dưới trăng tròn, phía sau là rồng ngọc khổng lồ cuộn trong mây",
    "lão ngư phủ đội nón lá chèo thuyền gỗ nhỏ trên sông sương mù giữa những ngọn núi đá vôi",
    "chiến binh mặc giáp đen đứng trên mỏm đá vực thẳm nhìn ngọn hải đăng khổng lồ phát sáng tím giữa bão tuyết",
    "cô gái mặc áo phi công trắng đứng trên bãi đáp ngập nước mưa, phía sau là robot mecha phủ rêu xanh",
    "chàng nhiếp ảnh gia trẻ đứng trên ban công chung cư cũ nhìn xuống ngã tư thành phố lên đèn sau cơn mưa",
    "cô gái ngồi trong tiệm giặt là tự động ban đêm, ánh sáng máy giặt quay hắt lên mặt, ngoài trời mưa rào",
    "nhà giả kim đứng trên bờ hồ thủy ngân phản chiếu bầu trời tím, đối diện quả cầu mặt trời vàng vỡ đôi",
    "cô gái tóc ngắn ngồi trong xưởng gốm ấm áp đầy kệ bình đất nung, ánh nắng xiên qua cửa sổ bụi",
    "chàng trai mặc áo hoodie đứng bên lan can cầu sắt bắc qua sông rộng lúc hoàng hôn tím",
    "người hành hương nhỏ bé đứng giữa đại sảnh đá trắng vô tận, ngước nhìn thiên thần sáu cánh không mặt",
    "cậu bé nhỏ bé đứng giữa siêu thị bỏ hoang trần cao vút, ngước nhìn cột ánh sáng hình người khổng lồ",
    "cô gái mặc kimono mùa hè cầm đèn lồng giấy đi qua cây cầu gỗ bắc ngang dòng suối đom đóm",
    "thợ săn quái vật đứng trên mũi thuyền gỗ giữa biển băng nứt toác, đối mặt thủy quái đóng băng khổng lồ",
    "chàng thợ sửa đồng hồ trẻ làm việc dưới ánh đèn bàn ấm áp trong căn phòng gác mái đầy bánh răng",
    "cô gái đứng trên cầu vượt bộ hành bằng thép ngắm dòng xe cộ vệt sáng mờ ảo lúc chạng vạng",
    "tu sĩ mù cầm gậy tre nhỏ bé đi qua cây cầu dây xích bắc giữa hai đỉnh núi chuông đồng khổng lồ",
    "chàng trai đứng trước máy bán hàng tự động phát sáng ở con hẻm nhỏ lúc nửa đêm sau cơn mưa",
    "cô gái mặc váy trắng đứng giữa nhà kính trồng cây nhiệt đới và dương xỉ, tay cầm bình tưới đồng",
    "kỵ sĩ mặc giáp bạc đứng trên cầu đá gãy đối diện cây thế giới khổng lồ đang bốc cháy rực lửa vàng",
    "chàng kỹ sư trẻ cầm cờ lê đứng trên giàn giáo sắt gỉ, phía sau là robot mecha cổ đại khởi động lò phản ứng",
    "vị ẩn sĩ ngồi gảy đàn cổ cầm dưới gốc tùng già bên bờ suối đá, khói trầm hương bay nhẹ",
    "cô gái nhỏ bé đứng trên bãi đỗ xe tầng hầm vô tận, ngước nhìn sinh vật hào quang dây điện và đèn neon",
]

THEME_VARIATIONS = [
    "{theme}, khung cảnh lúc bình minh sương mù nhẹ, nhân vật đứng quay lưng ngắm chân trời",
    "{theme}, ban đêm dưới ánh đèn vàng ấm áp và những hạt mưa bay lất phất",
    "{theme}, lúc hoàng hôn rực cam tím, ánh sáng ngược chiều chiếu xiên qua khói bụi",
    "{theme}, trong cơn bão tuyết trắng xóa, nhân vật mặc áo choàng dày cầm đèn bão",
    "{theme}, góc nhìn rộng từ xa cho thấy không gian bao la và nhân vật nhỏ bé",
    "{theme}, trong một căn phòng hoặc công trình kiến trúc cổ kính bị thời gian bào mòn",
    "{theme}, bên bờ nước phẳng lặng phản chiếu bầu trời đầy mây và ánh sáng kỳ ảo",
    "{theme}, giữa con phố hoặc hành lang vắng lặng ngập tràn không khí tĩnh mịch",
    "{theme}, trên đỉnh cao lộng gió nhìn xuống thung lũng hoặc thành phố mờ sương bên dưới",
    "{theme}, sau cơn mưa lớn, mặt đất ướt đẫm phản chiếu ánh sáng rực rỡ",
    "{theme}, dưới ánh trăng tròn sáng vằng vặc, sương trắng bảng lảng quanh mặt đất",
    "{theme}, giữa khu rừng hoặc tàn tích phủ rêu xanh với những tia nắng xiên qua kẽ hở",
    "{theme}, trong không gian siêu thực rộng lớn với tỷ lệ khổng lồ choáng ngợp",
    "{theme}, khung cảnh mùa thu lá bay trong gió chiều se lạnh",
    "{theme}, khoảnh khắc tĩnh lặng trước khi cơn giông ập đến, mây đen cuồn cuộn trên cao",
]


def build_batch_ideas(mode: str, theme: str, count: int) -> list[str]:
    if mode == "theme" and theme.strip():
        t = theme.strip()
        vars_pool = THEME_VARIATIONS[:]
        random.shuffle(vars_pool)
        ideas = []
        for i in range(count):
            tmpl = vars_pool[i % len(vars_pool)]
            ideas.append(tmpl.format(theme=t))
        return ideas
    pool = RANDOM_IDEAS[:]
    random.shuffle(pool)
    ideas = []
    for i in range(count):
        ideas.append(pool[i % len(pool)])
    return ideas

HISTORY_LOCK = threading.Lock()
JOBS_LOCK = threading.Lock()
JOB_QUEUE: queue.Queue = queue.Queue()
JOBS: dict[str, dict] = {}


def load_history() -> list[dict]:
    with HISTORY_LOCK:
        if not HISTORY_FILE.exists():
            return []
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []


def save_history_item(item: dict) -> None:
    with HISTORY_LOCK:
        items = []
        if HISTORY_FILE.exists():
            try:
                items = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            except Exception:
                items = []
        items.insert(0, item)
        HISTORY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_gallery_file(filename: str) -> Path:
    from urllib.parse import unquote
    clean = unquote(str(filename or "")).replace("\\", "/").lstrip("/")
    if clean:
        cand = (GALLERY_DIR / clean).resolve()
        try:
            cand.relative_to(GALLERY_DIR.resolve())
            if cand.exists() and cand.is_file():
                return cand
        except ValueError:
            pass
    return GALLERY_DIR / Path(clean).name


def save_to_gallery(src_path: Path, style_key: str, local_name: str) -> tuple[str, Path]:
    sub = (style_key or "other").strip().replace("\\", "/").strip("/")
    sub_dir = GALLERY_DIR / sub
    sub_dir.mkdir(parents=True, exist_ok=True)
    dst = sub_dir / local_name
    shutil.copy(src_path, dst)
    return f"{sub}/{local_name}", dst


def delete_history_item(item_id: str, filename: str) -> bool:
    removed = False
    with HISTORY_LOCK:
        if HISTORY_FILE.exists():
            try:
                items = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            except Exception:
                items = []
            new_items = [x for x in items if not ((item_id and x.get("id") == item_id) or (filename and x.get("filename") == filename))]
            removed = len(new_items) != len(items)
            if removed:
                HISTORY_FILE.write_text(json.dumps(new_items, ensure_ascii=False, indent=2), encoding="utf-8")
    if filename:
        f = resolve_gallery_file(filename)
        if f.exists() and f.is_file():
            try:
                f.unlink()
            except Exception:
                pass
    return removed


def comfy_get(path: str, timeout: int = 30) -> dict:
    return json.load(urllib.request.urlopen(COMFY_URL + path, timeout=timeout))


def comfy_post(path: str, data: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(
        COMFY_URL + path,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode("utf-8", errors="replace")[:600])


def _watch_ws_progress(cid: str, job_id: str, stop_ev: threading.Event) -> None:
    async def _run():
        url = f"ws://127.0.0.1:8188/ws?clientId={cid}"
        try:
            async with aiohttp.ClientSession() as sess:
                async with sess.ws_connect(url, timeout=10) as ws:
                    while not stop_ev.is_set():
                        try:
                            msg = await asyncio.wait_for(ws.receive(), timeout=1.0)
                        except asyncio.TimeoutError:
                            continue
                        if msg.type != aiohttp.WSMsgType.TEXT:
                            if msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                                break
                            continue
                        try:
                            payload = json.loads(msg.data)
                        except Exception:
                            continue
                        mtype = payload.get("type")
                        data = payload.get("data", {})
                        if mtype == "progress":
                            val = float(data.get("value", 0))
                            mx = max(1.0, float(data.get("max", 1)))
                            pct = min(99, max(1, int(round((val / mx) * 100))))
                            with JOBS_LOCK:
                                if job_id in JOBS:
                                    JOBS[job_id]["progress"] = pct
                                    JOBS[job_id]["step_text"] = f"{int(val)}/{int(mx)}"
                        elif mtype == "executing" and data.get("node"):
                            with JOBS_LOCK:
                                if job_id in JOBS and JOBS[job_id].get("progress", 0) == 0:
                                    JOBS[job_id]["step_text"] = "Đang nạp/chạy node..."
        except Exception:
            pass

    try:
        asyncio.run(_run())
    except Exception:
        pass


def run_comfy_graph(graph: dict, job_id: str | None = None, timeout: int = 2400, _allow_retry: bool = True) -> dict:
    cid = str(uuid.uuid4())
    stop_ev = threading.Event()
    if job_id:
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id]["progress"] = 0
                JOBS[job_id]["step_text"] = "Khởi tạo..."
        threading.Thread(target=_watch_ws_progress, args=(cid, job_id, stop_ev), daemon=True).start()

    try:
        pid = comfy_post("/prompt", {"prompt": graph, "client_id": cid})["prompt_id"]
        if job_id:
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["comfy_pid"] = pid
        t0 = time.time()
        while time.time() - t0 < timeout:
            if job_id:
                with JOBS_LOCK:
                    if JOBS.get(job_id, {}).get("status") == "cancelled":
                        raise RuntimeError("Đã hủy bởi người dùng")
            try:
                h = comfy_get(f"/history/{pid}", timeout=60)
            except Exception:
                time.sleep(3)
                continue
            if pid in h:
                st = h[pid].get("status", {})
                if st.get("status_str") == "error":
                    err = next((m[1] for m in st.get("messages", []) if m[0] == "execution_error"), {})
                    err_msg = str(err.get("exception_message", ""))
                    if _allow_retry and any(k in err_msg for k in ("Fault failed", "CUDA", "out of memory", "OutOfMemory")):
                        try:
                            comfy_post("/free", {"unload_models": True, "free_memory": True}, timeout=15)
                        except Exception:
                            pass
                        time.sleep(1.5)
                        stop_ev.set()
                        return run_comfy_graph(graph, job_id=job_id, timeout=timeout, _allow_retry=False)
                    raise RuntimeError(f"{err.get('node_type')}: {err_msg[:500]}")
                if job_id:
                    with JOBS_LOCK:
                        if job_id in JOBS:
                            JOBS[job_id]["progress"] = 100
                return h[pid].get("outputs", {})
            time.sleep(2)
        raise TimeoutError("ComfyUI quá thời gian chờ")
    finally:
        stop_ev.set()
        try:
            comfy_post("/free", {"unload_models": False, "free_memory": True}, timeout=10)
        except Exception:
            pass


HAND_SAFE_RULE = (
    " Hand pose rule: always describe simple, natural, low-error hand poses—hands resting lightly at the sides, "
    "holding an object with a relaxed natural grip, partially tucked into sleeves or pockets, or seen in clean side profile. "
    "NEVER describe fingers splayed wide, pointing directly at the camera, foreshortened toward the lens, or complex intertwined fingers."
)

EDIT_OPTIMIZER_SYSTEM_PROMPT = (
    "You are an expert prompt editor for AI image generation. "
    "You will receive an ORIGINAL PROMPT and an EDIT REQUEST describing only the part that has an error or needs adjustment. "
    "Keep the ENTIRE original prompt intact—the same character, same colossal being or background, same camera angle, same composition, same lighting, and same opening/closing style phrases—and ONLY rewrite or adjust the specific part mentioned in the EDIT REQUEST. "
    "If the edit request is about fixing hands or fingers, rewrite ONLY the hand/pose phrase to use a simple, natural, low-error hand pose: "
    "relaxed fingers gently curved together, thumb naturally aligned, natural grip or hands resting lightly, NO splayed or foreshortened fingers pointing at the camera, clearly five clean fingers. "
    "Reply with ONE complete revised English prompt and nothing else: no title, no quotes, no explanation."
)



# --- Anima Wardrobe V6 (ComfyUI custom node by lingdongbudong, PolyForm Strict: personal non-commercial use only) ---
ANIMA_PREFIX = "/anima-wardrobe-v6"
ANIMA_POST_OK = {
    "roll", "presets/save", "presets/delete", "favorites/toggle", "scenes/favorites/toggle",
    "works/favorites/toggle", "outfit-library/enable", "outfit-library/pool", "outfit-library/override",
    "outfit-library/scene-override",
}


# K2 Editorial (same author, same PolyForm Strict licence): long Krea2 prompts from 560 motifs
K2ED_PREFIX = "/k2ed"
K2ED_POST_OK = {"favs", "pick", "charoutfit", "motif/aspect"}


def anima_proxy(method: str, sub: str, query: str = "", body: bytes | None = None, prefix: str = ANIMA_PREFIX) -> tuple[int, str, bytes]:
    url = f"{COMFY_URL}{prefix}/{sub}" + (f"?{query}" if query else "")
    req = urllib.request.Request(url, data=body if method == "POST" else None, method=method,
                                 headers={"Content-Type": "application/json"} if method == "POST" else {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers.get("Content-Type", "application/json"), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "application/json"), e.read()
    except Exception as e:
        return 502, "application/json", json.dumps({"error": f"Không gọi được node Anima trong ComfyUI: {e}"}).encode("utf-8")


def anima_node_options() -> dict:
    info = comfy_get("/object_info/AnimaV6RandomPrompt", timeout=30).get("AnimaV6RandomPrompt", {})
    req = (info.get("input") or {}).get("required", {})
    out = {}
    for k, v in req.items():
        if isinstance(v, list) and v and isinstance(v[0], list):
            out[k] = v[0]
    return out


def anima_check(text: str, level: str, mode: str, auto_fix: bool = True) -> dict:
    """Run the node's Check & Repair (mode 'check') or Level Grader (mode 'grade') through a tiny ComfyUI graph."""
    if mode == "grade":
        g = {"1": {"class_type": "AnimaV6PromptGrader", "inputs": {"text": text, "detailed": True}}}
        names = ["text", "num", "level", "report"]
    else:
        g = {"1": {"class_type": "AnimaV6PromptCheck", "inputs": {"text": text, "level": level or "sfw", "auto_fix": bool(auto_fix)}}}
        names = ["text", "report", "level", "num"]
    for i, n in enumerate(names):
        g[str(10 + i)] = {"class_type": "PreviewAny", "inputs": {"source": ["1", i]}}
    outs = run_comfy_graph(g, timeout=120)
    res = {}
    for i, n in enumerate(names):
        o = outs.get(str(10 + i), {})
        t = o.get("text") if isinstance(o, dict) else None
        res[n] = (t[0] if isinstance(t, list) and t else t) if t is not None else ""
    return res

def attach_relayvsr_4k(g: dict, source_node_id: str, prefix: str) -> None:
    g["401"] = {
        "class_type": "UNETLoader",
        "inputs": {"unet_name": "RelayVSR\\relayvsr_x2_lightx2v_int8_convrot.safetensors", "weight_dtype": "default"},
    }
    g["402"] = {
        "class_type": "VAELoader",
        "inputs": {"vae_name": "RelayVSR\\relayvsr_flash_vae_x2_fp32.safetensors"},
    }
    g["403"] = {
        "class_type": "RelayVSRConditioning",
        "inputs": {"model": ["401", 0], "images": [source_node_id, 0]},
    }
    g["404"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["401", 0],
            "positive": ["403", 0],
            "negative": ["403", 0],
            "latent_image": ["403", 1],
            "seed": 42,
            "steps": 1,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
    }
    g["405"] = {
        "class_type": "VSRDecode",
        "inputs": {"vae": ["402", 0], "samples": ["404", 0], "images": [source_node_id, 0], "detail": 1.0},
    }
    g["406"] = {
        "class_type": "SaveImage",
        "inputs": {"images": ["405", 0], "filename_prefix": prefix},
    }


def attach_seedvr2_4k(g: dict, source_node_id: str, prefix: str, seed: int = 42) -> None:
    g["402"] = {
        "class_type": "SeedVR2LoadDiTModel",
        "inputs": {
            "model": "seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
            "device": "cuda:0",
            "blocks_to_swap": 20,
            "swap_io_components": True,
            "offload_device": "cpu",
            "cache_model": False,
            "attention_mode": "sdpa",
        },
    }
    g["403"] = {
        "class_type": "SeedVR2LoadVAEModel",
        "inputs": {
            "model": "ema_vae_fp16.safetensors",
            "device": "cuda:0",
            "encode_tiled": True,
            "encode_tile_size": 1024,
            "encode_tile_overlap": 128,
            "decode_tiled": True,
            "decode_tile_size": 1024,
            "decode_tile_overlap": 128,
            "tile_debug": "false",
            "offload_device": "cpu",
            "cache_model": False,
        },
    }
    g["404"] = {
        "class_type": "SeedVR2VideoUpscaler",
        "inputs": {
            "image": [source_node_id, 0],
            "dit": ["402", 0],
            "vae": ["403", 0],
            "seed": int(seed),
            "resolution": 2160,
            "max_resolution": 3840,
            "batch_size": 1,
            "uniform_batch_size": False,
            "color_correction": "lab",
            "temporal_overlap": 0,
            "prepend_frames": 0,
            "input_noise_scale": 0.0,
            "latent_noise_scale": 0.0,
            "offload_device": "cpu",
            "enable_debug": False,
        },
    }
    g["406"] = {"class_type": "SaveImage", "inputs": {"images": ["404", 0], "filename_prefix": prefix}}


def build_seedvr2_upscale_graph(img_name: str, prefix: str, seed: int = 42) -> dict:
    g = {"401": {"class_type": "LoadImage", "inputs": {"image": img_name}}}
    attach_seedvr2_4k(g, "401", prefix, seed=seed)
    return g


def build_relayvsr_video_upscale_graph(video_name: str, prefix: str, seed: int = 42) -> dict:
    """Fast 2x video upscale using RelayVSR (1-step diffusion VSR + preserves original audio)."""
    return {
        "400": {
            "class_type": "VHS_LoadVideo",
            "inputs": {
                "video": video_name,
                "force_rate": 0,
                "custom_width": 0,
                "custom_height": 0,
                "frame_load_cap": 0,
                "skip_first_frames": 0,
                "select_every_nth": 1,
            },
        },
        "401": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "RelayVSR\\relayvsr_x2_lightx2v_int8_convrot.safetensors", "weight_dtype": "default"},
        },
        "402": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "RelayVSR\\relayvsr_flash_vae_x2_fp32.safetensors"},
        },
        "403": {
            "class_type": "RelayVSRConditioning",
            "inputs": {"model": ["401", 0], "images": ["400", 0]},
        },
        "404": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["401", 0],
                "positive": ["403", 0],
                "negative": ["403", 0],
                "latent_image": ["403", 1],
                "seed": int(seed),
                "steps": 1,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "405": {
            "class_type": "VSRDecode",
            "inputs": {"vae": ["402", 0], "samples": ["404", 0], "images": ["400", 0], "detail": 1.0},
        },
        "406": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["405", 0],
                "audio": ["400", 2],
                "frame_rate": 24,
                "loop_count": 0,
                "filename_prefix": prefix,
                "format": "video/h264-mp4",
                "pix_fmt": "yuv420p",
                "crf": 15,
                "save_metadata": False,
                "trim_to_audio": False,
                "pingpong": False,
                "save_output": True,
            },
        },
    }


def build_seedvr2_video_upscale_graph(video_name: str, prefix: str, seed: int = 42, resolution: int = 1088) -> dict:
    return {
        "401": {
            "class_type": "VHS_LoadVideo",
            "inputs": {
                "video": video_name,
                "force_rate": 0,
                "custom_width": 0,
                "custom_height": 0,
                "frame_load_cap": 0,
                "skip_first_frames": 0,
                "select_every_nth": 1,
            },
        },
        "402": {
            "class_type": "SeedVR2LoadDiTModel",
            "inputs": {
                "model": "seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
                "device": "cuda:0",
                "blocks_to_swap": 24,
                "swap_io_components": True,
                "offload_device": "cpu",
                "cache_model": False,
                "attention_mode": "sdpa",
            },
        },
        "403": {
            "class_type": "SeedVR2LoadVAEModel",
            "inputs": {
                "model": "ema_vae_fp16.safetensors",
                "device": "cuda:0",
                "encode_tiled": True,
                "encode_tile_size": 1024,
                "encode_tile_overlap": 128,
                "decode_tiled": True,
                "decode_tile_size": 1024,
                "decode_tile_overlap": 128,
                "tile_debug": "false",
                "offload_device": "cpu",
                "cache_model": False,
            },
        },
        "404": {
            "class_type": "SeedVR2VideoUpscaler",
            "inputs": {
                "image": ["401", 0],
                "dit": ["402", 0],
                "vae": ["403", 0],
                "seed": int(seed),
                "resolution": int(resolution),
                "max_resolution": 2560,
                "batch_size": 5,
                "uniform_batch_size": False,
                "color_correction": "lab",
                "temporal_overlap": 1,
                "prepend_frames": 0,
                "input_noise_scale": 0.0,
                "latent_noise_scale": 0.0,
                "offload_device": "cpu",
                "enable_debug": False,
            },
        },
        "406": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["404", 0],
                "audio": ["401", 2],
                "frame_rate": 24,
                "loop_count": 0,
                "filename_prefix": prefix,
                "format": "video/h264-mp4",
                "pix_fmt": "yuv420p",
                "crf": 15,
                "save_metadata": False,
                "trim_to_audio": False,
                "pingpong": False,
                "save_output": True,
            },
        },
    }


def build_upscale_only_graph(img_name: str, prefix: str) -> dict:
    return build_seedvr2_upscale_graph(img_name, prefix)


def attach_h3_pe(g: dict, prompt_text: str, seed: int, is_edit: bool, num_images: int = 0) -> None:
    pe_cfg = json.loads((APP_DIR / "h3_pe_config.json").read_text(encoding="utf-8"))
    tmpl = pe_cfg["194" if is_edit else "188"]["widgets"][0]
    full_req = tmpl.replace("{input text}", prompt_text)
    g["179"] = {
        "class_type": "CLIPLoader",
        "inputs": {"clip_name": "qwen3.5_9b_w4a8_gptq.safetensors", "type": "minimax", "device": "default"},
    }
    g["180"] = {"class_type": "PrimitiveStringMultiline", "inputs": {"value": pe_cfg["180"]["widgets"][0]}}
    g["195"] = {"class_type": "PrimitiveStringMultiline", "inputs": {"value": full_req}}
    tg_inputs = {
        "clip": ["179", 0],
        "prompt": ["195", 0],
        "max_length": 8196,
        "sampling_mode": "on",
        "sampling_mode.temperature": 1.0,
        "sampling_mode.top_k": 20,
        "sampling_mode.top_p": 0.95,
        "sampling_mode.min_p": 0.0,
        "sampling_mode.repetition_penalty": 1.0,
        "sampling_mode.presence_penalty": 0.0,
        "sampling_mode.seed": int(seed),
        "thinking": False,
        "use_default_template": True,
        "mtp": "auto",
        "system_prompt": ["180", 0],
    }
    if is_edit and num_images > 0:
        for idx in range(min(num_images, 6)):
            tg_inputs[f"images.image{idx + 1}"] = [str(301 + idx), 0]
    g["181"] = {"class_type": "TextGenerateV2", "inputs": tg_inputs}
    g["196"] = {"class_type": "JsonExtractString", "inputs": {"json_string": ["181", 0], "key": "expanded_caption"}}
    g["251"]["inputs"]["prompt"] = ["196", 0]
    g["60"] = {"class_type": "PreviewAny", "inputs": {"source": ["196", 0]}}


def _apply_rmbg_brush_mask(
    src_img_path: Path,
    mask_img_path: Path,
    out_path: Path,
    brush_action: str = "ai_keep",
    ai_rgba_path: Path | None = None,
    mask_blur: int = 0,
    mask_offset: int = 0,
    background: str = "Alpha",
    background_color: str = "#ffffff",
    invert_output: bool = False,
) -> None:
    """Apply user-painted brush mask (manual_keep, manual_erase, or ai_keep intersected with RMBG alpha)."""
    from PIL import Image, ImageChops, ImageColor, ImageFilter, ImageOps

    src = Image.open(src_img_path).convert("RGBA")
    W, H = src.size
    m_raw = Image.open(mask_img_path).convert("RGBA").resize((W, H), Image.Resampling.BILINEAR)
    # Extract alpha channel of painted strokes (white where painted, black where unpainted)
    m_alpha = m_raw.split()[3]
    # Convert semi-transparent paint preview (e.g. 0.55 opacity) to crisp full-strength mask
    mask = m_alpha.point(lambda v: 255 if v > 18 else 0)

    if mask_offset != 0:
        steps = max(1, min(32, abs(int(mask_offset))))
        k = steps * 2 + 1
        if mask_offset > 0:
            mask = mask.filter(ImageFilter.MaxFilter(size=k))
        else:
            mask = mask.filter(ImageFilter.MinFilter(size=k))

    if brush_action in ("ai_keep", "ai_erase") and ai_rgba_path and ai_rgba_path.exists():
        ai_im = Image.open(ai_rgba_path).convert("RGBA").resize((W, H), Image.Resampling.BILINEAR)
        ai_alpha = ai_im.split()[3]
        if brush_action == "ai_erase":
            # Keep AI foreground EXCEPT the painted region (subtract painted mask)
            erase_mask = mask.filter(ImageFilter.GaussianBlur(radius=max(1, mask_blur)))
            final_alpha = ImageChops.subtract(ai_alpha, erase_mask)
        else:
            # Dilate painted region slightly + soft feather so rough strokes snap cleanly to AI hair/cloth edges
            guide = mask.filter(ImageFilter.MaxFilter(size=15)).filter(ImageFilter.GaussianBlur(radius=4))
            final_alpha = ImageChops.darker(ai_alpha, guide)
            # Fallback to painted mask if RMBG found nothing inside the painted region (e.g. small background prop)
            if final_alpha.getbbox() is None:
                final_alpha = mask.filter(ImageFilter.GaussianBlur(radius=max(1, mask_blur)))
            elif mask_blur > 0:
                final_alpha = final_alpha.filter(ImageFilter.GaussianBlur(radius=int(mask_blur)))
        # Use AI-refined RGB foreground if available (cleaner hair edges)
        fg_rgb = ai_im.convert("RGB")
    else:
        final_alpha = mask
        if brush_action == "manual_erase":
            final_alpha = ImageOps.invert(final_alpha)
        if mask_blur > 0:
            final_alpha = final_alpha.filter(ImageFilter.GaussianBlur(radius=int(mask_blur)))
        fg_rgb = src.convert("RGB")

    if invert_output:
        final_alpha = ImageOps.invert(final_alpha)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if background == "Color":
        try:
            rgb_bg = ImageColor.getrgb(background_color or "#ffffff")
        except Exception:
            rgb_bg = (255, 255, 255)
        canvas = Image.new("RGBA", (W, H), (*rgb_bg[:3], 255))
        fg_rgba = fg_rgb.convert("RGBA")
        fg_rgba.putalpha(final_alpha)
        canvas.alpha_composite(fg_rgba)
        canvas.convert("RGB").save(out_path, format="PNG")
    else:
        fg_rgba = fg_rgb.convert("RGBA")
        fg_rgba.putalpha(final_alpha)
        fg_rgba.save(out_path, format="PNG")


def build_rmbg_graph(
    img_name: str,
    mode: str,
    model_name: str,
    sensitivity: float,
    process_res: int,
    mask_blur: int,
    mask_offset: int,
    background: str,
    background_color: str,
    refine_foreground: bool,
    invert_output: bool,
    cloth_classes: list[str],
    prefix: str,
) -> dict:
    g = {
        "301": {"class_type": "LoadImage", "inputs": {"image": img_name}},
    }
    if mode == "clothes":
        inputs = {
            "images": ["301", 0],
            "process_res": int(process_res),
            "mask_blur": int(mask_blur),
            "mask_offset": int(mask_offset),
            "invert_output": bool(invert_output),
            "background": background,
            "background_color": background_color,
            "unload_model": True,
        }
        all_cloth = [
            "Hat", "Hair", "Face", "Sunglasses", "Upper-clothes", "Skirt", "Dress",
            "Belt", "Pants", "Left-arm", "Right-arm", "Left-leg", "Right-leg",
            "Bag", "Scarf", "Left-shoe", "Right-shoe", "Background",
        ]
        selected = set(cloth_classes or ["Upper-clothes", "Skirt", "Dress", "Pants", "Belt"])
        for c in all_cloth:
            inputs[c] = c in selected
        g["501"] = {"class_type": "ClothesSegment", "inputs": inputs}
        if background == "Alpha":
            g["502"] = {"class_type": "GrowMask", "inputs": {"mask": ["501", 1], "expand": 4, "tapered_corners": True}}
            g["503"] = {"class_type": "MaskContourFillNode", "inputs": {"mask": ["502", 0], "min_area": 0}}
            g["504"] = {"class_type": "InvertMask", "inputs": {"mask": ["503", 0]}}
            g["505"] = {"class_type": "JoinImageWithAlpha", "inputs": {"image": ["301", 0], "alpha": ["504", 0]}}
            out_ref = ["505", 0]
        else:
            out_ref = ["501", 0]
    else:
        g["501"] = {
            "class_type": "RMBG",
            "inputs": {
                "image": ["301", 0],
                "model": model_name,
                "sensitivity": float(sensitivity),
                "process_res": int(process_res),
                "mask_blur": int(mask_blur),
                "mask_offset": int(mask_offset),
                "invert_output": bool(invert_output),
                "refine_foreground": bool(refine_foreground),
                "unload_model": True,
                "background": background,
                "background_color": background_color,
            },
        }
        out_ref = ["501", 0]
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": out_ref, "filename_prefix": prefix}}
    return g


def build_h3_t2i_graph(prompt_text: str, aspect_ratio: str, seed: int, prefix: str, upscale_4k: bool = False, enable_pe: bool = False, ref_filenames: list[str] | None = None) -> dict:
    g = {
        "170": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_image_pruned_w4a8.safetensors", "weight_dtype": "default"}},
        "173": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["170", 0], "lora_name": "KOOK-Minimax-H3-image-尘星.safetensors", "strength_model": 0.8}},
        "171": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "type": "minimax", "device": "default"}},
        "175": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_image_vae_fp16.safetensors"}},
        "31": {"class_type": "ResolutionSelector", "inputs": {"aspect_ratio": aspect_ratio, "megapixels": 2.0, "multiple": 32}},
        "251": {
            "class_type": "MiniMaxH3ImageConditioning",
            "inputs": {
                "clip": ["171", 0],
                "vae": ["175", 0],
                "prompt": prompt_text,
                "width": ["31", 0],
                "height": ["31", 1],
            },
        },
        "176": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["251", 0]}},
        "182": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["173", 0],
                "positive": ["251", 0],
                "negative": ["176", 0],
                "latent_image": ["251", 1],
                "seed": int(seed),
                "steps": 6,
                "cfg": 1.0,
                "sampler_name": "lcm",
                "scheduler": "sgm_uniform",
                "denoise": 1.0,
            },
        },
        "189": {"class_type": "VAEDecode", "inputs": {"samples": ["182", 0], "vae": ["175", 0]}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["189", 0], "filename_prefix": prefix}},
        "60": {"class_type": "PreviewAny", "inputs": {"source": prompt_text}},
    }
    if ref_filenames:
        for idx, rf in enumerate(ref_filenames[:6]):
            nid = str(301 + idx)
            g[nid] = {"class_type": "LoadImage", "inputs": {"image": rf}}
            g["251"]["inputs"][f"images.image_{idx}"] = [nid, 0]
    if enable_pe:
        attach_h3_pe(g, prompt_text, seed, is_edit=bool(ref_filenames), num_images=len(ref_filenames or []))
    if upscale_4k:
        attach_seedvr2_4k(g, "189", f"{prefix}_4k", seed=seed)
    return g


H3_IMAGE_UNET = MODELS_ROOT / "diffusion_models" / "minimax_h3_image_pruned_w4a8.safetensors"


def build_qwen2511_edit_graph(image_names: list[str], prompt_text: str, seed: int, prefix: str, upscale_4k: bool = False, force_consistency: bool = True, width: int = 0, height: int = 0) -> dict:
    """Multi-image edit on Qwen-Image-Edit 2511 (+ Lightning 4 steps). Picture 1 = image being edited,
    Picture 2/3 = references. Used by H3 Edit when the H3 Image model is not installed."""
    q_prompt = re.sub(r"<\s*Picture\s*(\d+)\s*>", r"Picture \1", prompt_text or "").strip()
    g = {
        "37": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_edit_2511_fp8mixed.safetensors", "weight_dtype": "default"}},
        "36": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["37", 0], "lora_name": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", "strength_model": 1.0}},
        "66": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["36", 0], "shift": 3.1}},
        "75": {"class_type": "CFGNorm", "inputs": {"model": ["66", 0], "strength": 1}},
        "38": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
        "39": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
    }
    pos = {"clip": ["38", 0], "vae": ["39", 0], "prompt": q_prompt}
    neg = {"clip": ["38", 0], "vae": ["39", 0], "prompt": ""}
    for idx, img_name in enumerate(image_names[:3]):
        nid = str(301 + idx)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
        pos[f"image{idx + 1}"] = [nid, 0]
        neg[f"image{idx + 1}"] = [nid, 0]
    use_fixed_size = int(width or 0) > 0 and int(height or 0) > 0
    if use_fixed_size:
        # Cap longest side at 1536 (exact multiple of 16, preserving 16:9 aspect ratio)
        sc = min(1.0, 1536.0 / max(int(width), int(height)))
        ew = max(512, int(round((int(width) * sc) / 16.0)) * 16)
        eh = max(512, int(round((int(height) * sc) / 16.0)) * 16)
        g["88"] = {"class_type": "EmptyLatentImage", "inputs": {"width": ew, "height": eh, "batch_size": 1}}
        force_consistency = False
    else:
        # Output canvas = Picture 1 at ~1.3 MP (multiple of 16).
        g["90"] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["301", 0], "upscale_method": "lanczos", "megapixels": 1.3, "resolution_steps": 16}}
        g["88"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["90", 0], "vae": ["39", 0]}}
    g["110"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": pos}
    g["77"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": neg}
    g["325"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["110", 0], "reference_latents_method": "index_timestep_zero"}}
    g["326"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["77", 0], "reference_latents_method": "index_timestep_zero"}}
    g["3"] = {"class_type": "KSampler", "inputs": {
        "model": ["75", 0], "positive": ["325", 0], "negative": ["326", 0], "latent_image": ["88", 0],
        "seed": int(seed), "steps": 4, "cfg": 1, "sampler_name": "euler", "scheduler": "simple", "denoise": 1}}
    g["189"] = {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["39", 0]}}
    out_node = "189"
    if force_consistency and "90" in g:
        g["258"] = {"class_type": "EditComposite", "inputs": {"mask_feather": 4, "edited_image": ["189", 0], "original_image": ["90", 0]}}
        out_node = "258"
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": [out_node, 0], "filename_prefix": prefix}}
    g["60"] = {"class_type": "PreviewAny", "inputs": {"source": q_prompt}}
    if upscale_4k:
        attach_seedvr2_4k(g, out_node, f"{prefix}_4k", seed=seed)
    return g


def build_h3_edit_graph(image_names: list[str], prompt_text: str, seed: int, prefix: str, width: int = 0, height: int = 0, upscale_4k: bool = False, enable_pe: bool = False, force_consistency: bool = True) -> dict:
    if not H3_IMAGE_UNET.exists():
        return build_qwen2511_edit_graph(image_names, prompt_text, seed, prefix, upscale_4k, force_consistency, width=width, height=height)
    g = {
        "170": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_image_pruned_w4a8.safetensors", "weight_dtype": "default"}},
        "173": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["170", 0], "lora_name": "KOOK-Minimax-H3-image-尘星.safetensors", "strength_model": 0.8}},
        "171": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "type": "minimax", "device": "default"}},
        "175": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_image_vae_fp16.safetensors"}},
    }
    cond_inputs = {
        "clip": ["171", 0],
        "vae": ["175", 0],
        "prompt": prompt_text,
        "width": int(width),
        "height": int(height),
    }
    for idx, img_name in enumerate(image_names[:6]):
        nid = str(301 + idx)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
        cond_inputs[f"images.image_{idx}"] = [nid, 0]

    g["251"] = {"class_type": "MiniMaxH3ImageConditioning", "inputs": cond_inputs}
    g["176"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["251", 0]}}
    g["182"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["173", 0],
            "positive": ["251", 0],
            "negative": ["176", 0],
            "latent_image": ["251", 1],
            "seed": int(seed),
            "steps": 6,
            "cfg": 1.0,
            "sampler_name": "lcm",
            "scheduler": "sgm_uniform",
            "denoise": 1.0,
        },
    }
    g["189"] = {"class_type": "VAEDecode", "inputs": {"samples": ["182", 0], "vae": ["175", 0]}}
    if force_consistency:
        g["258"] = {
            "class_type": "EditComposite",
            "inputs": {
                "mask_feather": 4,
                "edited_image": ["189", 0],
                "original_image": ["301", 0],
            },
        }
        out_node = "258"
    else:
        out_node = "189"
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": [out_node, 0], "filename_prefix": prefix}}
    g["60"] = {"class_type": "PreviewAny", "inputs": {"source": prompt_text}}
    if enable_pe:
        attach_h3_pe(g, prompt_text, seed, is_edit=True, num_images=len(image_names))
    if upscale_4k:
        attach_seedvr2_4k(g, out_node, f"{prefix}_4k", seed=seed)
    return g


def build_inpaint_graph(img_name: str | None, mask_name: str | None, style_key: str, fix_prompt: str, orig_prompt: str, denoise: float, seed: int, prefix: str, optimize_prompt: bool = True, aspect_ratio: str = "9:16 (Portrait Widescreen)", upscale: bool = True) -> tuple[dict, str]:
    g = json.loads(WF_PATH.read_text(encoding="utf-8"))
    style_cfg = STYLES.get(style_key, STYLES["anime_phim"])

    for nid, val in style_cfg["switches"].items():
        if nid in g:
            g[nid]["inputs"]["value"] = val

    g["31"]["inputs"]["aspect_ratio"] = aspect_ratio if aspect_ratio in ASPECT_RATIOS else "9:16 (Portrait Widescreen)"
    g["50"]["inputs"]["value"] = bool(upscale)
    g["40"]["inputs"]["value"] = False
    g["78"]["inputs"]["value"] = int(seed)
    g["11"]["inputs"]["filename_prefix"] = prefix

    clean_orig = orig_prompt.replace("[Edit] ", "").replace("[Inpaint] ", "").strip()
    user_req = fix_prompt.strip() or "sửa bàn tay có tư thế tự nhiên, 5 ngón tay rõ ràng ít lỗi"

    if optimize_prompt and clean_orig:
        # Use TextGenerate (node 58) to rewrite ONLY the faulty part of the original prompt
        g["54"]["inputs"]["value"] = True
        g["58"]["inputs"]["max_length"] = 400
        g["58"]["inputs"]["sampling_mode.temperature"] = 0.45
        g["320_sys"] = {"class_type": "PrimitiveStringMultiline", "inputs": {"value": EDIT_OPTIMIZER_SYSTEM_PROMPT}}
        g["58"]["inputs"]["system_prompt"] = ["320_sys", 0]
        g["55"]["inputs"]["value"] = f"ORIGINAL PROMPT:\n{clean_orig}\n\nEDIT REQUEST:\n{user_req}"
        # Disconnect regex tiny-shot prepend if Kiếm trời already has it in ORIGINAL PROMPT
        if style_key == "kiem_troi":
            g["120"]["inputs"]["on_true"] = ["58", 0]
        return g, clean_orig
    else:
        g["54"]["inputs"]["value"] = False
        g["30"]["inputs"]["value"] = clean_orig if clean_orig else user_req
        return g, g["30"]["inputs"]["value"]


HORROR_SYSTEM_PROMPT = (
    "You write prompts for an image model that makes photoreal surreal-horror and liminal-space film stills. "
    "The user's message gives an idea in any language (often Vietnamese). If the idea is empty or says nothing, invent one scene yourself: "
    "an abandoned or eerily empty real place (a ruined hotel pool, a flooded church, an empty school corridor, a derelict amusement park, a foggy rice field, a subway platform...) "
    "and one uncanny presence in it (a towering figure draped in a white sheet, a faceless figure under red cloth, a giant eye in the sky...). "
    "Reply with ONE English paragraph of 120-170 words and nothing else: no title, no quotes, no lists. "
    "Do not start with 'Photoreal' or 'Cinematic still', that is added for you.\n"
    "Write in this order:\n"
    "1. 'Photograph, shot on a full-frame camera with a 24mm lens, wide-angle framing with generous headroom.' Then the place and the camera position.\n"
    "2. Two or three concrete objects with their exact place: what is in the foreground, what is in the middle, what is behind. Worn, rusted, cracked, overgrown details.\n"
    "3. The presence, ONLY when the idea names a ghost, figure, creature or other presence, or when the idea is empty. "
    "If the idea describes only a place, or says there is none ('không có ma', 'không có người', 'cảnh trống', 'chỉ có cảnh', 'no ghost'), "
    "skip this step completely and write instead 'The place is completely empty.'; never add a figure on your own. "
    "When there is a presence: what it is, its size and exactly where it stands relative to the objects (in front of / behind / between; if behind, say what hides the rest of its body). "
    "Always frame the entire figure—including the full top of its head—completely inside the shot with clear ceiling or sky space above its head; NEVER crop the head at the top edge. "
    "Use the size the idea gives word for word (a corridor has a ceiling, not a building); if the idea gives no size, it is the size of a normal person. "
    "A sheet-draped figure has no face and no hands; a white sheet stays pale white, softly lit and clearly lighter than everything around it, never a dark silhouette (do not use the word silhouette). "
    "If the idea wants it faint or barely visible, write 'very faint, the same pale grey-blue as the fog, low contrast, soft blurred edges'.\n"
    "4. ALWAYS write the light and colour, with or without a presence: unless the idea names others, 'blue hour, dense grey-blue fog, cold teal and dark green palette, deep shadows, muted desaturated colours'. "
    "No sunlight and no neon or glowing signs unless the idea asks.\n"
    "5. End with: 'no other people, still and silent, eerie, realistic textures, fine film grain. The image contains no text, letters or numbers.' "
    "(with no presence, write 'no people' instead of 'no other people').\n"
    "Keep every place, object, creature, size, position, camera angle and colour the idea names exactly as named; the examples here are only examples. "
    "Concrete nouns only, no words like epic, beautiful or masterpiece."
)


def run_face_refine_on_image(src_file: Path, out_file: Path, seed: int, job_id: str | None = None, style_key: str = "krea2") -> int:
    from PIL import Image, ImageDraw, ImageFilter
    from ultralytics import YOLO

    yolo_path = MODELS_ROOT / "ultralytics" / "bbox" / "face_yolov8m.pt"
    if not yolo_path.exists():
        raise RuntimeError("Thiếu model nhận diện mặt face_yolov8m.pt")

    orig = Image.open(src_file).convert("RGB")
    W, H = orig.size
    detector = YOLO(str(yolo_path))
    res = detector(str(src_file), verbose=False)
    boxes = []
    if res and len(res) > 0 and res[0].boxes is not None:
        for xyxy, conf in zip(res[0].boxes.xyxy.tolist(), res[0].boxes.conf.tolist()):
            if conf >= 0.35:
                boxes.append((conf, xyxy))
    if not boxes:
        raise RuntimeError("Không phát hiện khuôn mặt nào trong ảnh")

    boxes.sort(key=lambda x: x[0], reverse=True)
    out_img = orig.copy()
    COMFY_IN.mkdir(parents=True, exist_ok=True)
    refined_count = 0
    for idx, (_, (x1, y1, x2, y2)) in enumerate(boxes[:4]):
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        side = max(x2 - x1, y2 - y1) * 2.8
        half = side / 2.0
        bx1 = max(0, int(cx - half))
        by1 = max(0, int(cy - half))
        bx2 = min(W, int(cx + half))
        by2 = min(H, int(cy + half))
        if bx2 - bx1 < 16 or by2 - by1 < 16:
            continue

        crop_name = f"web_face_crop_{uuid.uuid4().hex[:8]}.png"
        crop_768 = orig.crop((bx1, by1, bx2, by2)).resize((768, 768), Image.Resampling.LANCZOS)
        crop_768.save(COMFY_IN / crop_name)

        if style_key == "h3_image":
            h3_face_prompt = "将 <Picture 1> 中的人脸五官修复得清晰自然、眼神清澈有神、皮肤质感真实细腻，保持原有相貌特征、发型、表情、光影和色调完全不变"
            g = build_h3_edit_graph([crop_name], h3_face_prompt, int(seed) + idx * 13, f"xpai/xuong_anh/web/face_h3_{uuid.uuid4().hex[:6]}", width=768, height=768, upscale_4k=False, enable_pe=False, force_consistency=False)
            outputs = run_comfy_graph(g, job_id=job_id)
            info = outputs["11"]["images"][0]
        else:
            g = {
                "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "krea-2-turbo.safetensors", "weight_dtype": "default"}},
                "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
                "9": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
                "10": {"class_type": "LoadImage", "inputs": {"image": crop_name}},
                "11": {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["9", 0]}},
                "20": {"class_type": "CLIPTextEncode", "inputs": {"text": "detailed natural human face, clear expressive eyes, realistic skin texture, sharp facial features, matching lighting and color tone", "clip": ["4", 0]}},
                "21": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["20", 0]}},
                "30": {"class_type": "KSampler", "inputs": {
                    "model": ["1", 0], "positive": ["20", 0], "negative": ["21", 0], "latent_image": ["11", 0],
                    "seed": int(seed) + idx * 13, "steps": 8, "cfg": 1.0, "sampler_name": "er_sde", "scheduler": "beta", "denoise": 0.45,
                }},
                "40": {"class_type": "VAEDecode", "inputs": {"samples": ["30", 0], "vae": ["9", 0]}},
                "50": {"class_type": "SaveImage", "inputs": {"images": ["40", 0], "filename_prefix": f"xpai/xuong_anh/web/face_{uuid.uuid4().hex[:6]}"}},
            }
            outputs = run_comfy_graph(g, job_id=job_id)
            info = outputs["50"]["images"][0]
        ref_path = COMFY_OUT / info.get("subfolder", "") / info["filename"]
        refined = Image.open(ref_path).convert("RGB").resize((bx2 - bx1, by2 - by1), Image.Resampling.LANCZOS)

        mask = Image.new("L", (bx2 - bx1, by2 - by1), 0)
        md = ImageDraw.Draw(mask)
        pad_x = int((bx2 - bx1) * 0.16)
        pad_y = int((by2 - by1) * 0.16)
        md.ellipse([pad_x, pad_y, (bx2 - bx1) - pad_x, (by2 - by1) - pad_y], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(radius=max(6, int((bx2 - bx1) * 0.12))))
        out_img.paste(refined, (bx1, by1), mask)
        refined_count += 1

    out_img.save(out_file)
    return refined_count


def _run_img2prompt_or_pose(in_name: str, is_pose: bool, job_id: str | None = None) -> str:
    sys_prompt = (
        "Analyze ONLY the exact human body pose, camera framing, head angle, gaze direction, "
        "torso orientation, shoulder/elbow/wrist angles, exact hand gestures, and exact finger "
        "positions and curls in this image. Ignore and DO NOT mention mannequin lines, wireframe "
        "grids, crosshairs, sketch lines, clothing, hair, or background. Output ONLY one precise, "
        "detailed English pose prompt clause suitable for an AI image generator."
        if is_pose
        else "Describe this image in one rich, detailed English prompt suitable for an AI image generator. Include subject, appearance, pose, clothing, setting, composition, lighting, camera angle, and artistic style. Output ONLY the prompt text."
    )
    g = {
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
        "10": {"class_type": "LoadImage", "inputs": {"image": in_name}},
        "20": {
            "class_type": "TextGenerate",
            "inputs": {
                "clip": ["4", 0],
                "image": ["10", 0],
                "prompt": sys_prompt,
                "max_length": 360,
                "sampling_mode": "on",
                "sampling_mode.temperature": 0.25 if is_pose else 0.4,
                "sampling_mode.top_k": 40,
                "sampling_mode.top_p": 0.9,
                "sampling_mode.min_p": 0.05,
                "sampling_mode.repetition_penalty": 1.05,
                "sampling_mode.seed": random.randint(1, 999999),
            },
        },
        "60": {"class_type": "PreviewAny", "inputs": {"source": ["20", 0]}},
    }
    outs = run_comfy_graph(g, job_id=job_id)
    txt = ""
    if "60" in outs and "text" in outs["60"]:
        t = outs["60"]["text"]
        txt = t[0] if isinstance(t, list) else str(t)
    return txt.strip()


def _build_anima_theme_prompts(pl: dict) -> dict:
    theme_vi = str(pl.get("theme_vi", "")).strip()
    if not theme_vi:
        raise ValueError("Hãy nhập chủ đề muốn tạo")
    count = max(1, min(20, int(pl.get("count", 3) or 3)))
    char_desc = str(pl.get("char_desc", "")).strip()
    change_outfit = bool(pl.get("change_outfit", False))
    custom_outfit = str(pl.get("custom_outfit", "")).strip()
    nsfw_level = "sfw"
    style_key = str(pl.get("style", "anima_a") or "anima_a").strip()
    scfg = STUDIO2_STYLES.get(style_key, {})
    arch = scfg.get("arch", "")
    is_tag_style = arch in ("anima", "sdxl") or style_key in ("anim", "yume")
    fmt_hint = (
        "concise comma-separated Danbooru tags (include framing, pose, expression, outfit, setting, lighting)"
        if is_tag_style
        else "vivid natural English image prompt (include framing, character appearance, pose, outfit, setting, lighting, atmosphere)"
    )
    content_rule = (
        "CONTENT RATING: Strictly SFW / All-Ages (safe). "
        "Wholesome, fully clothed, family-friendly poses and atmosphere — NO nudity, NO sexual or suggestive content; "
        "include 'safe' rating tag if using Danbooru tag format.\n"
    )
    char_rule = (
        f"CRITICAL: Every single prompt MUST feature this exact character (keep all listed identity, hair, body, and eye details): {char_desc}\n"
        if char_desc
        else "No fixed character specified — create fitting anime character(s) for the theme.\n"
    )
    if change_outfit:
        if custom_outfit:
            outfit_en = _fast_translate_vi_en(custom_outfit) or _h3_translate_if_vi(custom_outfit, "character outfit")
            outfit_rule = f"OUTFIT RULE: Replace any default outfit and dress the character in this exact outfit: {outfit_en}.\n"
        else:
            outfit_rule = "OUTFIT RULE: Vary the character's outfit creatively across the prompts to match the theme (do NOT keep their default outfit).\n"
    else:
        outfit_rule = "OUTFIT RULE: Keep the character's original/default outfit from the character description.\n"
    llm_prompt = (
        f"Translate the Vietnamese theme below into English and generate {count} distinct, creative AI image prompts based on it.\n"
        f"Vietnamese theme: {theme_vi}\n"
        f"{content_rule}"
        f"{char_rule}"
        f"{outfit_rule}"
        f"Target style: {scfg.get('label', style_key)} — format each prompt as {fmt_hint}.\n"
        f"Make each of the {count} prompts vary in pose, camera angle, lighting, or moment within the theme.\n"
        "Do NOT restrict to any preset library; freely write whatever English words/tags best describe the theme.\n"
        'Return ONLY valid JSON: {"theme_en":"...","prompts":["prompt 1","prompt 2",...]}.'
    )
    raw = _qwen_generate(llm_prompt, max_length=min(2400, 320 + count * 220), temperature=0.65)
    parsed_json = _parse_json_obj(raw)
    theme_en = str(parsed_json.get("theme_en", "") or "").strip() or _fast_translate_vi_en(theme_vi) or _h3_translate_if_vi(theme_vi, "scene theme")
    prompts = [str(p).strip() for p in (parsed_json.get("prompts") or []) if str(p).strip()]
    while len(prompts) < count:
        base = f"{char_desc}, {theme_en}" if char_desc else theme_en
        prompts.append(f"{base}, cinematic lighting, variation #{len(prompts) + 1}")
    return {"theme_en": theme_en, "prompts": prompts[:count], "nsfw_level": "sfw", "style": style_key}


def worker_loop() -> None:
    while True:
        job_id = JOB_QUEUE.get()
        try:
            with JOBS_LOCK:
                job = JOBS[job_id]
                if job.get("status") == "cancelled":
                    continue
                job["status"] = "running"
                job["started_at"] = time.time()

            params = job["params"]
            style_key = params.get("style", "h3_image")
            style_cfg = STYLES.get(style_key, STYLES["anime_phim"])
            ts_tag = time.strftime("%Y%m%d_%H%M%S")

            if job.get("kind") == "char_sheet_krea2":
                raw_style = str(params.get("style", "real")).strip()
                s2_key = "anime_mi" if raw_style == "anime" else raw_style
                if s2_key not in STUDIO2_STYLES:
                    s2_key = "real"
                style_cfg = STUDIO2_STYLES[s2_key]
                sheet_type = str(params.get("sheet_type", "character")).strip().lower()
                cs_seed = int(params.get("seed", random.randint(10000, 900000)))
                cs_img = params["img_name"]

                cs_style_hints = {
                    "real": "authentic raw DSLR 85mm casting studio photograph, clear even smooth healthy complexion, realistic subtle hair strands, soft diffused studio lighting.",
                    "anime_mi": "vibrant painterly anime illustration style, crisp clean linework, soft lighting.",
                    "anim": "crisp anime cel-shaded illustration style, clean lineart, balanced studio lighting.",
                    "yume": "dreamy soft-focus painterly illustration style, luminous highlights, gentle studio lighting.",
                    "semi_real": "polished semi-realistic digital painting, refined shading, clean studio lighting.",
                    "mj_v2": "rich editorial photography with delicate tonal contrast, clean natural skin, crisp micro-detail, clean studio lighting.",
                    "absolute_cine": "35mm cinema production still aesthetic, natural healthy skin, motivated studio lighting, crisp natural texture, high detail.",
                }
                aesthetic_hint = cs_style_hints.get(s2_key, cs_style_hints["real"])

                if sheet_type == "asset":
                    subj_desc = _qwen_generate(
                        "Describe this object/prop/weapon in 1 concise English sentence (material, colors, shape, details). Output ONLY the description.",
                        image_name=cs_img, max_length=120, temperature=0.15, seed=cs_seed,
                    ) or "the exact object from the reference image"
                    cs_prompt = (
                        f"Create a clean 5-panel technical asset and prop reference sheet on a plain neutral light gray studio background "
                        f"featuring ONLY {subj_desc} (identical to the reference image): "
                        "on the far left is a large detailed three-quarter hero close-up clearly showing its materials, surface wear, "
                        "engravings, and craftsmanship; arranged neatly beside it from left to right are 4 clean orthographic turnaround "
                        "views (front view, left side profile view, back/rear view, and top-down or close-up detail view). "
                        "Consistent object geometry, proportions, materials, and colors across all 5 panels, "
                        + aesthetic_hint
                    )
                    sheet_label = f"Asset Sheet ({style_cfg['label']})"
                else:
                    # Extract exact gender, facial features, hair, and clothing from cs_img via Qwen3-VL
                    # so Krea2EditGroundedEncode NEVER drifts to a wrong gender/person or generic white t-shirt!
                    subj_desc = _qwen_generate(
                        "Describe ONLY the subject in this image in 1 concise, accurate English sentence: "
                        "exact gender (man/woman/boy/girl/etc.), approximate age, ethnicity, hair color and hairstyle, "
                        "facial hair if any, and exact clothing (shirt/dress/jacket color & type, pants/skirt, shoes if visible). "
                        "Do NOT describe background or lighting. Output ONLY the subject description.",
                        image_name=cs_img, max_length=140, temperature=0.15, seed=cs_seed,
                    ) or "the exact same person from the reference image"
                    cs_prompt = (
                        f"16:9 widescreen 5-view studio casting turnaround photograph on a plain neutral light gray seamless backdrop "
                        f"featuring {subj_desc}, strictly preserving the exact same face, facial structure, gender, hairstyle, and exact clothing from the reference image: "
                        f"on the far left is 1 large sharp close-up portrait of the face, head, and shoulders of {subj_desc} clearly showing the exact same eyes, nose, lips, clear even healthy skin tone, and hairstyle; "
                        "arranged neatly in a single horizontal row beside it from left to right are 4 distinct full-body head-to-toe standing angles of the exact same person: "
                        "(1) straight front view, (2) left side profile view, (3) straight back/rear view, and (4) three-quarter angle view. "
                        "Character ONLY with bare empty hands relaxed naturally at sides, wearing ONLY their exact base clothing and matching footwear — "
                        "completely clean with empty hands, carrying ZERO bags, ZERO weapons, ZERO handheld props, and ZERO extra accessories. "
                        "Exact identity preservation, consistent proportions, hairstyle, and outfit across all 5 views, soft diffused studio lighting, "
                        + aesthetic_hint
                    )
                    sheet_label = f"Character Sheet 5 góc ({style_cfg['label']})"

                saved_loras = _load_studio2_loras()
                raw_loras_cs = saved_loras.get(s2_key, style_cfg.get("default_loras", []))
                # Cap style LoRA strength (especially Verite_realism) during Character Sheet so krea2_identity_edit_v2 locks identity cleanly without adding freckles
                loras_cs = []
                for _l in (raw_loras_cs or []):
                    if not isinstance(_l, dict) or not _l.get("enabled", True):
                        continue
                    _ln = str(_l.get("name", ""))
                    _st = float(_l.get("strength", 0.5))
                    if "verite" in _ln.lower():
                        continue  # Verite_realism causes heavy freckles & fights identity lock on turnaround sheets
                    loras_cs.append({**_l, "strength": min(_st, 0.35)})
                g = build_studio2_graph(
                    s2_key,
                    cs_prompt,
                    cs_seed,
                    1472,
                    832,
                    loras_cs,
                    f"xpai/xuong_anh/web/char_sheet/cs_{ts_tag}",
                    adv_char_filename=cs_img,
                    force_size=True,
                    hires_override=False,
                    keep_ref_outfit=True,
                    raw_ref=True,
                )
                # Gentle identity-preserving Hires-Fix x1.5 (2208x1248, denoise 0.16, euler/simple)
                # Uses the SAME identity-patched model & grounded conditioning from pass 1 so face never drifts or adds freckles!
                if "8" in g and "9" in g and "10" in g and isinstance(g["8"].get("inputs"), dict):
                    pass1_model = g["8"]["inputs"].get("model")
                    pass1_pos = g["8"]["inputs"].get("positive")
                    pass1_neg = g["8"]["inputs"].get("negative")
                    if pass1_model and pass1_pos and pass1_neg:
                        g["500"] = {"class_type": "ImageScale", "inputs": {"image": ["10", 0], "upscale_method": "lanczos", "width": 2208, "height": 1248, "crop": "disabled"}}
                        g["501"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["500", 0], "vae": ["9", 0]}}
                        g["502"] = {
                            "class_type": "KSampler",
                            "inputs": {
                                "model": pass1_model,
                                "positive": pass1_pos,
                                "negative": pass1_neg,
                                "latent_image": ["501", 0],
                                "seed": cs_seed + 1,
                                "steps": 6,
                                "cfg": 1.0,
                                "sampler_name": "euler",
                                "scheduler": "simple",
                                "denoise": 0.16,
                            },
                        }
                        g["503"] = {"class_type": "VAEDecode", "inputs": {"samples": ["502", 0], "vae": ["9", 0]}}
                        g["11"]["inputs"]["images"] = ["503", 0]
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, "char_sheet", f"{ts_tag}_charsheet_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": "char_sheet",
                    "style_label": sheet_label,
                    "aspect_ratio": "16:9",
                    "seed": cs_seed,
                    "use_ai_prompt": False,
                    "idea": "",
                    "prompt": cs_prompt,
                    "filename": local_name,
                    "before_filename": "",
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "h3_latent_2x_upscale":
                src_rel = str(params.get("filename", "")).strip()
                src_file = resolve_gallery_file(src_rel)
                if not src_file.exists():
                    raise FileNotFoundError(f"Không tìm thấy video gốc: {src_rel}")
                w, h = 960, 544
                try:
                    p = subprocess.run(
                        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(src_file)],
                        capture_output=True, text=True, timeout=15,
                    )
                    st0 = (json.loads(p.stdout).get("streams") or [{}])[0]
                    if st0.get("width") and st0.get("height"):
                        w, h = int(st0["width"]), int(st0["height"])
                except Exception:
                    pass
                tw = max(512, (w * 2 // 32) * 32)
                th = max(512, (h * 2 // 32) * 32)
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                in_name = f"h3lat_in_{job_id[:8]}{src_file.suffix or '.mp4'}"
                shutil.copy2(src_file, COMFY_IN / in_name)
                is_private = False
                folder_key = "h3_video"
                prefix = f"xpai/xuong_anh/web/{folder_key}/h3lat2x_{ts_tag}"
                seed = int(params.get("seed", 42) or 42)
                g = build_h3_latent_2x_upscale_graph(in_name, tw, th, prefix, seed=seed, prompt_text=str(params.get("prompt", "")))
                _free_comfy_memory(unload_models=True)
                outputs = run_comfy_graph(g, job_id=job_id)
                vid_info = outputs["30"]["gifs"][0]
                src_path = COMFY_OUT / vid_info.get("subfolder", "") / vid_info["filename"]
                local_name, _ = save_to_gallery(src_path, folder_key, f"{ts_tag}_h3lat2x_{job_id[:8]}.mp4")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "video",
                    "media_type": "video",
                    "private": is_private,
                    "style": "h3_latent_2x",
                    "style_label": f"H3 Latent 2x ({tw}×{th})",
                    "aspect_ratio": f"{tw}×{th}",
                    "seed": seed,
                    "prompt": str(params.get("prompt", "")) or f"H3 Latent 2x ({tw}×{th})",
                    "filename": local_name,
                    "before_filename": src_rel,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "h3_video_upscale":
                src_rel = str(params.get("filename", "")).strip()
                src_file = resolve_gallery_file(src_rel)
                if not src_file.exists():
                    raise FileNotFoundError(f"Không tìm thấy video gốc: {src_rel}")
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                in_name = f"vid_up_{job_id[:8]}{src_file.suffix or '.mp4'}"
                shutil.copy2(src_file, COMFY_IN / in_name)
                is_private = False
                folder_key = "h3_video"
                prefix = f"xpai/xuong_anh/web/{folder_key}/up2x_{ts_tag}"
                seed = int(params.get("seed", 42)) or 42
                resolution = int(params.get("resolution", 1088)) or 1088
                g = build_relayvsr_video_upscale_graph(in_name, prefix, seed=seed)
                _free_comfy_memory(unload_models=True)
                outputs = run_comfy_graph(g, job_id=job_id)
                vid_info = outputs["406"]["gifs"][0]
                src_path = COMFY_OUT / vid_info.get("subfolder", "") / vid_info["filename"]
                local_name, _ = save_to_gallery(src_path, folder_key, f"{ts_tag}_up2x_{job_id[:8]}.mp4")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "video",
                    "media_type": "video",
                    "private": is_private,
                    "style": "h3_video_upscale",
                    "style_label": "RelayVSR 2x Upscale",
                    "aspect_ratio": params.get("aspect_ratio", "1088p"),
                    "seed": seed,
                    "prompt": str(params.get("prompt", "")),
                    "filename": local_name,
                    "before_filename": src_rel,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "h3_video":
                ar_label = params.get("aspect_ratio", "16:9 (960×544 → 1920×1088)")
                w, h = H3_VIDEO_RATIOS.get(ar_label, (960, 544))
                req_w = int(params.get("width", 0) or 0)
                req_h = int(params.get("height", 0) or 0)
                if req_w >= 256 and req_h >= 256:
                    w = max(256, int(round(req_w / 32.0) * 32))
                    h = max(256, int(round(req_h / 32.0) * 32))
                    mp_val = params.get("megapixels")
                    ar_short = ar_label.split(" ", 1)[0]
                    ar_label = f"{ar_short} ({w}×{h}" + (f" • {mp_val}MP)" if mp_val else ")")
                dur_label = params.get("duration", "5s (124 frames)")
                length = H3_VIDEO_DURATIONS.get(dur_label, 124)
                seed = int(params.get("seed", 20261214))
                upscale_2x = bool(params.get("upscale_2x", True))
                char_img = str(params.get("char_filename", "")).strip()
                bg_img = str(params.get("bg_filename", "")).strip()
                raw_extra = params.get("extra_refs") or []
                extra_ref_files = [
                    str(r.get("filename", "") if isinstance(r, dict) else r).strip()
                    for r in raw_extra
                    if (r.get("filename") if isinstance(r, dict) else r)
                ]
                prompt_text = str(params.get("prompt", "")).strip()
                if not prompt_text:
                    prompt_text = h3_video_build_prompt({
                        "has_char_img": bool(char_img),
                        "has_bg_img": bool(bg_img),
                        "extra_refs": raw_extra,
                        "duration": dur_label,
                        "aspect_ratio": ar_label,
                        "idea_text": params.get("idea_text", ""),
                        "char_line": params.get("char_line", ""),
                        "bg_line": params.get("bg_line", ""),
                        "action_line": params.get("action_line", ""),
                        "camera_line": params.get("camera_line", ""),
                        "lighting_line": params.get("lighting_line", ""),
                        "audio_line": params.get("audio_line", ""),
                        "music_line": params.get("music_line", ""),
                    })["prompt"]
                is_private = False
                folder_key = "h3_video"
                prefix = f"xpai/xuong_anh/web/{folder_key}/h3_{ts_tag}"
                g = build_h3_video_graph(
                    prompt_text=prompt_text,
                    char_img=char_img,
                    bg_img=bg_img,
                    width=w,
                    height=h,
                    length=length,
                    seed=seed,
                    prefix=prefix,
                    upscale_2x=upscale_2x,
                    extra_refs=extra_ref_files,
                )
                _free_comfy_memory(unload_models=True)
                outputs = run_comfy_graph(g, job_id=job_id)
                vid_info = outputs["144"]["gifs"][0]
                src_path = COMFY_OUT / vid_info.get("subfolder", "") / vid_info["filename"]
                local_name, _ = save_to_gallery(src_path, folder_key, f"{ts_tag}_h3_{job_id[:8]}.mp4")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "video",
                    "media_type": "video",
                    "private": is_private,
                    "style": "h3_video",
                    "style_label": f"MiniMax H3 ({dur_label.split(' ')[0]} {'2x' if upscale_2x else '1x'})",
                    "aspect_ratio": ar_label,
                    "seed": seed,
                    "prompt": prompt_text,
                    "filename": local_name,
                    "before_filename": "",
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "custom_video_wf":
                wf_id = str(params.get("wf_id", "")).strip()
                wf_name = str(params.get("wf_name", "Custom Video WF")).strip()
                g = params.get("graph") or {}
                is_private = False
                prompt_summary = str(params.get("prompt_summary", "")).strip()
                seed_used = int(params.get("seed", 0) or 0)
                folder_key = "h3_video"
                _free_comfy_memory(unload_models=True)
                outputs = run_comfy_graph(g, job_id=job_id)

                # Auto-detect output video/animation/image from any output node
                media_info = None
                is_vid = True
                for _nid, out_obj in (outputs or {}).items():
                    if not isinstance(out_obj, dict):
                        continue
                    for key in ("gifs", "videos", "video"):
                        arr = out_obj.get(key)
                        if isinstance(arr, list) and arr:
                            media_info = arr[0]
                            is_vid = True
                            break
                    if media_info:
                        break
                if media_info is None:
                    for _nid, out_obj in (outputs or {}).items():
                        if not isinstance(out_obj, dict):
                            continue
                        arr = out_obj.get("images")
                        if isinstance(arr, list) and arr:
                            media_info = arr[0]
                            ext_l = Path(str(media_info.get("filename", ""))).suffix.lower()
                            is_vid = ext_l in (".mp4", ".webm", ".mov", ".mkv", ".gif", ".webp")
                            break
                if not media_info or not media_info.get("filename"):
                    raise RuntimeError("Workflow chạy xong nhưng không tìm thấy file video/ảnh đầu ra (hãy kiểm tra node SaveVideo / VHS_VideoCombine).")

                src_path = COMFY_OUT / media_info.get("subfolder", "") / media_info["filename"]
                ext = src_path.suffix or ".mp4"
                local_name, _ = save_to_gallery(src_path, folder_key, f"{ts_tag}_wf_{job_id[:8]}{ext}")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "video",
                    "media_type": "video" if is_vid else "image",
                    "private": is_private,
                    "style": f"wf_{wf_id}",
                    "style_label": f"WF: {wf_name}",
                    "aspect_ratio": str(params.get("aspect_ratio", "Custom")),
                    "seed": seed_used,
                    "prompt": prompt_summary or f"Workflow: {wf_name}",
                    "filename": local_name,
                    "before_filename": "",
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                if bool(params.get("auto_latent_2x", False)) and is_vid:
                    up_jid = str(uuid.uuid4())
                    with JOBS_LOCK:
                        JOBS[up_jid] = {
                            "id": up_jid,
                            "kind": "h3_latent_2x_upscale",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": {
                                "filename": local_name,
                                "seed": seed_used or 42,
                                "prompt": prompt_summary,
                                "private": is_private,
                            },
                        }
                    JOB_QUEUE.put(up_jid)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue

            if job.get("kind") == "studio2_adv_build":
                with JOBS_LOCK:
                    job["step_text"] = "Đang viết prompt..."
                res = studio2_adv_build(
                    str(params.get("style", "real")).strip(),
                    params.get("lines", {}),
                    use_pixaroma=bool(params.get("use_pixaroma", False)),
                    pixaroma_formula=str(params.get("pixaroma_formula", "") or "").strip(),
                    ref_filename=str(params.get("ref_filename", "") or "").strip(),
                    idea_text=str(params.get("idea", "") or "").strip(),
                    pixaroma_preset_name=str(params.get("pixaroma_preset_name", "") or "").strip(),
                    skip_translate=bool(params.get("skip_translate", False)),
                    keep_ref_outfit=bool(params.get("keep_ref_outfit", False)),
                    has_row_pose=bool(params.get("has_row_pose", False)),
                )
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["progress"] = 100
                    job["finished_at"] = time.time()
                    job["result"] = res
                continue

            if job.get("kind") == "studio2_adv_analyze":
                mode = str(params.get("mode", "char")).strip()
                in_name = str(params.get("in_name", "")).strip()
                with JOBS_LOCK:
                    job["step_text"] = f"Phân tích ảnh ({mode})..."
                res = studio2_adv_analyze(mode, in_name, user_override=str(params.get("user_override", "")).strip())
                res["filename"] = in_name
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["progress"] = 100
                    job["finished_at"] = time.time()
                    job["result"] = res
                continue

            if job.get("kind") == "img2prompt_job":
                is_pose = bool(params.get("is_pose", False))
                in_name = str(params.get("in_name", "")).strip()
                with JOBS_LOCK:
                    job["step_text"] = "Đang phân tích Pose..." if is_pose else "Đang phân tích ảnh..."
                txt = _run_img2prompt_or_pose(in_name, is_pose, job_id=job_id)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["progress"] = 100
                    job["finished_at"] = time.time()
                    job["result"] = {"prompt": txt}
                continue

            if job.get("kind") == "anima_theme_batch":
                with JOBS_LOCK:
                    job["step_text"] = "Đang viết prompt chủ đề..."
                d = _build_anima_theme_prompts(params)
                prompts = d["prompts"]
                st_key = d["style"]
                scfg = STUDIO2_STYLES.get(st_key, {})
                ar_val = str(params.get("aspect_ratio", "2:3 (Portrait Photo)") or "2:3 (Portrait Photo)")
                spawned_ids = []
                for p in prompts:
                    p_txt = p
                    if scfg.get("arch") == "anima" and not re.search(r"(^|,)\s*(safe|sensitive|nsfw|explicit)\s*(,|$)", p_txt, re.I):
                        p_txt = f"safe, masterpiece, best quality, {p_txt}"
                    sub_jid = str(uuid.uuid4())
                    sub_params = {
                        "workspace": "anima",
                        "style": st_key,
                        "prompt": p_txt,
                        "aspect_ratio": ar_val,
                        "seed": random.randint(10000, 2**31 - 1),
                        "use_ai_prompt": False,
                        "use_ref": False,
                        "hires": params.get("hires"),
                        "private": False,
                        "negative_prompt": "",
                    }
                    with JOBS_LOCK:
                        JOBS[sub_jid] = {
                            "id": sub_jid,
                            "kind": "studio2",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": sub_params,
                        }
                    JOB_QUEUE.put(sub_jid)
                    spawned_ids.append(sub_jid)
                d["spawned_job_ids"] = spawned_ids
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["progress"] = 100
                    job["finished_at"] = time.time()
                    job["result"] = d
                continue

            if job.get("kind") == "studio2":
                s2_key = params.get("style", "real")
                s2_cfg = STUDIO2_STYLES.get(s2_key, STUDIO2_STYLES["real"])
                ar_label = params.get("aspect_ratio", "9:16 (Portrait Widescreen)")
                w, h = STUDIO2_ASPECT_RATIOS.get(ar_label, (832, 1472))
                seed = int(params.get("seed", 12345))
                adv_lines = params.get("adv_lines")
                adv_result = None
                use_pixaroma = bool(params.get("use_pixaroma", False))
                pixaroma_formula = str(params.get("pixaroma_formula", "") or "").strip()
                face_refine = False
                face_refine_denoise = 0.35
                if isinstance(adv_lines, dict):
                    max_n = 6 if use_pixaroma else 7
                    norm_en = {str(i): str(adv_lines.get(str(i), adv_lines.get(i, "")) or "").strip() for i in range(1, max_n + 1)}
                    raw_vi = params.get("adv_lines_vi") if isinstance(params.get("adv_lines_vi"), dict) else {}
                    norm_vi = {str(i): str(raw_vi.get(str(i), raw_vi.get(i, "")) or "").strip() for i in range(1, max_n + 1)}
                    has_filled_lines = any(norm_en.get(str(i)) for i in range(1, 7))
                    force_rebuild = bool(params.get("pixaroma_force_rebuild", False))
                    if has_filled_lines and not force_rebuild:
                        _trig = s2_cfg.get("trigger", "")
                        if use_pixaroma:
                            sec_headers = [
                                ("1", "Overall Overview"),
                                ("2", "Subject"),
                                ("3", "Attire and Accessories"),
                                ("4", "Pose and Interaction"),
                                ("5", "Setting and Background"),
                                ("6", "Light, Shadow, and Atmosphere"),
                            ]
                            combined_en = "\n\n".join(
                                f"**{title}:** {norm_en[k]}" for k, title in sec_headers if norm_en.get(k)
                            )
                            neg_en = (
                                "lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry"
                                if s2_cfg.get("arch") == "sdxl"
                                else ""
                            )
                        else:
                            combined_en = ", ".join(norm_en[str(i)] for i in range(1, 7) if norm_en.get(str(i)))
                            neg_en = norm_en.get("7", "")
                        if _trig and combined_en and _trig.strip(", ") not in combined_en:
                            combined_en = f"{_trig}{combined_en}"
                        adv_result = {
                            "lines_en": norm_en,
                            "lines_vi": norm_vi,
                            "combined_en": combined_en,
                            "negative_en": neg_en,
                        }
                    else:
                        with JOBS_LOCK:
                            job["step_text"] = "Đang viết prompt..."
                        adv_ref_img = str(params.get("adv_ref_filename") or params.get("ref_filename") or "").strip()
                        adv_result = studio2_adv_build(
                            s2_key, adv_lines, seed=seed,
                            use_pixaroma=use_pixaroma,
                            pixaroma_formula=pixaroma_formula,
                            ref_filename=adv_ref_img,
                            idea_text=str(params.get("idea", "") or "").strip(),
                            pixaroma_preset_name=str(params.get("pixaroma_preset_name", "") or "").strip(),
                            keep_ref_outfit=bool(params.get("keep_ref_outfit", False)),
                            has_row_pose=bool(params.get("has_row_pose", False)),
                        )
                    use_ai = False
                    idea_text = ""
                    prompt_text = adv_result["combined_en"]
                    negative_prompt = adv_result["negative_en"]
                    graph_use_pixaroma = False
                else:
                    use_ai = bool(params.get("use_ai_prompt", False))
                    idea_text = str(params.get("idea", "")).strip()
                    prompt_text = str(params.get("prompt", "")).strip()
                    negative_prompt = str(params.get("negative_prompt", "")).strip()
                    graph_use_pixaroma = use_pixaroma
                    if not use_ai and not prompt_text and not use_pixaroma:
                        prompt_text = "Editorial portrait photograph, natural lighting"
                ref_filename = str(params.get("ref_filename", "")).strip() if params.get("use_ref") else ""
                denoise = float(params.get("denoise", 0.75))
                loras = params.get("loras")
                if loras is None:
                    saved = _load_studio2_loras()
                    loras = saved.get(s2_key, s2_cfg["default_loras"])
                is_private = False
                folder_key = f"studio2_{s2_key}"
                prefix = f"xpai/xuong_anh/web/{folder_key}/{s2_key}_{ts_tag}"
                g = build_studio2_graph(
                    s2_key,
                    prompt_text,
                    seed,
                    w,
                    h,
                    loras,
                    prefix,
                    use_ai_prompt=use_ai,
                    idea_text=idea_text,
                    ref_filename=ref_filename,
                    denoise=denoise,
                    negative_prompt=negative_prompt,
                    adv_pose_filename=str(params.get("adv_pose_filename", "")).strip(),
                    adv_char_filename=str(params.get("adv_char_filename", "")).strip(),
                    hires_override=params.get("hires"),
                    face_refine=face_refine,
                    face_refine_denoise=face_refine_denoise,
                    use_pixaroma=graph_use_pixaroma,
                    keep_ref_outfit=bool(params.get("keep_ref_outfit", False)),
                    raw_ref=bool(params.get("raw_ref", False)),
                )
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, folder_key, f"{ts_tag}_{s2_key}_{job_id[:8]}.png")
                prompt_used = prompt_text
                if "60" in outputs and "text" in outputs["60"]:
                    t = outputs["60"]["text"]
                    prompt_used = (t[0] if isinstance(t, list) else str(t)).strip() or prompt_text
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": str(params.get("workspace") or "studio2").strip() or "studio2",
                    "private": is_private,
                    "style": s2_key,
                    "style_label": s2_cfg["label"],
                    "aspect_ratio": ar_label,
                    "seed": seed,
                    "use_ai_prompt": use_ai,
                    "use_pixaroma": use_pixaroma,
                    "face_refined": face_refine,
                    "idea": idea_text,
                    "prompt": prompt_used,
                    "adv_lines_en": adv_result["lines_en"] if adv_result else None,
                    "adv_lines_vi": adv_result["lines_vi"] if adv_result else None,
                    "loras": loras,
                    "filename": local_name,
                    "before_filename": "",
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "studio2_face_refine":
                raise RuntimeError("Tính năng Face Refine đã được tắt trong phiên bản chia sẻ này")


            if job.get("kind") == "outfit_swap":
                char_img = str(params["char_img"]).strip()
                garment_img = str(params.get("garment_img", "")).strip()
                outfit_desc = str(params.get("outfit_desc", "")).strip()
                s2_key = "semi_real"
                seed = int(params.get("seed", random.randint(10000, 900000)))

                if garment_img:
                    base_prompt = OUTFIT_SWAP_FIXED_PROMPT_REF
                else:
                    base_prompt = OUTFIT_SWAP_FIXED_PROMPT_DESC.format(outfit_desc=outfit_desc or "stylish modern outfit")

                # Always use pure Qwen-Image-Edit 2511 (1-pass, clean garment isolation)
                edit_prompt = base_prompt

                # Use exact same Qwen-Image-Edit 2511 pipeline as left Edit panel (lanczos 1.3MP, shift 3.1,
                # positive+negative TextEncodeQwenImageEditPlus, EditComposite pose/bg lock) + ClothesSegment on garment_img
                img_list_in = [char_img, garment_img] if garment_img else [char_img]
                g_edit = build_qwen2511_edit_graph(
                    img_list_in,
                    edit_prompt,
                    seed,
                    f"xpai/xuong_anh/web/edit/outfit_{ts_tag}",
                    upscale_4k=False,
                    force_consistency=False,
                )
                if garment_img and "302" in g_edit:
                    # Isolate ONLY garments from Picture 2 onto clean white background so banners/watermarks (e.g. yellow footer bar),
                    # model's pose, face, and studio background in Picture 2 are NEVER copied onto Picture 1!
                    g_edit["305"] = {
                        "class_type": "ClothesSegment",
                        "inputs": {
                            "images": ["302", 0],
                            "Hat": False, "Hair": False, "Face": False, "Sunglasses": False,
                            "Upper-clothes": True, "Skirt": True, "Dress": True, "Belt": True,
                            "Pants": True, "Left-arm": False, "Right-arm": False, "Left-leg": False, "Right-leg": False,
                            "Bag": False, "Scarf": True, "Left-shoe": False, "Right-shoe": False, "Background": False,
                            "process_res": 1024, "mask_blur": 0, "mask_offset": 2,
                            "invert_output": False, "background": "Color", "background_color": "#ffffff",
                            "unload_model": True,
                        },
                    }
                    g_edit["110"]["inputs"]["image2"] = ["305", 0]
                    g_edit["77"]["inputs"]["image2"] = ["305", 0]

                outputs = run_comfy_graph(g_edit, job_id=job_id)
                img_list = [v["images"][0] for v in outputs.values() if isinstance(v, dict) and v.get("images")]
                if not img_list:
                    raise RuntimeError("ComfyUI không trả về ảnh cho tác vụ đổi trang phục")
                out_info = img_list[0]
                src_path = COMFY_OUT / out_info.get("subfolder", "") / out_info["filename"]

                local_name, _ = save_to_gallery(src_path, "edit", f"{ts_tag}_outfit_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": "semi_real",
                    "style_label": "Đổi trang phục (Qwen Edit)",
                    "aspect_ratio": "Original",
                    "seed": seed,
                    "use_ai_prompt": bool(outfit_desc and not garment_img),
                    "idea": outfit_desc,
                    "prompt": edit_prompt,
                    "filename": local_name,
                    "before_filename": "",
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "upscale_4k":
                engine = "seedvr2"
                is_private = False
                ws_name = params.get("workspace", "")
                save_sub = f"studio2_{style_key}" if ws_name == "studio2" else style_key
                prefix = f"xpai/xuong_anh/web/{save_sub}/4k_{engine}_{ts_tag}"
                g = build_seedvr2_upscale_graph(params["img_name"], prefix, int(params.get("seed", 42)) or 42)
                outputs = run_comfy_graph(g, job_id=job_id)
                img_4k = outputs["406"]["images"][0]
                src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                local_4k, _ = save_to_gallery(src_4k, save_sub, f"{ts_tag}_4k_{style_key}_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": ws_name,
                    "private": is_private,
                    "style": style_key,
                    "style_label": params.get("style_label") or style_cfg["label"],
                    "aspect_ratio": params.get("aspect_ratio", "4K"),
                    "seed": int(params.get("seed", 0)),
                    "use_ai_prompt": False,
                    "idea": params.get("idea", ""),
                    "prompt": params.get("orig_prompt", ""),
                    "filename": local_4k,
                    "before_filename": params.get("before_filename", ""),
                    "is_4k": True,
                    "comfy_path": str(src_4k),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "refine_face":
                raise RuntimeError("Tính năng Face Refine đã được tắt trong phiên bản chia sẻ này")


            if job.get("kind") == "bg_swap":
                char_img = str(params["char_img"]).strip()
                # If char_img is a multi-view Character Sheet, auto-crop ONE single full-body view
                # so Flux2 Klein / Krea2 ReferenceLatent NEVER outputs a Character Sheet!
                ref_char_img = _crop_single_view_from_sheet(char_img)
                bg_img = str(params.get("bg_img", "")).strip()
                bg_desc = str(params.get("bg_desc", "")).strip()
                use_pixaroma = bool(params.get("use_pixaroma", False))
                s2_key = str(params.get("style", "real")).strip()
                if s2_key not in STUDIO2_STYLES:
                    s2_key = "real"
                s2_cfg = STUDIO2_STYLES[s2_key]
                seed = int(params.get("seed", random.randint(10000, 900000)))

                # Determine output size: user-selected aspect_ratio or auto-match single-person ref
                ar_label = str(params.get("aspect_ratio", "auto") or "auto").strip()
                if ar_label != "auto" and ar_label in STUDIO2_ASPECT_RATIOS:
                    w, h = STUDIO2_ASPECT_RATIOS[ar_label]
                elif ref_char_img != char_img:
                    # Input was a Character Sheet -> default to clean portrait photo size
                    w, h = 832, 1216
                else:
                    w, h = 832, 1472
                    try:
                        from PIL import Image
                        with Image.open(COMFY_IN / ref_char_img) as _cim:
                            ow, oh = _cim.size
                        scale = min(1.0, 1472.0 / max(ow, oh, 1))
                        w = max(512, int(round((ow * scale) / 64.0)) * 64)
                        h = max(512, int(round((oh * scale) / 64.0)) * 64)
                    except Exception:
                        pass

                # If user uploaded a background reference photo, analyze ONLY its environment/lighting via Qwen3-VL
                if bg_img and not bg_desc:
                    bg_desc = _qwen_generate(
                        "Describe ONLY the background environment, setting, architecture/nature, time of day, "
                        "lighting direction, color palette, and atmospheric mood of this image in vivid English (2-3 sentences). "
                        "Do NOT describe any people. Output ONLY the scene description.",
                        image_name=bg_img,
                        max_length=240,
                        temperature=0.25,
                        seed=seed,
                    ) or "scenic cinematic outdoor environment with natural lighting"

                scene_idea = (
                    f"Single natural candid photograph of EXACTLY ONE PERSON (never a multi-view sheet or collage). "
                    f"The exact same person (identical face, hairstyle, and exact same outfit/clothing) from the reference image, "
                    f"in this scene and setting: {bg_desc}. "
                    f"Seamless cohesive natural lighting, shadows, and realistic depth of field."
                )
                loras = _load_studio2_loras().get(s2_key, s2_cfg.get("default_loras", []))
                prefix = f"xpai/xuong_anh/web/edit/bg_{s2_key}_{ts_tag}"

                # Run directly through Xưởng Tạo Ảnh (build_studio2_graph) with chosen Style + LoRAs + optional Pixaroma prompt
                # raw_ref=True when not use_pixaroma prevents node 48 from re-describing the reference sheet's studio backdrop!
                g = build_studio2_graph(
                    s2_key,
                    "" if use_pixaroma else scene_idea,
                    seed,
                    w,
                    h,
                    loras,
                    prefix,
                    use_ai_prompt=use_pixaroma,
                    idea_text=scene_idea if use_pixaroma else "",
                    ref_filename=ref_char_img,
                    denoise=1.0,
                    force_size=True,
                    keep_ref_outfit=True,
                    use_pixaroma=use_pixaroma,
                    raw_ref=not use_pixaroma,
                )
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                prompt_used = scene_idea
                if "60" in outputs and "text" in outputs["60"]:
                    t = outputs["60"]["text"]
                    prompt_used = (t[0] if isinstance(t, list) else str(t)).strip() or scene_idea

                local_name, _ = save_to_gallery(src_path, "edit", f"{ts_tag}_bg_{s2_key}_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": s2_key,
                    "style_label": f"Đổi bối cảnh ({s2_cfg['label']}{' • Pixaroma' if use_pixaroma else ''})",
                    "aspect_ratio": f"{w}×{h}",
                    "seed": seed,
                    "use_ai_prompt": use_pixaroma,
                    "use_pixaroma": use_pixaroma,
                    "idea": bg_desc,
                    "prompt": prompt_used,
                    "filename": local_name,
                    "before_filename": str(params.get("before_filename", "")),
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "style_filter":
                img_name = str(params["img_name"]).strip()
                before_fn = str(params.get("before_filename", "")).strip()
                s2_key = str(params.get("style", "real")).strip()
                if s2_key not in STUDIO2_STYLES:
                    s2_key = "real"
                s2_cfg = STUDIO2_STYLES[s2_key]
                denoise = max(0.08, min(0.75, float(params.get("denoise", 0.30) or 0.30)))
                seed = int(params.get("seed", random.randint(10000, 900000)))
                note_raw = str(params.get("note", "")).strip()
                loras = params.get("loras")
                if loras is None:
                    loras = _load_studio2_loras().get(s2_key, s2_cfg.get("default_loras", []))
                prompt_text = note_raw
                if note_raw and any(ord(c) > 127 for c in note_raw):
                    # Translate Vietnamese filter note to clean English
                    prompt_text = _qwen_generate(
                        f"Translate this short image color/lighting/style filter instruction into concise natural English visual keywords (output ONLY English, no quotes):\n{note_raw}",
                        max_length=120,
                        temperature=0.2,
                        seed=seed,
                    ) or note_raw
                prefix = f"xpai/xuong_anh/web/edit/filter_{s2_key}_{ts_tag}"
                g = build_style_filter_graph(
                    img_name, s2_key, prompt_text, seed, loras, prefix, denoise=denoise,
                )
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, "edit", f"{ts_tag}_filter_{s2_key}_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                active_loras = [str(l.get("name", "")) for l in (loras or []) if isinstance(l, dict) and l.get("enabled", True) and l.get("name")]
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": s2_key,
                    "style_label": f"Filter ({s2_cfg['label']} • d={denoise:.2f})",
                    "aspect_ratio": "Original",
                    "seed": seed,
                    "use_ai_prompt": False,
                    "idea": note_raw,
                    "prompt": prompt_text or f"Style Filter: {s2_cfg['label']} (denoise {denoise:.2f})" + (f" | LoRA: {', '.join(active_loras)}" if active_loras else ""),
                    "loras": loras,
                    "filename": local_name,
                    "before_filename": before_fn,
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "rmbg":
                prefix = f"xpai/xuong_anh/web/rmbg/rmbg_{ts_tag}"
                rmbg_mode = params.get("mode", "rmbg")
                brush_action = params.get("brush_action", "ai_keep")
                mask_name = str(params.get("mask_name", "") or "").strip()
                if rmbg_mode == "brush" and mask_name and (COMFY_IN / mask_name).exists():
                    ai_rgba_path = None
                    if brush_action in ("ai_keep", "ai_erase"):
                        g = build_rmbg_graph(
                            params["img_name"],
                            "rmbg",
                            params.get("model", "RMBG-2.0"),
                            float(params.get("sensitivity", 1.0)),
                            int(params.get("process_res", 1024)),
                            0,
                            0,
                            "Alpha",
                            "#ffffff",
                            bool(params.get("refine_foreground", True)),
                            False,
                            [],
                            f"{prefix}_ai_tmp",
                        )
                        outputs = run_comfy_graph(g, job_id=job_id)
                        img_info = outputs["11"]["images"][0]
                        ai_rgba_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                    src_path = COMFY_OUT / "xpai" / "xuong_anh" / "web" / "rmbg" / f"brush_{ts_tag}_{job_id[:8]}.png"
                    _apply_rmbg_brush_mask(
                        COMFY_IN / params["img_name"],
                        COMFY_IN / mask_name,
                        src_path,
                        brush_action=brush_action,
                        ai_rgba_path=ai_rgba_path,
                        mask_blur=int(params.get("mask_blur", 0)),
                        mask_offset=int(params.get("mask_offset", 0)),
                        background=params.get("background", "Alpha"),
                        background_color=params.get("background_color", "#ffffff"),
                        invert_output=bool(params.get("invert_output", False)),
                    )
                else:
                    g = build_rmbg_graph(
                        params["img_name"],
                        rmbg_mode,
                        params.get("model", "RMBG-2.0"),
                        float(params.get("sensitivity", 1.0)),
                        int(params.get("process_res", 1024)),
                        int(params.get("mask_blur", 0)),
                        int(params.get("mask_offset", 0)),
                        params.get("background", "Alpha"),
                        params.get("background_color", "#ffffff"),
                        bool(params.get("refine_foreground", True)),
                        bool(params.get("invert_output", False)),
                        params.get("cloth_classes", []),
                        prefix,
                    )
                    outputs = run_comfy_graph(g, job_id=job_id)
                    img_info = outputs["11"]["images"][0]
                    src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, "rmbg", f"{ts_tag}_rmbg_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                if rmbg_mode == "brush":
                    b_lbl = {
                        "ai_keep": "Vẽ vùng (AI nét viền)",
                        "ai_erase": "Tách bỏ vùng vẽ (AI nét viền)",
                        "manual_keep": "Cắt đúng vùng vẽ",
                        "manual_erase": "Xóa vùng vẽ",
                    }.get(brush_action, "Vẽ vùng")
                    mode_label = f"Tách vùng: {b_lbl}"
                elif rmbg_mode == "clothes":
                    mode_label = "Tách trang phục"
                else:
                    mode_label = f"RMBG ({params.get('model', 'RMBG-2.0')})"
                item = {
                    "id": job_id,
                    "workspace": "rmbg",
                    "style": "rmbg",
                    "style_label": mode_label,
                    "aspect_ratio": params.get("background", "Alpha"),
                    "seed": 0,
                    "use_ai_prompt": False,
                    "idea": "",
                    "prompt": f"[{mode_label}] Nền: {params.get('background', 'Alpha')}",
                    "filename": local_name,
                    "before_filename": params.get("before_filename", ""),
                    "is_4k": False,
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "h3_edit":
                prefix = f"xpai/xuong_anh/web/h3_image/h3_edit_{ts_tag}"
                prompt_text = params.get("prompt", "").strip()
                g = build_h3_edit_graph(
                    params["image_names"],
                    prompt_text,
                    int(params.get("seed", 12345)),
                    prefix,
                    int(params.get("width", 0)),
                    int(params.get("height", 0)),
                    bool(params.get("upscale_4k", False)),
                    bool(params.get("enable_pe", False)),
                    bool(params.get("force_consistency", True)),
                )
                outputs = run_comfy_graph(g, job_id=job_id)
                if "60" in outputs and "text" in outputs["60"]:
                    t = outputs["60"]["text"]
                    prompt_text = t[0] if isinstance(t, list) else str(t)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, "h3_image", f"{ts_tag}_h3_edit_{job_id[:8]}.png")
                before_name = params.get("before_filename", "")
                use_4k = bool(params.get("upscale_4k", False))
                if use_4k and "406" in outputs:
                    img_4k = outputs["406"]["images"][0]
                    src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                    local_4k, _ = save_to_gallery(src_4k, "h3_image", f"{ts_tag}_h3_edit4k_{job_id[:8]}.png")
                    local_name = local_4k
                    src_path = src_4k
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": "h3_image",
                    "style_label": "H3 image (Edit)" if H3_IMAGE_UNET.exists() else "Qwen Edit 2511",
                    "aspect_ratio": params.get("aspect_ratio", "Edit"),
                    "seed": int(params.get("seed", 12345)),
                    "use_ai_prompt": False,
                    "idea": prompt_text,
                    "prompt": f"[H3 Edit] {prompt_text}",
                    "filename": local_name,
                    "before_filename": before_name,
                    "is_4k": use_4k and ("406" in outputs),
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if job.get("kind") == "region_edit":
                from PIL import Image, ImageFilter
                prefix = f"xpai/xuong_anh/web/h3_image/region_edit_{ts_tag}"
                raw_instr = str(params.get("instruction", "") or "").strip()
                # Protect <Picture N> tags while translating Vietnamese -> English
                tag_tokens: dict[str, str] = {}
                def _protect_pic(m):
                    k = f"PICTAG{len(tag_tokens)}X"
                    tag_tokens[k] = m.group(0)
                    return k
                protected = re.sub(r"<\s*Picture\s*\d+\s*>", _protect_pic, raw_instr, flags=re.I)
                en_instr = _fast_translate_vi_en(protected) or protected
                for k, v in tag_tokens.items():
                    en_instr = re.sub(re.escape(k), v, en_instr, flags=re.I)
                en_instr = en_instr.strip()

                img_names = params.get("image_names") or []
                orig_path = COMFY_IN / img_names[0]
                mask_path = COMFY_IN / params["mask_name"]
                orig_im = Image.open(orig_path).convert("RGB")
                ow, oh = orig_im.size
                mask_raw = Image.open(mask_path).convert("RGBA")
                if mask_raw.size != (ow, oh):
                    mask_raw = mask_raw.resize((ow, oh), Image.Resampling.BILINEAR)
                # Build binary L mask from alpha or brightness
                alpha_ch = mask_raw.getchannel("A")
                luma_ch = mask_raw.convert("L")
                a_min, a_max = alpha_ch.getextrema()
                src_ch = alpha_ch if (a_min < 250 and a_max > 10) else luma_ch
                bin_mask = src_ch.point(lambda p: 255 if p > 12 else 0)
                bbox = bin_mask.getbbox()
                spatial_loc = "in the selected area of <Picture 1>"
                if bbox:
                    cx = (bbox[0] + bbox[2]) / (2.0 * max(ow, 1))
                    cy = (bbox[1] + bbox[3]) / (2.0 * max(oh, 1))
                    v_pos = "upper" if cy < 0.35 else ("lower" if cy > 0.65 else "middle")
                    h_pos = "left" if cx < 0.35 else ("right" if cx > 0.65 else "center")
                    spatial_loc = f"specifically in the {v_pos}-{h_pos} selected region of <Picture 1>"

                has_ref_tag = bool(re.search(r"<\s*Picture\s*[2-9]\s*>", en_instr, re.I)) or len(img_names) > 1
                if has_ref_tag:
                    final_prompt = (
                        f"Edit <Picture 1> {spatial_loc}: {en_instr}. "
                        "Seamlessly blend lighting, perspective, color tone, and texture into <Picture 1>, "
                        "keeping all other areas, face, pose, and background of <Picture 1> completely unchanged."
                    )
                else:
                    final_prompt = (
                        f"Edit <Picture 1> {spatial_loc}: {en_instr}. "
                        "Match the exact lighting, color grading, perspective, and photorealistic texture of <Picture 1>, "
                        "keeping everything outside this region completely unchanged."
                    )

                g = build_h3_edit_graph(
                    img_names,
                    final_prompt,
                    int(params.get("seed", 12345)),
                    prefix,
                    ow,
                    oh,
                    False,
                    False,
                    True,
                )
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                gen_im = Image.open(src_path).convert("RGB")
                if gen_im.size != (ow, oh):
                    gen_im = gen_im.resize((ow, oh), Image.Resampling.LANCZOS)
                # Feathered composite so pixels outside user's selected region remain 100% untouched
                feather_px = max(4, min(40, int(params.get("feather", 14) or 14)))
                soft_mask = bin_mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(radius=feather_px))
                comp_im = Image.composite(gen_im, orig_im, soft_mask)
                comp_out_path = src_path.with_name(f"region_comp_{ts_tag}_{job_id[:8]}.png")
                comp_im.save(comp_out_path, format="PNG")
                local_name, _ = save_to_gallery(comp_out_path, "h3_image", f"{ts_tag}_region_edit_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "workspace": "edit",
                    "style": "region_edit",
                    "style_label": "Sửa vùng chỉ định",
                    "aspect_ratio": f"{ow}×{oh}",
                    "seed": int(params.get("seed", 12345)),
                    "use_ai_prompt": False,
                    "idea": raw_instr,
                    "prompt": f"[Sửa vùng] {raw_instr} → {en_instr}",
                    "filename": local_name,
                    "before_filename": params.get("before_filename", ""),
                    "is_4k": False,
                    "comfy_path": str(comp_out_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue

            if job.get("kind") == "inpaint":
                prefix = f"xpai/xuong_anh/web/{style_key}/edit_{ts_tag}"
                g, fallback_prompt = build_inpaint_graph(
                    params.get("img_name"),
                    params.get("mask_name"),
                    style_key,
                    params.get("fix_prompt", "sửa bàn tay có tư thế tự nhiên, 5 ngón tay rõ ràng ít lỗi"),
                    params.get("orig_prompt", ""),
                    float(params.get("denoise", 0.55)),
                    int(params.get("seed", 12345)),
                    prefix,
                    bool(params.get("optimize_prompt", True)),
                    params.get("aspect_ratio", "9:16 (Portrait Widescreen)"),
                    bool(params.get("upscale", True)),
                )
                use_4k = bool(params.get("upscale_4k", False))
                if use_4k:
                    attach_seedvr2_4k(g, "10", f"{prefix}_4k", seed=int(params.get("seed", 42)) or 42)
                outputs = run_comfy_graph(g, job_id=job_id)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, style_key, f"{ts_tag}_edit_{style_key}_{job_id[:8]}.png")
                before_name = ""
                if use_4k and "406" in outputs:
                    img_4k = outputs["406"]["images"][0]
                    src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                    local_4k, _ = save_to_gallery(src_4k, style_key, f"{ts_tag}_edit4k_{style_key}_{job_id[:8]}.png")
                    before_name = local_name
                    local_name = local_4k
                    src_path = src_4k
                prompt_used = fallback_prompt
                if "60" in outputs and "text" in outputs["60"]:
                    t = outputs["60"]["text"]
                    prompt_used = t[0] if isinstance(t, list) else str(t)
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "style": style_key,
                    "style_label": style_cfg["label"],
                    "aspect_ratio": params.get("aspect_ratio", "Edit"),
                    "seed": int(params.get("seed", 12345)),
                    "use_ai_prompt": False,
                    "idea": params.get("fix_prompt", ""),
                    "prompt": f"[Edit] {prompt_used}",
                    "filename": local_name,
                    "before_filename": before_name,
                    "is_4k": use_4k and bool(before_name),
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            if style_key == "h3_image":
                prompt_text = (params.get("idea") if params.get("use_ai_prompt", True) else params.get("manual_prompt")) or params.get("manual_prompt") or params.get("idea") or ""
                ar = params.get("aspect_ratio", "9:16 (Portrait Widescreen)")
                use_4k = bool(params.get("upscale_4k", False))
                refs = params.get("ref_filenames") or ([params["ref_filename"]] if params.get("ref_filename") else [])
                if not params.get("use_ref", False):
                    refs = []
                if refs:
                    is_sketch = any("phac_thao_" in r for r in refs) or not bool(params.get("only_character", True))
                    if is_sketch:
                        import re as _re
                        clean_user = _re.sub(r"(?i)(sử dụng|dùng|theo)\s*(ảnh\s*)?<Picture\s*\d+>\s*(làm\s*tham\s*chiếu\s*(bố\s*cục|bối\s*cảnh)?)?", "", prompt_text).strip(" ,.")
                        if not clean_user:
                            clean_user = prompt_text
                        prompt_text = (
                            f"将 <Picture 1> 作为纯粹的构图位置草图（其中的所有彩色线条、蓝色色带、绿色色块、填充多边形、火柴人和人偶轮廓均仅为构图参考，绝对禁止在最终成图中保留任何扁平色块、矢量描边、彩色线条或草图笔触）。"
                            f"请严格按照 <Picture 1> 中各个元素的位置、比例与透视走向，彻底重绘并生成一张100%真实自然的高清作品：{clean_user}。"
                            f"彻底抹除所有引导线、色带、描边和纯白底色，呈现完全真实的自然光影、材质细节与景深"
                        )
                    elif "<Picture" not in prompt_text:
                        prompt_text = f"参考 <Picture 1> 中的角色特征与画风，绘制新场景：{prompt_text}"
                g = build_h3_t2i_graph(prompt_text, ar, int(params.get("seed", 12345)), f"xpai/xuong_anh/web/h3_image/h3_{ts_tag}", use_4k, bool(params.get("enable_pe", False)), refs)
                outputs = run_comfy_graph(g, job_id=job_id)
                if "60" in outputs and "text" in outputs["60"]:
                    t = outputs["60"]["text"]
                    prompt_text = t[0] if isinstance(t, list) else str(t)
                img_info = outputs["11"]["images"][0]
                src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]
                local_name, _ = save_to_gallery(src_path, "h3_image", f"{ts_tag}_h3_image_{job_id[:8]}.png")
                before_name = ""
                if use_4k and "406" in outputs:
                    img_4k = outputs["406"]["images"][0]
                    src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                    local_4k, _ = save_to_gallery(src_4k, "h3_image", f"{ts_tag}_4k_h3_image_{job_id[:8]}.png")
                    before_name = local_name
                    local_name = local_4k
                    src_path = src_4k
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "style": "h3_image",
                    "style_label": "H3 image",
                    "aspect_ratio": ar,
                    "seed": int(params.get("seed", 12345)),
                    "use_ai_prompt": False,
                    "idea": params.get("idea", ""),
                    "prompt": prompt_text,
                    "filename": local_name,
                    "before_filename": before_name,
                    "is_4k": use_4k and bool(before_name),
                    "comfy_path": str(src_path),
                    "elapsed_sec": elapsed,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_history_item(item)
                with JOBS_LOCK:
                    job["status"] = "done"
                    job["finished_at"] = time.time()
                    job["result"] = item
                continue


            g = json.loads(WF_PATH.read_text(encoding="utf-8"))
            for nid, val in style_cfg["switches"].items():
                g[nid]["inputs"]["value"] = val

            g["900"] = {
                "inputs": {
                    "lora_name": "fedor_bypass.safetensors",
                    "strength_model": 1.0,
                    "model": ["1", 0],
                },
                "class_type": "LoraLoaderModelOnly",
                "_meta": {"title": "Load LoRA Fedor Bypass"},
            }
            for _nid in ("2", "215", "84", "101"):
                if _nid in g and g[_nid]["inputs"].get("model") == ["1", 0]:
                    g[_nid]["inputs"]["model"] = ["900", 0]

            if style_key == "niji_sweet":
                g["901"] = {
                    "inputs": {
                        "lora_name": "Niji_Sweet_Spot_Krea2_v2A.safetensors",
                        "strength_model": 0.85,
                        "model": ["900", 0],
                    },
                    "class_type": "LoraLoaderModelOnly",
                    "_meta": {"title": "Load LoRA Niji Sweet Spot"},
                }
                g["902"] = {
                    "inputs": {
                        "lora_name": "krea2_koukouya_sytle_c1-st3000.safetensors",
                        "strength_model": 0.75,
                        "model": ["901", 0],
                    },
                    "class_type": "LoraLoaderModelOnly",
                    "_meta": {"title": "Load LoRA Koukouya Style"},
                }
                g["103"]["inputs"]["on_false"] = ["902", 0]
                raw_prompt = (params.get("manual_prompt", "") or "").strip()
                has_trigger = "@NJSW33T" in raw_prompt and not bool(params.get("use_ai_prompt", True))
                g["33"]["inputs"]["value"] = "" if has_trigger else "@NJSW33T, "
                if "61" in g:
                    g["61"]["inputs"]["value"] = (
                        "You are an expert illustration prompt writer for Krea 2 using the @NJSW33T Niji Sweet Spot + Koukouya style. "
                        "Rewrite the user's idea into a vivid English illustration prompt featuring highly textured oil-painting brushwork, "
                        "rough gritty atmosphere, expressive character design, dramatic directional lighting, and subtle screentone/grunge shading. "
                        "Output ONLY the final prompt text, no explanations."
                    )
            elif style_key == "anime_in_real":
                g["901"] = {
                    "inputs": {
                        "lora_name": "Krea_2_in_real_krea2_3320272_epoch_20.safetensors",
                        "strength_model": 0.9,
                        "model": ["900", 0],
                    },
                    "class_type": "LoraLoaderModelOnly",
                    "_meta": {"title": "Load LoRA Anime in real"},
                }
                g["103"]["inputs"]["on_false"] = ["901", 0]
                raw_prompt = (params.get("manual_prompt", "") or "").strip()
                has_trigger = "Kani2reR" in raw_prompt and not bool(params.get("use_ai_prompt", True))
                g["33"]["inputs"]["value"] = "" if has_trigger else "Kani2reR, "
                if "61" in g:
                    g["61"]["inputs"]["value"] = (
                        "You are an expert illustration prompt writer for Krea 2 using the Kani2reR Anime-in-real style. "
                        "Rewrite the user's idea into a vivid English prompt blending 2D anime character aesthetics seamlessly into realistic real-world photography/environments, "
                        "with natural lighting, realistic shadows, depth of field, and detailed textures. "
                        "Output ONLY the final prompt text, no explanations."
                    )
            elif style_key == "horror":
                g["901"] = {
                    "inputs": {
                        "lora_name": "CinematicStaging_DarkMood_Hard_v1.0.safetensors",
                        "strength_model": 0.6,
                        "model": ["900", 0],
                    },
                    "class_type": "LoraLoaderModelOnly",
                    "_meta": {"title": "Load LoRA DarkMood Hard"},
                }
                g["902"] = {
                    "inputs": {
                        "lora_name": "krea2-Cc-MJ-影视柔光.safetensors",
                        "strength_model": 0.6,
                        "model": ["901", 0],
                    },
                    "class_type": "LoraLoaderModelOnly",
                    "_meta": {"title": "Load LoRA MJ Soft Light"},
                }
                g["103"]["inputs"]["on_false"] = ["902", 0]
                g["33"]["inputs"]["value"] = "Photoreal cinematic still from a surreal horror art film. "
                if "61" in g:
                    g["61"]["inputs"]["value"] = HORROR_SYSTEM_PROMPT
                if "8" in g:
                    g["8"]["inputs"]["steps"] = 10
                    g["8"]["inputs"]["sampler_name"] = "euler"
                    g["8"]["inputs"]["scheduler"] = "simple"
                if "52" in g:
                    g["52"]["inputs"]["steps"] = 10
                    g["52"]["inputs"]["start_at_step"] = 6
                    g["52"]["inputs"]["sampler_name"] = "euler"
                    g["52"]["inputs"]["scheduler"] = "simple"

            g["31"]["inputs"]["aspect_ratio"] = params.get("aspect_ratio", "9:16 (Portrait Widescreen)")
            g["50"]["inputs"]["value"] = bool(params.get("upscale", True))
            g["54"]["inputs"]["value"] = bool(params.get("use_ai_prompt", True))
            g["55"]["inputs"]["value"] = params.get("idea", "")
            g["30"]["inputs"]["value"] = params.get("manual_prompt", "")
            g["78"]["inputs"]["value"] = int(params.get("seed", 12345))

            use_ref = bool(params.get("use_ref", False)) and bool(params.get("ref_filename"))
            g["40"]["inputs"]["value"] = use_ref
            g["39"]["inputs"]["value"] = bool(params.get("only_character", True))
            g["44"]["inputs"]["value"] = float(params.get("denoise", 0.75))
            if use_ref:
                g["41"]["inputs"]["image"] = params["ref_filename"]

            if params.get("no_flowers", True) and style_key == "anime_phim":
                g["61"]["inputs"]["value"] = g["61"]["inputs"]["value"].replace(
                    "blurred flowers or leaves in the foreground",
                    "a softly blurred foreground object fitting the scene (such as a railing, window frame, fence, cable, or glass — never flowers unless asked)",
                )

            g["11"]["inputs"]["filename_prefix"] = f"xpai/xuong_anh/web/{style_key}/{style_key}_{ts_tag}"

            use_4k = bool(params.get("upscale_4k", False))
            if use_4k:
                src_4k_node = "10" if style_key != "mecha" else "10"
                attach_seedvr2_4k(g, src_4k_node, f"xpai/xuong_anh/web/{style_key}/4k_{style_key}_{ts_tag}", seed=int(params.get("seed", 42)) or 42)

            outputs = run_comfy_graph(g, job_id=job_id)
            img_info = outputs["11"]["images"][0]
            src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]

            is_private = False
            save_sub = style_key
            local_name, _ = save_to_gallery(src_path, save_sub, f"{ts_tag}_{style_key}_{job_id[:8]}.png")

            before_name = ""
            if use_4k and "406" in outputs:
                img_4k = outputs["406"]["images"][0]
                src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                local_4k, _ = save_to_gallery(src_4k, save_sub, f"{ts_tag}_4k_{style_key}_{job_id[:8]}.png")
                before_name = local_name
                local_name = local_4k
                src_path = src_4k

            prompt_used = ""
            if "60" in outputs and "text" in outputs["60"]:
                t = outputs["60"]["text"]
                prompt_used = t[0] if isinstance(t, list) else str(t)
            if not prompt_used:
                prompt_used = params.get("manual_prompt", "")
            if style_key in ("niji_sweet", "anime_in_real"):
                trig = g.get("33", {}).get("inputs", {}).get("value", "")
                if trig and not prompt_used.startswith(trig.strip()):
                    prompt_used = f"{trig}{prompt_used}"

            elapsed = round(time.time() - job["started_at"], 1)
            item = {
                "id": job_id,
                "private": is_private,
                "style": style_key,
                "style_label": style_cfg["label"],
                "aspect_ratio": g["31"]["inputs"]["aspect_ratio"],
                "seed": g["78"]["inputs"]["value"],
                "use_ai_prompt": g["54"]["inputs"]["value"],
                "idea": params.get("idea", ""),
                "prompt": prompt_used,
                "filename": local_name,
                "before_filename": before_name,
                "is_4k": use_4k and bool(before_name),
                "comfy_path": str(src_path),
                "elapsed_sec": elapsed,
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            save_history_item(item)

            with JOBS_LOCK:
                job["status"] = "done"
                job["finished_at"] = time.time()
                job["result"] = item
        except Exception as e:
            with JOBS_LOCK:
                if JOBS[job_id].get("status") != "cancelled":
                    JOBS[job_id]["status"] = "error"
                    JOBS[job_id]["error"] = str(e)
                JOBS[job_id]["finished_at"] = time.time()
        finally:
            JOB_QUEUE.task_done()


MODEL_LINKS_FILE = DATA_DIR / "model_links.json"


def _load_custom_model_links() -> dict:
    if MODEL_LINKS_FILE.exists():
        try:
            return json.loads(MODEL_LINKS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _inspect_model_file(rel_path: str) -> dict:
    p = MODELS_ROOT / rel_path
    exists = p.exists() and p.is_file()
    size_bytes = p.stat().st_size if exists else 0
    return {
        "rel_path": rel_path,
        "abs_path": str(p),
        "exists": exists,
        "size_gb": round(size_bytes / (1024 ** 3), 2),
        "size_mb": round(size_bytes / (1024 ** 2), 1),
    }


def _load_deleted_studio2_keys() -> set[str]:
    p = DATA_DIR / "studio2_deleted_styles.json"
    if p.exists():
        try:
            arr = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(arr, list):
                return {str(x) for x in arr}
        except Exception:
            pass
    return set()


def _save_deleted_studio2_keys(keys: set[str]) -> None:
    p = DATA_DIR / "studio2_deleted_styles.json"
    p.write_text(json.dumps(sorted(keys), ensure_ascii=False, indent=2), encoding="utf-8")


def build_models_info() -> dict:
    base_specs = [
        # --- Krea 2 ---
        {
            "name": "krea2_photographic_turbo_fp8_scaled.safetensors",
            "category": "UNET (Krea 2 Photo)",
            "used_by": "Real, Absolute_Cine, Character/Asset Sheet, Đổi nền",
            "rel_path": r"diffusion_models\krea2_photographic_turbo_fp8_scaled.safetensors",
            "url": "https://huggingface.co/krea",
        },
        {
            "name": "krea-2-turbo.safetensors",
            "category": "UNET (Krea 2)",
            "used_by": "Anime Mĩ, MJ_V2, Anime Mix, Mecha, Thủy mặc, Fantasy Art, Niji Sweet Spot, Anime in real, Horror, K2 phấn trắng",
            "rel_path": r"diffusion_models\krea-2-turbo.safetensors",
            "url": "https://huggingface.co/krea/krea-2-turbo",
        },
        {
            "name": "qwen3vl_4b_int8_convrot.safetensors",
            "category": "CLIP / Text Encoder (Krea 2)",
            "used_by": "Tất cả style Krea 2",
            "rel_path": r"text_encoders\qwen3vl_4b_int8_convrot.safetensors",
            "url": "https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct",
        },
        {
            "name": "qwen_image_vae.safetensors",
            "category": "VAE (Krea 2 / Anima / Qwen-Edit)",
            "used_by": "Tất cả style Krea 2, Anima 2.9B & Qwen-Edit / Thay trang phục",
            "rel_path": r"vae\qwen_image_vae.safetensors",
            "url": "https://huggingface.co/Qwen/Qwen-Image",
        },
        {
            "name": "fedor_bypass.safetensors",
            "category": "LoRA (Krea 2 Filter Bypass)",
            "used_by": "Tất cả style Krea 2",
            "rel_path": r"loras\fedor_bypass.safetensors",
            "url": "https://civitai.com/models/2746817/krea2-filter-bypass-fedor",
        },
        {
            "name": "krea2_identity_edit_v2.safetensors",
            "category": "LoRA (Krea 2 Identity Edit v2)",
            "used_by": "Character Sheet, Đổi nền (BG Swap), Áp Filter giữ mặt",
            "rel_path": r"loras\krea2_identity_edit_v2.safetensors",
            "url": "https://civitai.com/search/models?query=krea2_identity_edit",
        },
        {
            "name": "krea2_identity_edit_v1_2_r64.safetensors",
            "category": "LoRA (Krea 2 Identity Edit v1.2)",
            "used_by": "Dự phòng Identity Edit / Ảnh tham chiếu Krea 2",
            "rel_path": r"loras\krea2_identity_edit_v1_2_r64.safetensors",
            "url": "https://civitai.com/search/models?query=krea2_identity_edit",
        },
        # --- Anima 2.9B ---
        {
            "name": "Async's_MIX_ANIMA29B_V1_MODEL.safetensors",
            "category": "UNET (Anima 2.9B)",
            "used_by": "Anima A, Anima màu nước, Anima màu bột, Anima Wardrobe",
            "rel_path": r"diffusion_models\Async's_MIX_ANIMA29B_V1_MODEL.safetensors",
            "url": "https://huggingface.co/circlestone-labs/Anima",
        },
        {
            "name": "anima-turbo-v1.2b.safetensors",
            "category": "UNET (Anima Turbo)",
            "used_by": "Tùy chọn Base Model Anima Turbo tốc độ cao",
            "rel_path": r"diffusion_models\anima-turbo-v1.2b.safetensors",
            "url": "https://huggingface.co/circlestone-labs/Anima",
        },
        {
            "name": "qwen_3_06b_base.safetensors",
            "category": "CLIP / Text Encoder (Anima)",
            "used_by": "Tất cả style Anima & Anima Wardrobe",
            "rel_path": r"text_encoders\qwen_3_06b_base.safetensors",
            "url": "https://huggingface.co/circlestone-labs/Anima",
        },
        {
            "name": "anima-turbo-lora-v0.2.safetensors",
            "category": "LoRA (Anima Turbo)",
            "used_by": "Tăng tốc tạo ảnh Anima (8-12 bước)",
            "rel_path": r"loras\anima-turbo-lora-v0.2.safetensors",
            "url": "https://huggingface.co/circlestone-labs/Anima",
        },
        # --- Qwen-Image-Edit 2511 ---
        {
            "name": "qwen_image_edit_2511_fp8mixed.safetensors",
            "category": "UNET (Qwen-Image-Edit 2511)",
            "used_by": "semi-real, Xưởng Edit & Thay trang phục (Outfit Swap)",
            "rel_path": r"diffusion_models\qwen_image_edit_2511_fp8mixed.safetensors",
            "url": "https://huggingface.co/Qwen/Qwen-Image-Edit",
        },
        {
            "name": "qwen_2.5_vl_7b_fp8_scaled.safetensors",
            "category": "CLIP (Qwen2.5-VL 7B)",
            "used_by": "semi-real, Xưởng Edit & Thay trang phục (Outfit Swap)",
            "rel_path": r"text_encoders\qwen_2.5_vl_7b_fp8_scaled.safetensors",
            "url": "https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct",
        },
        {
            "name": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
            "category": "LoRA (Qwen-Edit 4-step Lightning)",
            "used_by": "Tăng tốc 4 bước cho Xưởng Edit & Thay trang phục",
            "rel_path": r"loras\Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
            "url": "https://huggingface.co/lightx2v/Qwen-Image-Lightning",
        },
        # --- SDXL Anime ---
        {
            "name": "animagine-xl-4.0-opt.safetensors",
            "category": "Checkpoint (SDXL)",
            "used_by": "Style anim",
            "rel_path": r"checkpoints\animagine-xl-4.0-opt.safetensors",
            "url": "https://huggingface.co/cagliostrolab/animagine-xl-4.0",
        },
        {
            "name": "Nuke_ILYumeA21.safetensors",
            "category": "Checkpoint (SDXL)",
            "used_by": "Style Yume",
            "rel_path": r"checkpoints\Nuke_ILYumeA21.safetensors",
            "url": "https://civitai.com",
        },
        # --- MiniMax H3 Video ---
        {
            "name": "MiniMax-H3_DenoMix_ref2va_pruned_int8_v3.safetensors",
            "category": "UNET (MiniMax H3 Video)",
            "used_by": "Xưởng Video MiniMax H3 (Base & Latent 2x Upscale)",
            "rel_path": r"diffusion_models\MiniMax-H3_DenoMix_ref2va_pruned_int8_v3.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "Cobijada_H3_Hybrid_Uncensored_pruned_hybrid_int8_convrot_pruned.safetensors",
            "category": "UNET (MiniMax H3 Hybrid)",
            "used_by": "Xưởng Video Custom Workflow / H3 Hybrid",
            "rel_path": r"diffusion_models\Cobijada_H3_Hybrid_Uncensored_pruned_hybrid_int8_convrot_pruned.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
            "category": "CLIP (MiniMax H3 32B)",
            "used_by": "Xưởng Video MiniMax H3",
            "rel_path": r"text_encoders\qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "minimax_h3_video_vae_fp16.safetensors",
            "category": "VAE Video (MiniMax H3 FP16)",
            "used_by": "Xưởng Video MiniMax H3",
            "rel_path": r"vae\minimax_h3_video_vae_fp16.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "minimax_h3_audio_vae_fp32.safetensors",
            "category": "VAE Audio (MiniMax H3)",
            "used_by": "Xưởng Video MiniMax H3 (âm thanh + lời thoại)",
            "rel_path": r"vae\minimax_h3_audio_vae_fp32.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "minimax_h3_dmd_ref2va_8step_turbo_pruned.safetensors",
            "category": "LoRA (MiniMax H3 8-step Turbo)",
            "used_by": "Xưởng Video MiniMax H3 (chạy nhanh 8 bước)",
            "rel_path": r"loras\minimax_h3_dmd_ref2va_8step_turbo_pruned.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "pika_h3_flex_ref2va_v1_avg_rank_55_bf16.safetensors",
            "category": "LoRA (MiniMax H3 Pika Flex)",
            "used_by": "Xưởng Video MiniMax H3 (chuyển động linh hoạt)",
            "rel_path": r"loras\pika_h3_flex_ref2va_v1_avg_rank_55_bf16.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors",
            "category": "Latent Upscaler 2x (H3 3D Conv)",
            "used_by": "Xưởng Video — ✨ H3 Latent 2x Upscale (2K sắc nét)",
            "rel_path": r"latent_upscale_models\minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors",
            "url": "https://huggingface.co",
        },
        # --- Upscaler 4K / 2x & Detectors ---
        {
            "name": "relayvsr_x2_lightx2v_int8_convrot.safetensors",
            "category": "Upscaler 2x/4K (RelayVSR)",
            "used_by": "Nút ⚡ 4K (ảnh) & ⚡ Upscale 2x (video)",
            "rel_path": r"diffusion_models\RelayVSR\relayvsr_x2_lightx2v_int8_convrot.safetensors",
            "url": "https://huggingface.co/spaces",
        },
        {
            "name": "relayvsr_flash_vae_x2_fp32.safetensors",
            "category": "VAE (RelayVSR x2)",
            "used_by": "Nút ⚡ 4K (ảnh) & ⚡ Upscale 2x (video)",
            "rel_path": r"vae\RelayVSR\relayvsr_flash_vae_x2_fp32.safetensors",
            "url": "https://huggingface.co/spaces",
        },
        {
            "name": "seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
            "category": "Upscaler 4K (SeedVR2 7B Sharp)",
            "used_by": "Upscale ảnh sắc nét SeedVR2",
            "rel_path": r"SEEDVR2\seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "ema_vae_fp16.safetensors",
            "category": "VAE (SeedVR2)",
            "used_by": "Upscale ảnh SeedVR2",
            "rel_path": r"SEEDVR2\ema_vae_fp16.safetensors",
            "url": "https://huggingface.co",
        },
        {
            "name": "face_yolov8n.pt",
            "category": "Detector (YOLO Face)",
            "used_by": "Tự động nhận diện mặt / nhân vật",
            "rel_path": r"ultralytics\bbox\face_yolov8n.pt",
            "url": "https://huggingface.co/Bingsu/adetailer",
        },
    ]
    # Auto-include any additional base_model used by custom/edited styles
    known_names = {s["name"] for s in base_specs}
    for sk, scfg in STUDIO2_STYLES.items():
        bm = str(scfg.get("base_model", "")).strip()
        if not bm or bm in known_names:
            continue
        known_names.add(bm)
        arch = scfg.get("arch", "")
        sub_dir = "checkpoints" if arch == "sdxl" else "diffusion_models"
        base_specs.append({
            "name": bm,
            "category": f"Base Model ({arch.upper() if arch else 'Custom'})",
            "used_by": f"Style {scfg.get('label', sk)}",
            "rel_path": f"{sub_dir}\\{bm}",
            "url": f"https://civitai.com/search/models?query={bm.rsplit('.', 1)[0]}",
        })
    custom_links = _load_custom_model_links()
    base_models = []
    for spec in base_specs:
        row = {**spec, **_inspect_model_file(spec["rel_path"]), "link_key": spec["rel_path"]}
        if not row.get("exists"):
            continue
        if spec["rel_path"] in custom_links:
            row["url"] = custom_links[spec["rel_path"]]
        base_models.append(row)

    deleted_keys = _load_deleted_studio2_keys()
    saved_loras = _load_studio2_loras()
    style_loras = []
    deleted_styles = []
    for sk, scfg in STUDIO2_STYLES.items():
        if sk in deleted_keys:
            deleted_styles.append({"key": sk, "label": scfg["label"]})
            continue
        loras_src = saved_loras.get(sk, scfg.get("default_loras", []))
        loras_info = []
        for lr in loras_src:
            if not isinstance(lr, dict) or not lr.get("name"):
                continue
            rel = f"loras\\{lr['name']}"
            info = _inspect_model_file(rel)
            if not info.get("exists"):
                continue
            merged = {
                "name": lr["name"],
                "strength": lr.get("strength", 1.0),
                "enabled": lr.get("enabled", True),
                "url": custom_links.get(rel, f"https://civitai.com/search/models?query={lr['name'].rsplit('.', 1)[0]}"),
                **info,
                "link_key": rel,
            }
            loras_info.append(merged)
        style_loras.append({
            "style_key": sk,
            "style_label": scfg["label"],
            "base_model": scfg.get("base_model", ""),
            "trigger": scfg.get("trigger", "") or "(Không cần)",
            "custom": bool(scfg.get("custom")),
            "loras": loras_info,
        })

    total_base_gb = round(sum(m["size_gb"] for m in base_models), 2)
    return {
        "models_root": str(MODELS_ROOT),
        "total_base_gb": total_base_gb,
        "base_models": base_models,
        "style_loras": style_loras,
        "deleted_styles": deleted_styles,
    }


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data: object, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(path))
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _request_is_local(self) -> bool:
        """Chặn trang web lạ gửi lệnh tới app (CSRF) và tấn công DNS rebinding.
        Chỉ nhận request có Host là máy này, và nếu trình duyệt gửi Origin thì Origin cũng phải là máy này."""
        local = ("127.0.0.1", "localhost", "::1")
        host = urlparse("http://" + (self.headers.get("Host") or "")).hostname or ""
        if host.lower() not in local:
            return False
        origin = self.headers.get("Origin")
        if origin and origin != "null":
            if (urlparse(origin).hostname or "").lower() not in local:
                return False
        elif origin == "null":
            return False
        if (self.headers.get("Sec-Fetch-Site") or "").lower() == "cross-site":
            return False
        return True

    def do_GET(self) -> None:
        if not self._request_is_local():
            return self._send_json({"error": "Forbidden"}, 403)
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._send_file(STATIC_DIR / "index.html")
        if parsed.path == "/donate_qr.jpg":
            return self._send_file(STATIC_DIR / "donate_qr.jpg")
        if parsed.path.startswith("/images/"):
            rel = parsed.path.replace("/images/", "", 1)
            return self._send_file(resolve_gallery_file(rel))
        if parsed.path == "/anima.js":
            return self._send_file(STATIC_DIR / "anima.js")
        if parsed.path == "/api/anima_node_options":
            try:
                return self._send_json(anima_node_options())
            except Exception as e:
                return self._send_json({"error": str(e)}, 502)
        if parsed.path == "/k2ed.js":
            return self._send_file(STATIC_DIR / "k2ed.js")
        if parsed.path.startswith("/api/k2ed/"):
            sub = parsed.path[len("/api/k2ed/"):]
            if ".." in sub:
                return self._send_json({"error": "bad path"}, 400)
            code, ctype, data = anima_proxy("GET", sub, parsed.query, prefix=K2ED_PREFIX)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            if sub.startswith("thumb/"):
                self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path.startswith("/api/anima/"):
            sub = parsed.path[len("/api/anima/"):]
            if ".." in sub:
                return self._send_json({"error": "bad path"}, 400)
            code, ctype, data = anima_proxy("GET", sub, parsed.query)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            if sub.startswith(("thumb/", "scene-thumb/", "outfit-thumb/")):
                self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/api/pixaroma_presets":
            return self._send_json(get_pixaroma_library())
        if parsed.path == "/api/config":
            comfy_ok = False
            gpu_name = ""
            try:
                stats = comfy_get("/system_stats", timeout=3)
                comfy_ok = True
                gpu_name = stats.get("devices", [{}])[0].get("name", "")
            except Exception:
                pass
            return self._send_json({
                "styles": [{"key": k, "label": v["label"]} for k, v in STYLES.items()],
                "aspect_ratios": ASPECT_RATIOS,
                "comfy_online": comfy_ok,
                "gpu": gpu_name,
            })
        if parsed.path == "/api/history":
            qs = parse_qs(parsed.query)
            style_filter = qs.get("style", ["all"])[0]
            ws_filter = qs.get("workspace", ["all"])[0]
            items = [x for x in load_history() if not x.get("private")]
            if ws_filter == "rmbg":
                items = [x for x in items if x.get("workspace") == "rmbg"]
            elif ws_filter == "studio2":
                items = [x for x in items if x.get("workspace") == "studio2"]
            elif ws_filter == "anima":
                items = [x for x in items if x.get("workspace") == "anima"]
            elif ws_filter == "k2ed":
                items = [x for x in items if x.get("workspace") == "k2ed"]
            elif ws_filter == "video":
                items = [x for x in items if x.get("workspace") == "video"]
            elif ws_filter == "edit":
                items = [x for x in items if x.get("workspace") == "edit" or x.get("style_label") == "H3 image (Edit)" or str(x.get("prompt", "")).startswith("[H3 Edit]")]
            elif ws_filter == "create":
                items = [x for x in items if x.get("workspace") not in ("edit", "rmbg", "studio2", "anima", "k2ed") and x.get("style_label") != "H3 image (Edit)" and not str(x.get("prompt", "")).startswith("[H3 Edit]")]
            if style_filter != "all":
                items = [x for x in items if x.get("style") == style_filter]
            return self._send_json({"items": items})
        if parsed.path == "/api/h3_video_config":
            return self._send_json({
                "ratios": list(H3_VIDEO_RATIOS.keys()),
                "durations": list(H3_VIDEO_DURATIONS.keys()),
            })
        if parsed.path == "/api/video_workflows":
            return self._send_json({"workflows": _list_video_workflows()})
        if parsed.path.startswith("/api/video_workflows/"):
            wf_id = parsed.path.split("/api/video_workflows/", 1)[1].strip("/")
            wf = _load_video_workflow(wf_id)
            if not wf:
                return self._send_json({"error": "Không tìm thấy workflow"}, 404)
            g = wf.get("graph") or {}
            obj_info = _get_comfy_object_info(_collect_wf_node_types(g))
            insp = _inspect_video_workflow(g, obj_info)
            return self._send_json({
                "id": wf["id"],
                "name": wf["name"],
                "format": wf.get("format", "api"),
                "created_at": wf.get("created_at", ""),
                "inspection": insp,
            })
        if parsed.path == "/api/civitai_config":
            k = _load_civitai_key()
            return self._send_json({"has_key": bool(k), "masked_key": (k[:4] + "..." + k[-4:]) if len(k) > 8 else ("***" if k else "")})
        if parsed.path == "/api/civitai_search":
            try:
                qs = parse_qs(parsed.query)
                res = _civitai_search(
                    query=qs.get("q", [""])[0],
                    model_type=qs.get("type", ["LORA"])[0],
                    base_model=qs.get("base", [""])[0],
                    sort=qs.get("sort", ["Highest Rated"])[0],
                    page=int(qs.get("page", ["1"])[0] or "1"),
                    cursor=qs.get("cursor", [""])[0],
                    nsfw=False,
                )
                return self._send_json(res)
            except Exception as e:
                return self._send_json({"error": f"Không tìm được trên Civitai: {e}"}, 500)
        if parsed.path.startswith("/api/style_thumb/"):
            sk = re.sub(r"[^a-zA-Z0-9_\-]", "", parsed.path.split("/api/style_thumb/", 1)[1].strip("/"))
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                fp = STYLE_THUMBS_DIR / f"{sk}{ext}"
                if fp.exists():
                    ctype = mimetypes.guess_type(str(fp))[0] or "image/jpeg"
                    data = fp.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        if parsed.path == "/api/studio2_config":
            saved = _load_studio2_loras()
            deleted_keys = _load_deleted_studio2_keys()
            styles_out = []
            for sk, scfg in STUDIO2_STYLES.items():
                if sk in deleted_keys:
                    continue
                thumb_url = ""
                for ext in (".jpg", ".jpeg", ".png", ".webp"):
                    tp = STYLE_THUMBS_DIR / f"{sk}{ext}"
                    if tp.exists():
                        thumb_url = f"/api/style_thumb/{sk}?v={int(tp.stat().st_mtime)}"
                        break
                styles_out.append({
                    "key": sk,
                    "label": scfg["label"],
                    "branch": scfg.get("branch", "real"),
                    "base_model": scfg["base_model"],
                    "loras": saved.get(sk, scfg["default_loras"]),
                    "default_loras": scfg["default_loras"],
                    "trigger": scfg.get("trigger", ""),
                    "custom": bool(scfg.get("custom")),
                    "arch": scfg.get("arch", ""),
                    "hint": scfg.get("hint", ""),
                    "thumb_url": thumb_url,
                })
            return self._send_json({
                "styles": styles_out,
                "base_models": _list_style_bases(),
                "available_loras": _list_available_loras(),
                "aspect_ratios": list(STUDIO2_ASPECT_RATIOS.keys()),
            })
        if parsed.path == "/api/jobs":
            with JOBS_LOCK:
                jobs_list = sorted(JOBS.values(), key=lambda j: j["created_at"], reverse=True)[:50]
            return self._send_json({"jobs": jobs_list})
        if parsed.path == "/api/models_info":
            return self._send_json(build_models_info())
        if parsed.path == "/api/system_stats":
            vm = psutil.virtual_memory()
            cpu = psutil.cpu_percent(interval=None)
            vram_used_gb = 0.0
            vram_total_gb = 0.0
            vram_pct = 0.0
            comfy_ok = False
            try:
                st = comfy_get("/system_stats", timeout=2)
                comfy_ok = True
                dev = st.get("devices", [{}])[0]
                vt = float(dev.get("vram_total", 0))
                vf = float(dev.get("vram_free", 0))
                if vt > 0:
                    vram_total_gb = round(vt / (1024 ** 3), 1)
                    vram_used_gb = round((vt - vf) / (1024 ** 3), 1)
                    vram_pct = round(((vt - vf) / vt) * 100, 1)
            except Exception:
                pass
            return self._send_json({
                "comfy_online": comfy_ok,
                "cpu_percent": round(cpu, 1),
                "ram_used_gb": round(vm.used / (1024 ** 3), 1),
                "ram_total_gb": round(vm.total / (1024 ** 3), 1),
                "ram_percent": round(vm.percent, 1),
                "vram_used_gb": vram_used_gb,
                "vram_total_gb": vram_total_gb,
                "vram_percent": vram_pct,
            })
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if not self._request_is_local():
            return self._send_json({"error": "Forbidden"}, 403)
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"

        if parsed.path.startswith("/api/k2ed/"):
            sub = parsed.path[len("/api/k2ed/"):]
            if sub not in K2ED_POST_OK:
                return self._send_json({"error": "Không hỗ trợ"}, 400)
            code, ctype, data = anima_proxy("POST", sub, "", body, prefix=K2ED_PREFIX)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path.startswith("/api/anima/"):
            sub = parsed.path[len("/api/anima/"):]
            if sub not in ANIMA_POST_OK:
                return self._send_json({"error": "Không hỗ trợ"}, 400)
            fwd_body = body
            if sub == "roll":
                try:
                    pl_roll = json.loads(body.decode("utf-8"))
                    if isinstance(pl_roll, dict):
                        pl_roll["nsfw_level"] = "sfw"
                        fwd_body = json.dumps(pl_roll).encode("utf-8")
                except Exception:
                    pass
            code, ctype, data = anima_proxy("POST", sub, "", fwd_body)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/api/anima_check":
            try:
                pl = json.loads(body.decode("utf-8"))
                return self._send_json(anima_check(str(pl.get("text", "")), "sfw",
                                                   str(pl.get("mode", "check")), bool(pl.get("auto_fix", True))))
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/anima_split_prompt":
            try:
                pl = json.loads(body.decode("utf-8"))
                src_text = str(pl.get("text", "")).strip()
                if not src_text:
                    return self._send_json({"error": "Chưa có prompt để chia 7 dòng"}, 400)
                lines_en = _fast_split_anima_7lines(src_text)
                if not any(lines_en.values()):
                    lines_en["2"] = src_text
                # Parallel fast EN->VI translation (~0.3s total, zero ComfyUI queue wait)
                lines_vi = {str(i): "" for i in range(1, 8)}
                non_empty_keys = [k for k, v in lines_en.items() if v]
                if non_empty_keys:
                    from concurrent.futures import ThreadPoolExecutor, as_completed
                    with ThreadPoolExecutor(max_workers=len(non_empty_keys)) as ex:
                        futs = {ex.submit(_fast_translate_en_vi, lines_en[k]): k for k in non_empty_keys}
                        for fut in as_completed(futs):
                            k = futs[fut]
                            try:
                                tr = fut.result()
                                lines_vi[k] = tr or lines_en[k]
                            except Exception:
                                lines_vi[k] = lines_en[k]
                return self._send_json({"lines_en": lines_en, "lines_vi": lines_vi})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/anima_theme_batch_prompts":
            try:
                pl = json.loads(body.decode("utf-8"))
                theme_vi = str(pl.get("theme_vi", "")).strip()
                if not theme_vi:
                    return self._send_json({"error": "Hãy nhập chủ đề muốn tạo"}, 400)
                pl["nsfw_level"] = "sfw"
                pl["private"] = False
                if pl.get("async"):
                    job_id = str(uuid.uuid4())
                    st_key = str(pl.get("style", "anima_a") or "anima_a").strip()
                    with JOBS_LOCK:
                        JOBS[job_id] = {
                            "id": job_id,
                            "kind": "anima_theme_batch",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": {**pl, "style": st_key, "aspect_ratio": str(pl.get("aspect_ratio", "") or "")},
                        }
                    JOB_QUEUE.put(job_id)
                    return self._send_json({"job_id": job_id, "status": "queued"})
                d = _build_anima_theme_prompts(pl)
                return self._send_json({"theme_en": d["theme_en"], "prompts": d["prompts"]})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/outfit_swap_create":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)

                char_data = str(payload.get("char_data", "")).strip()
                char_fname = str(payload.get("char_filename", "")).strip()
                char_comfy = str(payload.get("char_comfy_path", "")).strip()
                if char_data:
                    char_in = f"web_oc_{uuid.uuid4().hex[:10]}.png"
                    (COMFY_IN / char_in).write_bytes(base64.b64decode(char_data.split(",", 1)[-1]))
                else:
                    src = Path(char_comfy) if char_comfy and Path(char_comfy).exists() else resolve_gallery_file(char_fname)
                    if not src.exists():
                        return self._send_json({"error": "Vui lòng chọn ảnh nhân vật cần thay trang phục"}, 400)
                    char_in = f"web_oc_{uuid.uuid4().hex[:10]}{src.suffix or '.png'}"
                    shutil.copy2(src, COMFY_IN / char_in)

                style_key = str(payload.get("style", "real")).strip()
                base_seed = int(payload.get("seed", random.randint(10000, 900000)))
                garments = payload.get("garments") or []
                hint = str(payload.get("hint", "")).strip()
                count = max(1, min(int(payload.get("count", 1) or 1), 12))

                job_ids = []
                if garments:
                    for idx, g_item in enumerate(garments):
                        g_data = str(g_item.get("data", "") if isinstance(g_item, dict) else g_item).strip()
                        if not g_data:
                            continue
                        g_in = f"web_og_{uuid.uuid4().hex[:10]}.png"
                        (COMFY_IN / g_in).write_bytes(base64.b64decode(g_data.split(",", 1)[-1]))
                        jid = str(uuid.uuid4())
                        with JOBS_LOCK:
                            JOBS[jid] = {
                                "id": jid,
                                "kind": "outfit_swap",
                                "status": "queued",
                                "created_at": time.time(),
                                "params": {
                                    "char_img": char_in,
                                    "garment_img": g_in,
                                    "outfit_desc": "",
                                    "style": style_key,
                                    "seed": base_seed + idx * 17,
                                },
                            }
                        JOB_QUEUE.put(jid)
                        job_ids.append(jid)
                else:
                    if not hint:
                        return self._send_json({"error": "Vui lòng tải ảnh trang phục hoặc nhập gợi ý trang phục"}, 400)
                    variations = _generate_outfit_variations(hint, count)
                    for idx, desc in enumerate(variations):
                        jid = str(uuid.uuid4())
                        with JOBS_LOCK:
                            JOBS[jid] = {
                                "id": jid,
                                "kind": "outfit_swap",
                                "status": "queued",
                                "created_at": time.time(),
                                "params": {
                                    "char_img": char_in,
                                    "garment_img": "",
                                    "outfit_desc": desc,
                                    "style": style_key,
                                    "seed": base_seed + idx * 17,
                                },
                            }
                        JOB_QUEUE.put(jid)
                        job_ids.append(jid)

                return self._send_json({"job_ids": job_ids, "count": len(job_ids), "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/bg_swap_create":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)

                char_data = str(payload.get("char_data", "")).strip()
                char_fname = str(payload.get("char_filename", "")).strip()
                char_comfy = str(payload.get("char_comfy_path", "")).strip()
                before_fn = char_fname
                if char_data:
                    char_in = f"web_bc_{uuid.uuid4().hex[:10]}.png"
                    raw_c = base64.b64decode(char_data.split(",", 1)[-1])
                    (COMFY_IN / char_in).write_bytes(raw_c)
                    before_fn = ""
                else:
                    src = Path(char_comfy) if char_comfy and Path(char_comfy).exists() else resolve_gallery_file(char_fname)
                    if not src.exists():
                        return self._send_json({"error": "Vui lòng chọn ảnh nhân vật cần thay bối cảnh"}, 400)
                    char_in = f"web_bc_{uuid.uuid4().hex[:10]}{src.suffix or '.png'}"
                    shutil.copy2(src, COMFY_IN / char_in)

                style_key = str(payload.get("style", "real")).strip() or "real"
                use_pixaroma = bool(payload.get("use_pixaroma", False))
                aspect_ratio = str(payload.get("aspect_ratio", "auto") or "auto").strip()
                base_seed = int(payload.get("seed", random.randint(10000, 900000)))
                bg_images = payload.get("bg_images") or []
                hint = str(payload.get("hint", "")).strip()
                count = max(1, min(int(payload.get("count", 1) or 1), 12))

                job_ids = []
                if bg_images:
                    for idx, b_item in enumerate(bg_images):
                        b_data = str(b_item.get("data", "") if isinstance(b_item, dict) else b_item).strip()
                        if not b_data:
                            continue
                        b_in = f"web_bg_{uuid.uuid4().hex[:10]}.png"
                        (COMFY_IN / b_in).write_bytes(base64.b64decode(b_data.split(",", 1)[-1]))
                        jid = str(uuid.uuid4())
                        with JOBS_LOCK:
                            JOBS[jid] = {
                                "id": jid,
                                "kind": "bg_swap",
                                "status": "queued",
                                "created_at": time.time(),
                                "params": {
                                    "char_img": char_in,
                                    "before_filename": before_fn,
                                    "bg_img": b_in,
                                    "bg_desc": "",
                                    "style": style_key,
                                    "aspect_ratio": aspect_ratio,
                                    "use_pixaroma": use_pixaroma,
                                    "seed": base_seed + idx * 17,
                                },
                            }
                        JOB_QUEUE.put(jid)
                        job_ids.append(jid)
                else:
                    if not hint:
                        return self._send_json({"error": "Vui lòng tải ảnh bối cảnh hoặc nhập gợi ý bối cảnh"}, 400)
                    variations = _generate_bg_variations(hint, count)
                    for idx, desc in enumerate(variations):
                        jid = str(uuid.uuid4())
                        with JOBS_LOCK:
                            JOBS[jid] = {
                                "id": jid,
                                "kind": "bg_swap",
                                "status": "queued",
                                "created_at": time.time(),
                                "params": {
                                    "char_img": char_in,
                                    "before_filename": before_fn,
                                    "bg_img": "",
                                    "bg_desc": desc,
                                    "style": style_key,
                                    "aspect_ratio": aspect_ratio,
                                    "use_pixaroma": use_pixaroma,
                                    "seed": base_seed + idx * 17,
                                },
                            }
                        JOB_QUEUE.put(jid)
                        job_ids.append(jid)

                return self._send_json({"job_ids": job_ids, "count": len(job_ids), "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/video_workflows/import":
            try:
                payload = json.loads(body.decode("utf-8"))
                name = str(payload.get("name", "")).strip()[:80] or f"Video WF {time.strftime('%H:%M')}"
                raw_wf = payload.get("workflow_json")
                if isinstance(raw_wf, str):
                    raw_wf = json.loads(raw_wf)
                if not isinstance(raw_wf, dict):
                    return self._send_json({"error": "File JSON workflow không hợp lệ"}, 400)
                obj_info = _get_comfy_object_info(_collect_wf_node_types(raw_wf))
                api_graph, wf_fmt, warnings = _convert_ui_workflow_to_api(raw_wf, obj_info)
                if not api_graph:
                    return self._send_json({"error": "Không đọc được node nào trong workflow JSON (hãy thử Export (API) từ ComfyUI)"}, 400)
                wf_id = f"vwf_{uuid.uuid4().hex[:8]}"
                wf_rec = {
                    "id": wf_id,
                    "name": name,
                    "format": wf_fmt,
                    "graph": api_graph,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                _save_video_workflow(wf_rec)
                insp = _inspect_video_workflow(api_graph, obj_info)
                return self._send_json({"id": wf_id, "name": name, "format": wf_fmt, "warnings": warnings, "inspection": insp})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/video_workflows/delete":
            try:
                payload = json.loads(body.decode("utf-8"))
                wf_id = re.sub(r"[^a-zA-Z0-9_\-]", "", str(payload.get("id", "")).strip())
                fp = VIDEO_WF_DIR / f"{wf_id}.json"
                if fp.exists():
                    fp.unlink()
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/video_workflows/run":
            try:
                import base64, copy
                payload = json.loads(body.decode("utf-8"))
                wf_id = str(payload.get("wf_id", "")).strip()
                wf = _load_video_workflow(wf_id)
                if not wf:
                    return self._send_json({"error": "Không tìm thấy workflow"}, 404)
                g = copy.deepcopy(wf.get("graph") or {})
                overrides = payload.get("overrides") or {}
                images_in = payload.get("images") or {}
                seed_random = bool(payload.get("seed_random", True))
                is_private = False

                COMFY_IN.mkdir(parents=True, exist_ok=True)
                for nid, img_obj in images_in.items():
                    if nid not in g or not isinstance(g[nid], dict):
                        continue
                    inps = g[nid].setdefault("inputs", {})
                    if isinstance(img_obj, dict) and img_obj.get("data"):
                        raw = base64.b64decode(str(img_obj["data"]).split(",", 1)[-1])
                        in_name = f"web_vwf_{uuid.uuid4().hex[:10]}.png"
                        (COMFY_IN / in_name).write_bytes(raw)
                        inps[img_obj.get("field") or "image"] = in_name
                    elif isinstance(img_obj, dict) and img_obj.get("filename"):
                        src_f = resolve_gallery_file(str(img_obj["filename"]))
                        if src_f.exists():
                            in_name = f"web_vwf_{uuid.uuid4().hex[:10]}{src_f.suffix or '.png'}"
                            shutil.copy2(src_f, COMFY_IN / in_name)
                            inps[img_obj.get("field") or "image"] = in_name

                prompt_summary, seed_used, ar_txt = _apply_video_wf_overrides(g, overrides, seed_random=seed_random)
                obj_info = _get_comfy_object_info(_collect_wf_node_types(g))
                _sanitize_video_wf_graph(g, obj_info)
                jid = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[jid] = {
                        "id": jid,
                        "kind": "custom_video_wf",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": {
                            "wf_id": wf["id"],
                            "wf_name": wf["name"],
                            "graph": g,
                            "private": is_private,
                            "prompt_summary": prompt_summary,
                            "seed": seed_used,
                            "aspect_ratio": ar_txt,
                            "auto_latent_2x": bool(payload.get("auto_latent_2x", False)),
                        },
                    }
                JOB_QUEUE.put(jid)
                return self._send_json({"job_id": jid, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/style_filter":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                img_data = str(payload.get("image_data", "")).strip()
                fn = str(payload.get("filename", "")).strip()
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                before_fn = ""
                if img_data:
                    raw = base64.b64decode(img_data.split(",", 1)[-1])
                    img_in = f"web_flt_{tag}.png"
                    (COMFY_IN / img_in).write_bytes(raw)
                    # Also save a copy into gallery edit/ so Before/After compare works
                    before_dir = GALLERY_DIR / "edit"
                    before_dir.mkdir(parents=True, exist_ok=True)
                    before_rel = f"edit/before_flt_{tag}.png"
                    (GALLERY_DIR / before_rel).write_bytes(raw)
                    before_fn = before_rel
                elif fn:
                    src_file = resolve_gallery_file(fn)
                    if not src_file.exists():
                        return self._send_json({"error": "Không tìm thấy ảnh gốc"}, 404)
                    img_in = f"web_flt_{tag}{src_file.suffix or '.png'}"
                    shutil.copy(src_file, COMFY_IN / img_in)
                    before_fn = fn
                else:
                    return self._send_json({"error": "Vui lòng chọn ảnh gốc cần áp filter"}, 400)

                style_key = str(payload.get("style", "real")).strip() or "real"
                denoise = max(0.08, min(0.75, float(payload.get("denoise", 0.30) or 0.30)))
                seed = int(payload.get("seed", random.randint(10000, 900000)))
                note = str(payload.get("note", "")).strip()
                loras = payload.get("loras")

                jid = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[jid] = {
                        "id": jid,
                        "kind": "style_filter",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": {
                            "img_name": img_in,
                            "before_filename": before_fn,
                            "style": style_key,
                            "denoise": denoise,
                            "seed": seed,
                            "note": note,
                            "loras": loras,
                        },
                    }
                JOB_QUEUE.put(jid)
                return self._send_json({"job_id": jid, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/char_sheet_create":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                data_url = str(payload.get("image_data", "")).strip()
                fname = str(payload.get("filename", "")).strip()
                comfy_p = str(payload.get("comfy_path", "")).strip()
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                in_name = f"web_cs_{uuid.uuid4().hex[:10]}.png"
                if data_url:
                    raw = base64.b64decode(data_url.split(",", 1)[-1])
                    (COMFY_IN / in_name).write_bytes(raw)
                else:
                    src = Path(comfy_p) if comfy_p and Path(comfy_p).exists() else resolve_gallery_file(fname)
                    if not src.exists():
                        return self._send_json({"error": "Không tìm thấy ảnh nguồn để tạo Sheet"}, 404)
                    in_name = f"web_cs_{uuid.uuid4().hex[:10]}{src.suffix or '.png'}"
                    shutil.copy2(src, COMFY_IN / in_name)
                job_id = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "char_sheet_krea2",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": {
                            "img_name": in_name,
                            "style": str(payload.get("style", "real")),
                            "sheet_type": str(payload.get("sheet_type", "character")),
                            "seed": int(payload.get("seed", random.randint(10000, 900000))),
                        },
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/verify_private_pin":
            return self._send_json({"error": "Chức năng Private đã được tắt"}, 404)

        if parsed.path == "/api/studio2_adv_analyze":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                mode = str(payload.get("mode", "char")).strip()
                data_url = payload.get("data", "")
                user_override = str(payload.get("user_override", "")).strip()
                if not data_url:
                    return self._send_json({"error": "Thiếu dữ liệu ảnh"}, 400)
                raw = base64.b64decode(data_url.split(",", 1)[-1])
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                in_name = f"web_adv_{mode}_{uuid.uuid4().hex[:10]}.png"
                (COMFY_IN / in_name).write_bytes(raw)
                if payload.get("async"):
                    job_id = str(uuid.uuid4())
                    with JOBS_LOCK:
                        JOBS[job_id] = {
                            "id": job_id,
                            "kind": "studio2_adv_analyze",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": {
                                "mode": mode,
                                "in_name": in_name,
                                "user_override": user_override,
                                "style": f"Phân tích ({mode})",
                                "aspect_ratio": "",
                            },
                        }
                    JOB_QUEUE.put(job_id)
                    return self._send_json({"job_id": job_id, "status": "queued", "filename": in_name})
                res = studio2_adv_analyze(mode, in_name, user_override=user_override)
                res["filename"] = in_name
                return self._send_json(res)
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/studio2_adv_build":
            try:
                payload = json.loads(body.decode("utf-8"))
                s2_key = str(payload.get("style", "real")).strip()
                if payload.get("async"):
                    job_id = str(uuid.uuid4())
                    with JOBS_LOCK:
                        JOBS[job_id] = {
                            "id": job_id,
                            "kind": "studio2_adv_build",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": {**payload, "style": s2_key, "aspect_ratio": "Prompt"},
                        }
                    JOB_QUEUE.put(job_id)
                    return self._send_json({"job_id": job_id, "status": "queued"})
                lines = payload.get("lines", {})
                use_pixaroma = bool(payload.get("use_pixaroma", False))
                pixaroma_formula = str(payload.get("pixaroma_formula", "") or "").strip()
                ref_filename = str(payload.get("ref_filename", "") or "").strip()
                idea_text = str(payload.get("idea", "") or "").strip()
                pixaroma_preset_name = str(payload.get("pixaroma_preset_name", "") or "").strip()
                skip_translate = bool(payload.get("skip_translate", False))
                keep_ref_outfit = bool(payload.get("keep_ref_outfit", False))
                has_row_pose = bool(payload.get("has_row_pose", False))
                res = studio2_adv_build(
                    s2_key, lines,
                    use_pixaroma=use_pixaroma,
                    pixaroma_formula=pixaroma_formula,
                    ref_filename=ref_filename,
                    idea_text=idea_text,
                    pixaroma_preset_name=pixaroma_preset_name,
                    skip_translate=skip_translate,
                    keep_ref_outfit=keep_ref_outfit,
                    has_row_pose=has_row_pose,
                )
                return self._send_json(res)
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/clear_jobs":
            with JOBS_LOCK:
                to_del = [jid for jid, j in JOBS.items() if j.get("status") in ("done", "error", "failed", "cancelled")]
                for jid in to_del:
                    JOBS.pop(jid, None)
            return self._send_json({"ok": True, "cleared": len(to_del)})

        if parsed.path == "/api/civitai_save_key":
            try:
                pl = json.loads(body.decode("utf-8"))
                key = str(pl.get("api_key", "") or "").strip()
                CIVITAI_CONFIG_FILE.write_text(json.dumps({"api_key": key}, indent=2), encoding="utf-8")
                return self._send_json({"ok": True, "has_key": bool(key)})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/civitai_download":
            try:
                pl = json.loads(body.decode("utf-8"))
                dl_url = str(pl.get("url", "") or "").strip()
                fname = str(pl.get("filename", "") or "").strip()
                mtype = str(pl.get("model_type", "LORA") or "LORA").strip()
                if not dl_url or not fname:
                    return self._send_json({"error": "Thiếu URL hoặc tên file"}, 400)
                job_id = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "civitai_dl",
                        "status": "queued",
                        "created_at": time.time(),
                        "progress": 0,
                        "step_text": "Chuẩn bị tải...",
                        "params": {"style": mtype, "aspect_ratio": Path(fname).name[:24]},
                    }
                threading.Thread(target=_run_civitai_download_job, args=(job_id, dl_url, fname, mtype), daemon=True).start()
                return self._send_json({"job_id": job_id, "status": "queued", "filename": Path(fname).name})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_save_loras":
            try:
                payload = json.loads(body.decode("utf-8"))
                s2_key = str(payload.get("style", "")).strip()
                loras = payload.get("loras", [])
                if s2_key not in STUDIO2_STYLES or not isinstance(loras, list):
                    return self._send_json({"error": "Dữ liệu không hợp lệ"}, 400)
                saved = _load_studio2_loras()
                saved[s2_key] = loras
                STUDIO2_LORAS_FILE.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_add_style":
            try:
                payload = json.loads(body.decode("utf-8"))
                label = str(payload.get("label", "")).strip()[:60]
                base = str(payload.get("base_model", "")).strip()
                trigger = str(payload.get("trigger", "")).strip()
                if trigger and not trigger.endswith(","):
                    trigger += ","
                trigger = (trigger + " ") if trigger else ""
                loras = payload.get("loras") or []
                if not label:
                    return self._send_json({"error": "Cần đặt tên style"}, 400)
                arch_map = {b["name"]: b["arch"] for b in _list_style_bases()}
                if base not in arch_map:
                    return self._send_json({"error": "Base model không hợp lệ"}, 400)
                hint = str(payload.get("hint", "")).strip()[:300]
                if not isinstance(loras, list):
                    loras = []
                clean = []
                for it in loras[:12]:
                    if isinstance(it, dict) and str(it.get("name", "")).strip():
                        clean.append({"name": str(it["name"]).strip(), "strength": float(it.get("strength", 1.0)),
                                      "enabled": it.get("enabled", True) is not False})
                slug = re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()).strip("_") or "style"
                key, n = f"c_{slug}", 2
                while key in STUDIO2_STYLES:
                    key, n = f"c_{slug}_{n}", n + 1
                branch = str(payload.get("branch", "real")).strip().lower()
                if branch not in ("real", "anime"):
                    branch = "real"
                custom = _load_custom_styles()
                custom[key] = {"label": label, "branch": branch, "base_model": base, "trigger": trigger, "default_loras": clean}
                if arch_map[base]:
                    custom[key]["arch"] = arch_map[base]
                if hint:
                    custom[key]["hint"] = hint
                _save_custom_styles(custom)
                STUDIO2_STYLES[key] = {**custom[key], "custom": True}
                return self._send_json({"ok": True, "key": key})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_duplicate_style":
            try:
                import copy
                payload = json.loads(body.decode("utf-8"))
                src_key = str(payload.get("source_style", "")).strip()
                if src_key not in STUDIO2_STYLES:
                    return self._send_json({"error": "Không tìm thấy style gốc để nhân bản"}, 404)
                src = STUDIO2_STYLES[src_key]
                label = str(payload.get("label", "")).strip()[:60] or f"{src.get('label', src_key)} (Bản sao)"
                slug = re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()).strip("_") or "style"
                key, n = f"c_{slug}", 2
                while key in STUDIO2_STYLES:
                    key, n = f"c_{slug}_{n}", n + 1
                saved_loras = _load_studio2_loras()
                src_loras = saved_loras.get(src_key, src.get("default_loras") or [])
                clean_loras = []
                for it in (src_loras or [])[:12]:
                    if isinstance(it, dict) and str(it.get("name", "")).strip():
                        clean_loras.append({
                            "name": str(it["name"]).strip(),
                            "strength": float(it.get("strength", 1.0)),
                            "enabled": it.get("enabled", True) is not False,
                        })
                new_entry = {
                    "label": label,
                    "branch": src.get("branch", "real"),
                    "base_model": src.get("base_model", ""),
                    "trigger": src.get("trigger", ""),
                    "default_loras": clean_loras,
                }
                for extra_k in ("arch", "hint", "steps", "cfg", "sampler", "scheduler", "negative_prompt", "hires"):
                    if src.get(extra_k) not in (None, ""):
                        new_entry[extra_k] = copy.deepcopy(src[extra_k]) if isinstance(src[extra_k], (dict, list)) else src[extra_k]
                custom = _load_custom_styles()
                custom[key] = new_entry
                _save_custom_styles(custom)
                STUDIO2_STYLES[key] = {**new_entry, "custom": True}
                for ext in (".png", ".jpg", ".jpeg", ".webp"):
                    src_tp = STYLE_THUMBS_DIR / f"{src_key}{ext}"
                    if src_tp.exists():
                        try:
                            shutil.copy2(src_tp, STYLE_THUMBS_DIR / f"{key}{ext}")
                        except Exception:
                            pass
                        break
                return self._send_json({"ok": True, "key": key, "label": label})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_update_style":
            try:
                payload = json.loads(body.decode("utf-8"))
                key = str(payload.get("style", "")).strip()
                if key not in STUDIO2_STYLES:
                    return self._send_json({"error": "Không tìm thấy style"}, 404)
                base = str(payload.get("base_model", STUDIO2_STYLES[key]["base_model"])).strip()
                arch_map = {b["name"]: b["arch"] for b in _list_style_bases()}
                if base not in arch_map:
                    return self._send_json({"error": "Base model / checkpoint không hợp lệ"}, 400)
                label = str(payload.get("label", STUDIO2_STYLES[key]["label"])).strip()[:60] or STUDIO2_STYLES[key]["label"]
                branch = str(payload.get("branch", STUDIO2_STYLES[key].get("branch", "real"))).strip().lower()
                if branch not in ("real", "anime"):
                    branch = "real"
                trigger = str(payload.get("trigger", STUDIO2_STYLES[key].get("trigger", ""))).strip()
                if trigger and not trigger.endswith(","):
                    trigger += ","
                trigger = (trigger + " ") if trigger else ""
                hint = str(payload.get("hint", STUDIO2_STYLES[key].get("hint", ""))).strip()[:300]
                new_arch = arch_map[base]

                STUDIO2_STYLES[key]["label"] = label
                STUDIO2_STYLES[key]["branch"] = branch
                STUDIO2_STYLES[key]["base_model"] = base
                STUDIO2_STYLES[key]["arch"] = new_arch
                STUDIO2_STYLES[key]["trigger"] = trigger
                STUDIO2_STYLES[key]["hint"] = hint

                custom = _load_custom_styles()
                if key in custom and key not in BUILTIN_STUDIO2_KEYS:
                    custom[key].update({"label": label, "branch": branch, "base_model": base, "arch": new_arch, "trigger": trigger, "hint": hint})
                    _save_custom_styles(custom)
                else:
                    ov = _load_studio2_overrides()
                    ov[key] = {"label": label, "branch": branch, "base_model": base, "arch": new_arch, "trigger": trigger, "hint": hint}
                    _save_studio2_overrides(ov)
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_delete_style":
            try:
                payload = json.loads(body.decode("utf-8"))
                key = str(payload.get("style", "")).strip()
                if key not in STUDIO2_STYLES:
                    return self._send_json({"error": "Không tìm thấy style"}, 404)
                deleted = _load_deleted_studio2_keys()
                active_count = sum(1 for k in STUDIO2_STYLES if k not in deleted)
                if active_count <= 1:
                    return self._send_json({"error": "Phải giữ lại ít nhất 1 style"}, 400)
                custom = _load_custom_styles()
                if key in custom and key not in BUILTIN_STUDIO2_KEYS:
                    custom.pop(key, None)
                    _save_custom_styles(custom)
                    STUDIO2_STYLES.pop(key, None)
                    saved = _load_studio2_loras()
                    if key in saved:
                        saved.pop(key)
                        STUDIO2_LORAS_FILE.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
                else:
                    deleted.add(key)
                    _save_deleted_studio2_keys(deleted)
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/studio2_restore_style":
            try:
                payload = json.loads(body.decode("utf-8"))
                key = str(payload.get("style", "")).strip()
                deleted = _load_deleted_studio2_keys()
                if payload.get("all"):
                    deleted.clear()
                elif key in deleted:
                    deleted.discard(key)
                _save_deleted_studio2_keys(deleted)
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/h3_video_build_prompt":
            try:
                params = json.loads(body.decode("utf-8"))
                return self._send_json(h3_video_build_prompt(params))
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/h3_translate_storyboard":
            try:
                params = json.loads(body.decode("utf-8"))
                return self._send_json(h3_translate_storyboard_beats(params.get("beats", []), params.get("eye_life", "")))
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/free_memory":
            return self._send_json(_free_comfy_memory(unload_models=True))

        if parsed.path == "/api/h3_latent_2x_upscale":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)
            job_id = str(uuid.uuid4())
            with JOBS_LOCK:
                JOBS[job_id] = {
                    "id": job_id,
                    "kind": "h3_latent_2x_upscale",
                    "status": "queued",
                    "created_at": time.time(),
                    "params": params,
                }
            JOB_QUEUE.put(job_id)
            return self._send_json({"job_id": job_id, "status": "queued"})

        if parsed.path == "/api/h3_video_upscale":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)
            job_id = str(uuid.uuid4())
            with JOBS_LOCK:
                JOBS[job_id] = {
                    "id": job_id,
                    "kind": "h3_video_upscale",
                    "status": "queued",
                    "created_at": time.time(),
                    "params": params,
                }
            JOB_QUEUE.put(job_id)
            return self._send_json({"job_id": job_id, "status": "queued"})

        if parsed.path == "/api/h3_video_generate":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)
            job_id = str(uuid.uuid4())
            with JOBS_LOCK:
                JOBS[job_id] = {
                    "id": job_id,
                    "kind": "h3_video",
                    "status": "queued",
                    "created_at": time.time(),
                    "params": params,
                }
            JOB_QUEUE.put(job_id)
            return self._send_json({"job_id": job_id, "status": "queued"})

        if parsed.path == "/api/style_thumb_upload":
            # Người dùng tải ảnh lên làm thumbnail cho một style (ghi đè ảnh cũ của style đó)
            try:
                import base64, io
                from PIL import Image, ImageOps
                payload = json.loads(body.decode("utf-8"))
                sk = re.sub(r"[^a-zA-Z0-9_\-]", "", str(payload.get("style_key", "")))
                if not sk or sk not in STUDIO2_STYLES:
                    return self._send_json({"error": "Style không tồn tại"}, 400)
                if payload.get("remove"):
                    for ext in (".jpg", ".jpeg", ".png", ".webp"):
                        (STYLE_THUMBS_DIR / f"{sk}{ext}").unlink(missing_ok=True)
                    return self._send_json({"ok": True, "thumb_url": ""})
                raw_b64 = str(payload.get("image_data", "")).split(",", 1)[-1]
                raw = base64.b64decode(raw_b64)
                if len(raw) > 25 * 1024 * 1024:
                    return self._send_json({"error": "Ảnh quá lớn (tối đa 25 MB)"}, 400)
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
                # Cắt về khung dọc 3:4 giống thẻ style, rộng tối đa 600 px
                im = ImageOps.fit(im, (600, 800), Image.LANCZOS, centering=(0.5, 0.35))
                STYLE_THUMBS_DIR.mkdir(parents=True, exist_ok=True)
                for ext in (".jpeg", ".png", ".webp"):
                    (STYLE_THUMBS_DIR / f"{sk}{ext}").unlink(missing_ok=True)
                out = STYLE_THUMBS_DIR / f"{sk}.jpg"
                im.save(out, "JPEG", quality=88)  # lưu mới, không kèm metadata
                return self._send_json({"ok": True, "thumb_url": f"/api/style_thumb/{sk}?v={int(out.stat().st_mtime * 1000)}"})
            except Exception as e:
                return self._send_json({"error": f"Không đọc được ảnh: {e}"}, 400)

        if parsed.path == "/api/studio2_generate":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)
            job_id = str(uuid.uuid4())
            with JOBS_LOCK:
                JOBS[job_id] = {
                    "id": job_id,
                    "kind": "studio2",
                    "status": "queued",
                    "created_at": time.time(),
                    "params": params,
                }
            JOB_QUEUE.put(job_id)
            return self._send_json({"job_id": job_id, "status": "queued"})

        if parsed.path == "/api/studio2_face_refine":
            return self._send_json({"error": "Chức năng Face Refine đã được tắt"}, 404)

        if parsed.path == "/api/generate":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)

            job_id = str(uuid.uuid4())
            with JOBS_LOCK:
                JOBS[job_id] = {
                    "id": job_id,
                    "status": "queued",
                    "created_at": time.time(),
                    "params": params,
                }
            JOB_QUEUE.put(job_id)
            return self._send_json({"job_id": job_id, "status": "queued"})

        if parsed.path == "/api/generate_batch":
            try:
                params = json.loads(body.decode("utf-8"))
            except Exception:
                return self._send_json({"error": "JSON không hợp lệ"}, 400)

            count = max(1, min(40, int(params.get("count", 4))))
            mode = params.get("mode", "random")
            theme = params.get("theme", "")
            style_mode = params.get("style_mode", "current")
            base_style = params.get("style", "anime_phim")
            ideas = build_batch_ideas(mode, theme, count)
            base_seed = int(params.get("seed", random.randint(10000, 900000)))

            style_keys = list(STYLES.keys())
            queued_ids = []
            for idx, idea_text in enumerate(ideas):
                st_key = style_keys[idx % len(style_keys)] if style_mode == "all" else base_style
                job_id = str(uuid.uuid4())
                job_params = {
                    "style": st_key,
                    "aspect_ratio": params.get("aspect_ratio", "9:16 (Portrait Widescreen)"),
                    "use_ai_prompt": True,
                    "idea": idea_text,
                    "manual_prompt": "",
                    "upscale": bool(params.get("upscale", True)),
                    "upscale_4k": bool(params.get("upscale_4k", False)),
                    "enable_pe": bool(params.get("enable_pe", False)),
                    "no_flowers": bool(params.get("no_flowers", True)),
                    "use_ref": False,
                    "seed": base_seed + idx * 31,
                }
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "status": "queued",
                        "created_at": time.time(),
                        "params": job_params,
                    }
                JOB_QUEUE.put(job_id)
                queued_ids.append(job_id)

            return self._send_json({"queued": len(queued_ids), "job_ids": queued_ids})

        if parsed.path == "/api/rmbg":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                in_name = f"web_rmbg_{tag}.png"
                before_filename = ""
                if payload.get("filename"):
                    src_file = resolve_gallery_file(payload["filename"])
                    if not src_file.exists():
                        return self._send_json({"error": "Không tìm thấy ảnh gốc"}, 404)
                    shutil.copy(src_file, COMFY_IN / in_name)
                    before_filename = payload["filename"]
                elif payload.get("data_url"):
                    raw = base64.b64decode(payload["data_url"].split(",", 1)[-1])
                    (COMFY_IN / in_name).write_bytes(raw)
                    bname = f"orig_rmbg_{tag}.png"
                    (GALLERY_DIR / bname).write_bytes(raw)
                    before_filename = bname
                else:
                    return self._send_json({"error": "Cần chọn ảnh để tách nền"}, 400)

                mask_name = ""
                if payload.get("mask_data_url"):
                    m_raw = base64.b64decode(payload["mask_data_url"].split(",", 1)[-1])
                    mask_name = f"web_rmbg_mask_{tag}.png"
                    (COMFY_IN / mask_name).write_bytes(m_raw)

                job_id = str(uuid.uuid4())
                job_params = {
                    "style": "rmbg",
                    "img_name": in_name,
                    "mask_name": mask_name,
                    "brush_action": str(payload.get("brush_action", "ai_keep") or "ai_keep"),
                    "before_filename": before_filename,
                    "mode": payload.get("mode", "rmbg"),
                    "model": payload.get("model", "RMBG-2.0"),
                    "sensitivity": float(payload.get("sensitivity", 1.0)),
                    "process_res": int(payload.get("process_res", 1024)),
                    "mask_blur": int(payload.get("mask_blur", 0)),
                    "mask_offset": int(payload.get("mask_offset", 0)),
                    "background": payload.get("background", "Alpha"),
                    "background_color": payload.get("background_color", "#ffffff"),
                    "refine_foreground": bool(payload.get("refine_foreground", True)),
                    "invert_output": bool(payload.get("invert_output", False)),
                    "cloth_classes": payload.get("cloth_classes", []),
                    "aspect_ratio": payload.get("background", "Alpha"),
                }
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "rmbg",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": job_params,
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/h3_edit":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                image_names = []
                before_filename = ""

                # images: list of { filename?, data_url? }
                imgs = payload.get("images", [])
                for idx, im in enumerate(imgs[:6]):
                    in_name = f"web_h3_edit_{tag}_{idx}.png"
                    if im.get("filename"):
                        src_file = resolve_gallery_file(im["filename"])
                        if not src_file.exists():
                            return self._send_json({"error": f"Không tìm thấy ảnh: {im['filename']}"}, 404)
                        shutil.copy(src_file, COMFY_IN / in_name)
                        if idx == 0:
                            before_filename = im["filename"]
                    elif im.get("data_url"):
                        raw = base64.b64decode(im["data_url"].split(",", 1)[-1])
                        (COMFY_IN / in_name).write_bytes(raw)
                        if idx == 0:
                            # Save a local copy in GALLERY_DIR so before/after slider works even for uploaded images!
                            bname = f"orig_{tag}.png"
                            (GALLERY_DIR / bname).write_bytes(raw)
                            before_filename = bname
                    else:
                        continue
                    image_names.append(in_name)

                if not image_names:
                    return self._send_json({"error": "Cần ít nhất 1 ảnh (<Picture 1>) để sửa!"}, 400)

                job_id = str(uuid.uuid4())
                job_params = {
                    "style": "h3_image",
                    "image_names": image_names,
                    "before_filename": before_filename,
                    "prompt": payload.get("prompt", ""),
                    "seed": int(payload.get("seed", random.randint(10000, 900000))),
                    "width": int(payload.get("width", 0)),
                    "height": int(payload.get("height", 0)),
                    "aspect_ratio": payload.get("aspect_ratio", "Edit"),
                    "upscale_4k": bool(payload.get("upscale_4k", False)),
                    "enable_pe": bool(payload.get("enable_pe", False)),
                    "force_consistency": bool(payload.get("force_consistency", True)),
                }
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "h3_edit",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": job_params,
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/region_edit":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                image_names = []
                before_filename = ""
                imgs = payload.get("images", [])
                for idx, im in enumerate(imgs[:6]):
                    in_name = f"web_reg_{tag}_{idx}.png"
                    if im.get("filename"):
                        src_file = resolve_gallery_file(im["filename"])
                        if not src_file.exists():
                            return self._send_json({"error": f"Không tìm thấy ảnh: {im['filename']}"}, 404)
                        shutil.copy(src_file, COMFY_IN / in_name)
                        if idx == 0:
                            before_filename = im["filename"]
                    elif im.get("data_url"):
                        raw = base64.b64decode(im["data_url"].split(",", 1)[-1])
                        (COMFY_IN / in_name).write_bytes(raw)
                        if idx == 0:
                            bname = f"orig_{tag}.png"
                            (GALLERY_DIR / bname).write_bytes(raw)
                            before_filename = bname
                    else:
                        continue
                    image_names.append(in_name)

                if not image_names:
                    return self._send_json({"error": "Cần ít nhất ảnh 1 (<Picture 1>) để chỉnh sửa!"}, 400)
                mask_data = str(payload.get("mask_data", "") or "").strip()
                if not mask_data:
                    return self._send_json({"error": "Chưa chọn/tô vùng cần chỉnh sửa!"}, 400)
                instruction = str(payload.get("instruction", "") or "").strip()
                if not instruction:
                    return self._send_json({"error": "Hãy nhập nội dung muốn chỉnh sửa!"}, 400)

                mask_name = f"web_reg_{tag}_mask.png"
                (COMFY_IN / mask_name).write_bytes(base64.b64decode(mask_data.split(",", 1)[-1]))

                job_id = str(uuid.uuid4())
                job_params = {
                    "style": "region_edit",
                    "image_names": image_names,
                    "mask_name": mask_name,
                    "before_filename": before_filename,
                    "instruction": instruction,
                    "feather": int(payload.get("feather", 14) or 14),
                    "seed": int(payload.get("seed", random.randint(10000, 900000))),
                    "aspect_ratio": "Sửa vùng",
                }
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "region_edit",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": job_params,
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/inpaint":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                in_img_name = f"web_inpaint_img_{tag}.png"
                if payload.get("img_data"):
                    raw_img = payload["img_data"].split(",", 1)[-1]
                    (COMFY_IN / in_img_name).write_bytes(base64.b64decode(raw_img))
                else:
                    src_name = payload["filename"]
                    src_file = resolve_gallery_file(src_name)
                    if not src_file.exists():
                        return self._send_json({"error": "Không tìm thấy ảnh gốc"}, 404)
                    shutil.copy(src_file, COMFY_IN / in_img_name)

                in_mask_name = None
                if payload.get("mask_data"):
                    in_mask_name = f"web_inpaint_mask_{tag}.png"
                    raw_mask = payload["mask_data"].split(",", 1)[-1]
                    (COMFY_IN / in_mask_name).write_bytes(base64.b64decode(raw_mask))

                job_id = str(uuid.uuid4())
                job_params = {
                    "img_name": in_img_name,
                    "mask_name": in_mask_name,
                    "style": payload.get("style", "anime_phim"),
                    "fix_prompt": payload.get("fix_prompt", "clean natural hands with five fingers"),
                    "orig_prompt": payload.get("orig_prompt", ""),
                    "denoise": float(payload.get("denoise", 0.55)),
                    "seed": int(payload.get("seed", random.randint(10000, 900000))),
                    "aspect_ratio": payload.get("aspect_ratio", "Edit"),
                    "optimize_prompt": bool(payload.get("optimize_prompt", True)),
                    "upscale_4k": bool(payload.get("upscale_4k", False)),
                }
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "inpaint",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": job_params,
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/cancel_job":
            try:
                payload = json.loads(body.decode("utf-8"))
                target_id = payload.get("job_id")
                cancel_all = bool(payload.get("all", False))
                cancelled = []
                need_interrupt = False
                with JOBS_LOCK:
                    for jid, j in JOBS.items():
                        if (cancel_all or jid == target_id) and j.get("status") in ("queued", "running"):
                            if j.get("status") == "running":
                                need_interrupt = True
                            j["status"] = "cancelled"
                            j["finished_at"] = time.time()
                            cancelled.append(jid)
                if need_interrupt:
                    try:
                        comfy_post("/interrupt", {}, timeout=5)
                    except Exception:
                        pass
                return self._send_json({"cancelled": cancelled})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/refine_face":
            return self._send_json({"error": "Chức năng Face Refine đã được tắt"}, 404)

        if parsed.path == "/api/upscale_4k":
            try:
                payload = json.loads(body.decode("utf-8"))
                src_name = payload["filename"]
                src_file = resolve_gallery_file(src_name)
                if not src_file.exists():
                    return self._send_json({"error": "Không tìm thấy ảnh gốc"}, 404)
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                tag = uuid.uuid4().hex[:10]
                in_name = f"web_4k_src_{tag}.png"
                shutil.copy(src_file, COMFY_IN / in_name)
                job_id = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "upscale_4k",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": {
                            "img_name": in_name,
                            "engine": "seedvr2",
                            "before_filename": src_name,
                            "style": payload.get("style", "anime_phim"),
                            "workspace": payload.get("workspace", ""),
                            "style_label": payload.get("style_label", ""),
                            "private": False,
                            "aspect_ratio": payload.get("aspect_ratio", "4K"),
                            "seed": int(payload.get("seed", 0)),
                            "idea": payload.get("idea", ""),
                            "orig_prompt": payload.get("prompt", ""),
                        },
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/delete_image":
            try:
                payload = json.loads(body.decode("utf-8"))
                ok = delete_history_item(payload.get("id", ""), payload.get("filename", ""))
                return self._send_json({"ok": ok})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/translate_en":
            try:
                payload = json.loads(body.decode("utf-8"))
                src_text = str(payload.get("text", "")).strip()
                target_lang = str(payload.get("target", "en") or "en").strip()
                if not src_text:
                    return self._send_json({"error": "Chưa có nội dung tiếng Việt để dịch"}, 400)
                fast_out = _fast_translate_to(src_text, target_lang=target_lang, source_lang="auto")
                if fast_out:
                    return self._send_json({"translation": fast_out})
                txt = _qwen_generate(
                    "Translate the following Vietnamese AI image prompt description accurately into a clean, natural English AI image prompt. "
                    "Preserve all specific visual details (colors, clothing, framing, pose, setting, lighting). "
                    "Output ONLY the English translation, no explanations.\n\n"
                    f"{src_text}",
                    max_length=400,
                    temperature=0.2,
                )
                return self._send_json({"translation": txt.strip()})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/translate_vi":
            try:
                payload = json.loads(body.decode("utf-8"))
                src_text = str(payload.get("text", "")).strip()
                if not src_text:
                    return self._send_json({"error": "Chưa có nội dung để dịch"}, 400)
                fast_vi = _fast_translate_en_vi(src_text)
                if fast_vi:
                    return self._send_json({"translation": fast_vi})
                g = {
                    "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
                    "20": {
                        "class_type": "TextGenerate",
                        "inputs": {
                            "clip": ["4", 0],
                            "prompt": (
                                "Translate the following AI image prompt accurately into natural, clear Vietnamese. "
                                "Output ONLY the Vietnamese translation, no explanations.\n\n"
                                f"{src_text}"
                            ),
                            "max_length": 400,
                            "sampling_mode": "on",
                            "sampling_mode.temperature": 0.2,
                            "sampling_mode.top_k": 40,
                            "sampling_mode.top_p": 0.9,
                            "sampling_mode.min_p": 0.05,
                            "sampling_mode.repetition_penalty": 1.05,
                            "sampling_mode.seed": random.randint(1, 999999),
                        },
                    },
                    "60": {"class_type": "PreviewAny", "inputs": {"source": ["20", 0]}},
                }
                outs = run_comfy_graph(g)
                txt = ""
                if "60" in outs and "text" in outs["60"]:
                    t = outs["60"]["text"]
                    txt = t[0] if isinstance(t, list) else str(t)
                return self._send_json({"translation": txt.strip()})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/img2prompt" or parsed.path == "/api/pose2prompt":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                data_url = payload.get("data", "")
                if not data_url:
                    return self._send_json({"error": "Thiếu dữ liệu ảnh"}, 400)
                raw = base64.b64decode(data_url.split(",", 1)[-1])
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                is_pose = parsed.path == "/api/pose2prompt"
                in_name = f"web_{'pose' if is_pose else 'i2p'}_{uuid.uuid4().hex[:10]}.png"
                (COMFY_IN / in_name).write_bytes(raw)
                if payload.get("async"):
                    job_id = str(uuid.uuid4())
                    with JOBS_LOCK:
                        JOBS[job_id] = {
                            "id": job_id,
                            "kind": "img2prompt_job",
                            "status": "queued",
                            "created_at": time.time(),
                            "params": {
                                "in_name": in_name,
                                "is_pose": is_pose,
                                "style": "Pose → Prompt" if is_pose else "Img → Prompt",
                                "aspect_ratio": "",
                            },
                        }
                    JOB_QUEUE.put(job_id)
                    return self._send_json({"job_id": job_id, "status": "queued"})
                txt = _run_img2prompt_or_pose(in_name, is_pose)
                return self._send_json({"prompt": txt})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path == "/api/save_model_link":
            try:
                payload = json.loads(body.decode("utf-8"))
                key = str(payload.get("key", "")).strip()
                url = str(payload.get("url", "")).strip()
                if not key:
                    return self._send_json({"error": "Thiếu key model"}, 400)
                links = _load_custom_model_links()
                if url:
                    links[key] = url
                else:
                    links.pop(key, None)
                MODEL_LINKS_FILE.write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8")
                return self._send_json({"ok": True})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/shutdown_all":
            def _shutdown_all():
                time.sleep(0.35)
                try:
                    if COMFY_PROC is not None and COMFY_PROC.poll() is None:
                        COMFY_PROC.terminate()
                except Exception:
                    pass
                try:
                    subprocess.run(
                        [
                            "powershell",
                            "-NoProfile",
                            "-Command",
                            "Get-NetTCPConnection -LocalPort 8188 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }",
                        ],
                        check=False,
                        timeout=8,
                    )
                except Exception:
                    pass
                try:
                    if SERVER_INSTANCE is not None:
                        SERVER_INSTANCE.server_close()
                except Exception:
                    pass
                os._exit(0)
            threading.Thread(target=_shutdown_all, daemon=True).start()
            return self._send_json({"ok": True})

        if parsed.path == "/api/restart_app":
            def _restart_self():
                time.sleep(0.35)
                try:
                    if SERVER_INSTANCE is not None:
                        SERVER_INSTANCE.server_close()
                except Exception:
                    pass
                subprocess.Popen(
                    [sys.executable, "-X", "utf8", str(Path(__file__).resolve())],
                    cwd=str(APP_DIR),
                    creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
                )
                os._exit(0)
            threading.Thread(target=_restart_self, daemon=True).start()
            return self._send_json({"ok": True})

        if parsed.path == "/api/fix_explorer":
            try:
                # SAFE fix: NEVER kill the main Windows Desktop/Taskbar explorer.exe (Shell_TrayWnd)!
                # Only clean up extra windowless zombie explorer.exe processes, then open the output folder cleanly.
                import ctypes
                shell_pid = ctypes.c_ulong(0)
                hwnd = ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None)
                if hwnd:
                    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(shell_pid))
                keep_pid = int(shell_pid.value)
                ps_clean = (
                    f"$keep = {keep_pid}; "
                    "$procs = Get-Process explorer -ErrorAction SilentlyContinue; "
                    "if ($keep -eq 0 -and $procs) { $keep = ($procs | Sort-Object StartTime | Select-Object -First 1).Id }; "
                    "$killed = 0; "
                    "foreach ($p in $procs) { "
                    "  if ($p.Id -ne $keep -and $p.MainWindowHandle -eq 0) { "
                    "    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; $killed++ "
                    "  } "
                    "}; "
                    "Write-Output $killed"
                )
                r = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_clean], capture_output=True, text=True, timeout=8)
                killed = (r.stdout or "0").strip()
                out_dir = COMFY_OUT / "xpai" / "xuong_anh" / "web"
                if out_dir.exists():
                    os.startfile(str(out_dir))
                return self._send_json({"ok": True, "cleaned_zombies": killed, "kept_shell_pid": keep_pid})
            except Exception as e:
                return self._send_json({"error": str(e)}, 500)

        if parsed.path in ("/api/open_path", "/api/open_folder"):
            def _open_in_explorer(p: Path):
                # Use PowerShell Start-Process (ShellExecute in its own clean STA apartment)
                # so Explorer opens visibly in the foreground without spawning windowless zombies.
                p_str = str(p).replace("'", "''")
                if p.is_file():
                    cmd = f"Start-Process 'C:\\Windows\\explorer.exe' -ArgumentList '/select,\"{p_str}\"'"
                else:
                    cmd = f"Start-Process 'C:\\Windows\\explorer.exe' -ArgumentList '\"{p_str}\"'"
                try:
                    subprocess.Popen(
                        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
                        close_fds=True,
                    )
                except Exception:
                    os.startfile(str(p.parent if p.is_file() else p))

            if parsed.path == "/api/open_path":
                try:
                    payload = json.loads(body.decode("utf-8"))
                    target = Path(payload.get("path", "")).resolve()
                    allowed = [MODELS_ROOT.resolve(), APP_DIR.parent.resolve(), GALLERY_DIR.resolve(), COMFY_OUT.resolve(), COMFY_IN.resolve()]
                    if not any(str(target).lower().startswith(str(a).lower()) for a in allowed):
                        return self._send_json({"error": "Đường dẫn không hợp lệ"}, 403)
                    if target.exists():
                        _open_in_explorer(target)
                        return self._send_json({"ok": True})
                    return self._send_json({"error": "File không tồn tại trên máy"}, 404)
                except Exception as e:
                    return self._send_json({"error": str(e)}, 400)

            try:
                payload = json.loads(body.decode("utf-8"))
                comfy_p = payload.get("comfy_path", "")
                target = Path(comfy_p).resolve() if comfy_p and Path(comfy_p).exists() else resolve_gallery_file(payload.get("filename", "")).resolve()
                if not target.exists():
                    return self._send_json({"error": f"Không tìm thấy file: {target}"}, 404)
                _open_in_explorer(target)
                return self._send_json({"ok": True, "path": str(target)})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/upload_ref":
            try:
                payload = json.loads(body.decode("utf-8"))
                import base64
                raw_b64 = payload["data"].split(",", 1)[-1]
                ext = Path(payload.get("name", "ref.png")).suffix or ".png"
                fname = f"web_ref_{uuid.uuid4().hex[:10]}{ext}"
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                (COMFY_IN / fname).write_bytes(base64.b64decode(raw_b64))
                return self._send_json({"filename": fname})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        self.send_error(HTTPStatus.NOT_FOUND)


COMFY_PROC = None


def ensure_comfy_running() -> None:
    global COMFY_PROC
    try:
        comfy_get("/system_stats", timeout=2)
        print(f"ComfyUI is already running on {COMFY_URL}", flush=True)
        return
    except Exception:
        pass
    if not COMFY_PYTHON.exists() or not (COMFY_DIR / "main.py").exists():
        print("ComfyUI executable not found; skipping auto-launch.", flush=True)
        return
    cmd = [
        str(COMFY_PYTHON),
        "-X", "utf8",
        "main.py",
        "--listen", "127.0.0.1",
        "--port", "8188",
        "--enable-manager",
        "--use-ck-attention",
        "--cache-none",
        "--disable-async-offload",
        "--reserve-vram", "1",
    ]
    for cfg in EXTRA_MODEL_PATHS_CONFIGS:
        if cfg and Path(cfg).exists():
            cmd.extend(["--extra-model-paths-config", str(cfg)])
    cmd.extend([
        "--input-directory", str(COMFY_IN),
        "--output-directory", str(COMFY_OUT),
        "--disable-auto-launch",
    ])
    print("Starting ComfyUI on http://127.0.0.1:8188...", flush=True)
    COMFY_PROC = subprocess.Popen(cmd, cwd=str(COMFY_DIR))


SERVER_INSTANCE = None


def main() -> None:
    global SERVER_INSTANCE
    threading.Thread(target=ensure_comfy_running, daemon=True).start()
    t = threading.Thread(target=worker_loop, daemon=True)
    t.start()
    port = 8788
    SERVER_INSTANCE = ThreadingHTTPServer(("127.0.0.1", port), AppHandler)
    print(f"Xuong Anh Krea 2 Web App running at http://127.0.0.1:{port}", flush=True)
    SERVER_INSTANCE.serve_forever()


if __name__ == "__main__":
    if not (APP_DIR / "paths_config.json").exists():
        print("[CẢNH BÁO] Chưa có web_app/paths_config.json. Hãy sao chép paths_config.example.json thành "
              "paths_config.json và điền đường dẫn ComfyUI của máy bạn (xem README, Bước 2).", flush=True)
    main()
