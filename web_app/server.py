import asyncio
import json
import mimetypes
import os
import queue
import random
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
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
HISTORY_FILE = DATA_DIR / "history.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
GALLERY_DIR.mkdir(parents=True, exist_ok=True)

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
    EXTRA_MODEL_PATHS_CONFIGS = [
        r"D:\Comfy-Desktop\model_paths.yaml",
        r"D:\Comfy-Desktop\extra_facerefine.yaml",
    ]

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
    "h3_image": {
        "label": "H3 image",
        "switches": {},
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


def build_seedvr2_upscale_graph(img_name: str, prefix: str, seed: int = 42) -> dict:
    return {
        "401": {"class_type": "LoadImage", "inputs": {"image": img_name}},
        "402": {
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
        },
        "406": {"class_type": "SaveImage", "inputs": {"images": ["404", 0], "filename_prefix": prefix}},
    }


def build_upscale_only_graph(img_name: str, prefix: str) -> dict:
    g = {
        "301": {"class_type": "LoadImage", "inputs": {"image": img_name}},
    }
    attach_relayvsr_4k(g, "301", prefix)
    return g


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
        attach_relayvsr_4k(g, "189", f"{prefix}_4k")
    return g


def build_h3_edit_graph(image_names: list[str], prompt_text: str, seed: int, prefix: str, width: int = 0, height: int = 0, upscale_4k: bool = False, enable_pe: bool = False, force_consistency: bool = True) -> dict:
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
        attach_relayvsr_4k(g, out_node, f"{prefix}_4k")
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

            if job.get("kind") == "upscale_4k":
                engine = params.get("engine", "relayvsr")
                prefix = f"xpai/xuong_anh/web/{style_key}/4k_{engine}_{ts_tag}"
                if engine == "seedvr2":
                    g = build_seedvr2_upscale_graph(params["img_name"], prefix, int(params.get("seed", 42)) or 42)
                else:
                    g = build_upscale_only_graph(params["img_name"], prefix)
                outputs = run_comfy_graph(g, job_id=job_id)
                img_4k = outputs["406"]["images"][0]
                src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                local_4k, _ = save_to_gallery(src_4k, style_key, f"{ts_tag}_4k_{style_key}_{job_id[:8]}.png")
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "style": style_key,
                    "style_label": style_cfg["label"],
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
                src_file = resolve_gallery_file(params["before_filename"])
                (GALLERY_DIR / style_key).mkdir(parents=True, exist_ok=True)
                local_face_name = f"{ts_tag}_face_{style_key}_{job_id[:8]}.png"
                out_file = GALLERY_DIR / style_key / local_face_name
                local_face = f"{style_key}/{local_face_name}"
                n_faces = run_face_refine_on_image(src_file, out_file, int(params.get("seed", 12345)), job_id=job_id, style_key=style_key)
                elapsed = round(time.time() - job["started_at"], 1)
                item = {
                    "id": job_id,
                    "style": style_key,
                    "style_label": style_cfg["label"],
                    "aspect_ratio": params.get("aspect_ratio", "9:16"),
                    "seed": int(params.get("seed", 0)),
                    "use_ai_prompt": False,
                    "idea": params.get("idea", ""),
                    "prompt": f"[Sửa {n_faces} khuôn mặt] {params.get('orig_prompt', '')}".strip(),
                    "filename": local_face,
                    "before_filename": params.get("before_filename", ""),
                    "is_4k": False,
                    "comfy_path": str(out_file),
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
                g = build_rmbg_graph(
                    params["img_name"],
                    params.get("mode", "rmbg"),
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
                mode_label = "Tách trang phục" if params.get("mode") == "clothes" else f"RMBG ({params.get('model', 'RMBG-2.0')})"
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
                    "style_label": "H3 image (Edit)",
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
                    attach_relayvsr_4k(g, "10", f"{prefix}_4k")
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
                attach_relayvsr_4k(g, src_4k_node, f"xpai/xuong_anh/web/{style_key}/4k_{style_key}_{ts_tag}")

            outputs = run_comfy_graph(g, job_id=job_id)
            img_info = outputs["11"]["images"][0]
            src_path = COMFY_OUT / img_info.get("subfolder", "") / img_info["filename"]

            local_name, _ = save_to_gallery(src_path, style_key, f"{ts_tag}_{style_key}_{job_id[:8]}.png")

            before_name = ""
            if use_4k and "406" in outputs:
                img_4k = outputs["406"]["images"][0]
                src_4k = COMFY_OUT / img_4k.get("subfolder", "") / img_4k["filename"]
                local_4k, _ = save_to_gallery(src_4k, style_key, f"{ts_tag}_4k_{style_key}_{job_id[:8]}.png")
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


def build_models_info() -> dict:
    base_specs = [
        {
            "name": "krea-2-turbo.safetensors",
            "category": "UNET (Krea 2)",
            "used_by": "Anime Mix, Thủy mặc, Fantasy Art, Niji Sweet Spot, Anime in real, Sửa mặt",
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
            "category": "VAE (Krea 2 & MOSS)",
            "used_by": "Tất cả style Krea 2 & Mecha_LinhThu_LinhThe",
            "rel_path": r"vae\qwen_image_vae.safetensors",
            "url": "https://huggingface.co/Qwen/Qwen-Image",
        },
        {
            "name": "moss_image_base_int8_convrot.safetensors",
            "category": "UNET Base (MOSS)",
            "used_by": "Mecha_LinhThu_LinhThe",
            "rel_path": r"diffusion_models\moss_image_base_int8_convrot.safetensors",
            "url": "https://huggingface.co/OpenMOSS-Team/MOSS-Image",
        },
        {
            "name": "moss_image_sft_int8_convrot.safetensors",
            "category": "UNET SFT (MOSS)",
            "used_by": "Mecha_LinhThu_LinhThe",
            "rel_path": r"diffusion_models\moss_image_sft_int8_convrot.safetensors",
            "url": "https://huggingface.co/OpenMOSS-Team/MOSS-Image",
        },
        {
            "name": "minimax_h3_image_pruned_w4a8.safetensors",
            "category": "UNET (MiniMax H3)",
            "used_by": "H3 image, Xưởng Edit, Character Sheet, Sửa tay",
            "rel_path": r"diffusion_models\minimax_h3_image_pruned_w4a8.safetensors",
            "url": "https://huggingface.co/MiniMaxAI",
        },
        {
            "name": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
            "category": "CLIP / Text Encoder (MiniMax H3)",
            "used_by": "H3 image & Xưởng Edit",
            "rel_path": r"text_encoders\qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
            "url": "https://huggingface.co/MiniMaxAI",
        },
        {
            "name": "minimax_h3_image_vae_fp16.safetensors",
            "category": "VAE (MiniMax H3)",
            "used_by": "H3 image & Xưởng Edit",
            "rel_path": r"vae\minimax_h3_image_vae_fp16.safetensors",
            "url": "https://huggingface.co/MiniMaxAI",
        },
        {
            "name": "relayvsr_x2_lightx2v_int8_convrot.safetensors",
            "category": "Upscaler 4K (RelayVSR x2)",
            "used_by": "Nút ⚡ 4K trên tất cả ảnh",
            "rel_path": r"diffusion_models\RelayVSR\relayvsr_x2_lightx2v_int8_convrot.safetensors",
            "url": "https://huggingface.co/spaces",
        },
        {
            "name": "relayvsr_flash_vae_x2_fp32.safetensors",
            "category": "VAE (RelayVSR x2)",
            "used_by": "Nút ⚡ 4K (RelayVSR)",
            "rel_path": r"vae\RelayVSR\relayvsr_flash_vae_x2_fp32.safetensors",
            "url": "https://huggingface.co/spaces",
        },
        {
            "name": "seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
            "category": "Upscaler 4K (SeedVR2 7B Sharp)",
            "used_by": "Nút ⚡ 4K (SeedVR2)",
            "rel_path": r"SEEDVR2\seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors",
            "url": "https://huggingface.co/numz/SeedVR2_comfyUI",
        },
        {
            "name": "ema_vae_fp16.safetensors",
            "category": "VAE (SeedVR2)",
            "used_by": "Nút ⚡ 4K (SeedVR2)",
            "rel_path": r"SEEDVR2\ema_vae_fp16.safetensors",
            "url": "https://huggingface.co/numz/SeedVR2_comfyUI",
        },
        {
            "name": "face_yolov8m.pt",
            "category": "Detector (YOLO Face)",
            "used_by": "Nút ✨ Sửa mặt tự động",
            "rel_path": r"ultralytics\bbox\face_yolov8m.pt",
            "url": "https://huggingface.co/Bingsu/adetailer/blob/main/face_yolov8m.pt",
        },
        {
            "name": "fedor_bypass.safetensors",
            "category": "LoRA (Filter Bypass)",
            "used_by": "Tất cả style Krea 2 (Strength 1.0)",
            "rel_path": r"loras\fedor_bypass.safetensors",
            "url": "https://civitai.com/models/2746817/krea2-filter-bypass-fedor",
        },
    ]
    custom_links = _load_custom_model_links()
    base_models = []
    for spec in base_specs:
        row = {**spec, **_inspect_model_file(spec["rel_path"]), "link_key": spec["rel_path"]}
        if spec["rel_path"] in custom_links:
            row["url"] = custom_links[spec["rel_path"]]
        base_models.append(row)

    style_specs = [
        {
            "style_key": "anime_phim",
            "style_label": STYLES["anime_phim"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "(Không cần)",
            "loras": [
                {"name": "krea2-masterpieces-v51.safetensors", "strength": 1.2, "url": "https://civitai.com/search/models?query=krea2-masterpieces"},
                {"name": "Krea_2_zidiusArt_Melancholy_v2.safetensors", "strength": 0.9, "url": "https://civitai.com/search/models?query=zidiusArt%20Melancholy"},
                {"name": "ImpressionismKrea2Raw.safetensors", "strength": 0.8, "url": "https://civitai.com/search/models?query=ImpressionismKrea2Raw"},
            ],
        },
        {
            "style_key": "mecha",
            "style_label": STYLES["mecha"]["label"],
            "base_model": "MOSS Base+SFT → Krea 2 Refiner",
            "trigger": "(Không cần)",
            "loras": [
                {"name": "feverdream-epoch-07.safetensors", "strength": 0.5, "url": "https://civitai.com/search/models?query=feverdream%20moss"},
                {"name": "TJFilmMossV2.safetensors", "strength": 0.7, "url": "https://civitai.com/search/models?query=TJFilmMossV2"},
                {"name": "TJFilmStyleKrea2_V2.safetensors", "strength": 0.9, "url": "https://civitai.com/search/models?query=TJFilmStyleKrea2"},
                {"name": "krea2-Cc-MJ-影视柔光.safetensors", "strength": 0.55, "url": "https://civitai.com/search/models?query=krea2%20Cc%20MJ"},
                {"name": "krea2-Cc-MJ-风格滤镜.safetensors", "strength": 0.8, "url": "https://civitai.com/search/models?query=krea2%20Cc%20MJ"},
            ],
        },
        {
            "style_key": "thuy_mac",
            "style_label": STYLES["thuy_mac"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "(Prefix thủy mặc tự động)",
            "loras": [
                {"name": "inkwash_wheeman.safetensors", "strength": 0.8, "url": "https://civitai.com/search/models?query=inkwash_wheeman"},
            ],
        },
        {
            "style_key": "kiem_troi",
            "style_label": STYLES["kiem_troi"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "(Prefix Fantasy 3D tự động)",
            "loras": [
                {"name": "krea2_qban_chibi_AURORAL-1.0.safetensors", "strength": 1.0, "url": "https://civitai.com/search/models?query=krea2_qban_chibi_AURORAL"},
                {"name": "kok0ya-krea-krea-2-base-epoch-10.safetensors", "strength": 0.8, "url": "https://civitai.com/search/models?query=kok0ya%20krea"},
            ],
        },
        {
            "style_key": "h3_image",
            "style_label": STYLES["h3_image"]["label"],
            "base_model": "MiniMax H3 Image",
            "trigger": "<Picture n> (khi tham chiếu/edit)",
            "loras": [
                {"name": "KOOK-Minimax-H3-image-尘星.safetensors", "strength": 0.8, "url": "https://civitai.com/search/models?query=KOOK-Minimax-H3"},
            ],
        },
        {
            "style_key": "niji_sweet",
            "style_label": STYLES["niji_sweet"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "@NJSW33T",
            "loras": [
                {"name": "Niji_Sweet_Spot_Krea2_v2A.safetensors", "strength": 0.85, "url": "https://civitai.red/images/141178637"},
                {"name": "krea2_koukouya_sytle_c1-st3000.safetensors", "strength": 0.75, "url": "https://civitai.red/images/141178637"},
            ],
        },
        {
            "style_key": "anime_in_real",
            "style_label": STYLES["anime_in_real"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "Kani2reR",
            "loras": [
                {"name": "Krea_2_in_real_krea2_3320272_epoch_20.safetensors", "strength": 0.9, "url": "https://civitai.com/search/models?query=Krea_2_in_real"},
            ],
        },
        {
            "style_key": "horror",
            "style_label": STYLES["horror"]["label"],
            "base_model": "Krea 2 Turbo",
            "trigger": "(Prefix surreal horror tự động + AI prompt riêng)",
            "loras": [
                {"name": "CinematicStaging_DarkMood_Hard_v1.0.safetensors", "strength": 0.6, "url": "https://civitai.com/search/models?query=CinematicStaging_DarkMood"},
                {"name": "krea2-Cc-MJ-影视柔光.safetensors", "strength": 0.6, "url": "https://civitai.com/search/models?query=krea2%20Cc%20MJ"},
            ],
        },
    ]

    style_loras = []
    for sp in style_specs:
        loras_info = []
        for lr in sp["loras"]:
            rel = f"loras\\{lr['name']}"
            info = _inspect_model_file(rel)
            merged = {**lr, **info, "link_key": rel}
            if rel in custom_links:
                merged["url"] = custom_links[rel]
            loras_info.append(merged)
        style_loras.append({**sp, "loras": loras_info})

    total_base_gb = round(sum(m["size_gb"] for m in base_models), 2)
    return {
        "models_root": str(MODELS_ROOT),
        "total_base_gb": total_base_gb,
        "base_models": base_models,
        "style_loras": style_loras,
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

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._send_file(STATIC_DIR / "index.html")
        if parsed.path == "/donate_qr.jpg":
            return self._send_file(STATIC_DIR / "donate_qr.jpg")
        if parsed.path.startswith("/images/"):
            rel = parsed.path.replace("/images/", "", 1)
            return self._send_file(resolve_gallery_file(rel))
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
            items = load_history()
            if ws_filter == "rmbg":
                items = [x for x in items if x.get("workspace") == "rmbg"]
            elif ws_filter == "edit":
                items = [x for x in items if x.get("workspace") == "edit" or x.get("style_label") == "H3 image (Edit)" or str(x.get("prompt", "")).startswith("[H3 Edit]")]
            elif ws_filter == "create":
                items = [x for x in items if x.get("workspace") not in ("edit", "rmbg") and x.get("style_label") != "H3 image (Edit)" and not str(x.get("prompt", "")).startswith("[H3 Edit]")]
            if style_filter != "all":
                items = [x for x in items if x.get("style") == style_filter]
            return self._send_json({"items": items})
        if parsed.path == "/api/jobs":
            with JOBS_LOCK:
                jobs_list = sorted(JOBS.values(), key=lambda j: j["created_at"], reverse=True)[:30]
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
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"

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

                job_id = str(uuid.uuid4())
                job_params = {
                    "style": "rmbg",
                    "img_name": in_name,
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
            try:
                payload = json.loads(body.decode("utf-8"))
                src_name = payload["filename"]
                src_file = resolve_gallery_file(src_name)
                if not src_file.exists():
                    return self._send_json({"error": "Không tìm thấy ảnh gốc"}, 404)
                job_id = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "kind": "refine_face",
                        "status": "queued",
                        "created_at": time.time(),
                        "params": {
                            "before_filename": src_name,
                            "style": payload.get("style", "h3_image"),
                            "aspect_ratio": payload.get("aspect_ratio", "9:16"),
                            "seed": int(payload.get("seed", random.randint(10000, 900000))),
                            "idea": payload.get("idea", ""),
                            "orig_prompt": payload.get("prompt", ""),
                        },
                    }
                JOB_QUEUE.put(job_id)
                return self._send_json({"job_id": job_id, "status": "queued"})
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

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
                            "engine": payload.get("engine", "relayvsr"),
                            "before_filename": src_name,
                            "style": payload.get("style", "anime_phim"),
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

        if parsed.path == "/api/img2prompt":
            try:
                import base64
                payload = json.loads(body.decode("utf-8"))
                data_url = payload.get("data", "")
                if not data_url:
                    return self._send_json({"error": "Thiếu dữ liệu ảnh"}, 400)
                raw = base64.b64decode(data_url.split(",", 1)[-1])
                COMFY_IN.mkdir(parents=True, exist_ok=True)
                in_name = f"web_i2p_{uuid.uuid4().hex[:10]}.png"
                (COMFY_IN / in_name).write_bytes(raw)
                g = {
                    "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "krea2", "device": "default"}},
                    "10": {"class_type": "LoadImage", "inputs": {"image": in_name}},
                    "20": {
                        "class_type": "TextGenerate",
                        "inputs": {
                            "clip": ["4", 0],
                            "image": ["10", 0],
                            "prompt": "Describe this image in one rich, detailed English prompt suitable for an AI image generator. Include subject, appearance, pose, clothing, setting, composition, lighting, camera angle, and artistic style. Output ONLY the prompt text.",
                            "max_length": 360,
                            "sampling_mode": "on",
                            "sampling_mode.temperature": 0.4,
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
                return self._send_json({"prompt": txt.strip()})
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

        if parsed.path == "/api/open_path":
            try:
                payload = json.loads(body.decode("utf-8"))
                target = Path(payload.get("path", "")).resolve()
                allowed = [MODELS_ROOT.resolve(), APP_DIR.parent.resolve(), GALLERY_DIR.resolve()]
                if not any(str(target).lower().startswith(str(a).lower()) for a in allowed):
                    return self._send_json({"error": "Đường dẫn không hợp lệ"}, 403)
                if target.exists():
                    if target.is_file():
                        subprocess.Popen(["explorer", f"/select,{target}"])
                    else:
                        subprocess.Popen(["explorer", str(target)])
                    return self._send_json({"ok": True})
                return self._send_json({"error": "File không tồn tại trên máy"}, 404)
            except Exception as e:
                return self._send_json({"error": str(e)}, 400)

        if parsed.path == "/api/open_folder":
            try:
                import ctypes
                payload = json.loads(body.decode("utf-8"))
                comfy_p = payload.get("comfy_path", "")
                fname = Path(payload.get("filename", "")).name
                target = Path(comfy_p) if comfy_p and Path(comfy_p).exists() else resolve_gallery_file(payload.get("filename", ""))
                if not target.exists():
                    return self._send_json({"error": f"Không tìm thấy file: {target}"}, 404)
                rc = ctypes.windll.shell32.ShellExecuteW(None, "open", "explorer.exe", f'/select,"{target}"', None, 1)
                if rc <= 32:
                    ctypes.windll.shell32.ShellExecuteW(None, "open", str(target.parent), None, None, 1)
                return self._send_json({"ok": True, "path": str(target), "rc": rc})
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
    main()
