# Xưởng Ảnh Krea 2 — Portable Web App (No Models Included)

Gói này chỉ chứa mã nguồn Web App, giao diện, workflow ComfyUI và danh sách model cần tải (không bao gồm file model `.safetensors`/`.pt` và không bao gồm ảnh/lịch sử cá nhân).
Phù hợp để clone từ GitHub, tải model theo `MODELS_MANIFEST.json` và chạy ngay.

---

## Hướng dẫn cài đặt nhanh (Cho người dùng & AI Agent)

### Bước 1: Kiểm tra môi trường ComfyUI & Python
1. Máy đích cần có **ComfyUI** đã cài đặt (khuyên dùng bản có `.venv` hoặc `python_embeded`).
2. Python chạy `web_app/server.py` cần có các thư viện:
   ```bash
   pip install aiohttp psutil pillow ultralytics
   ```
3. ComfyUI cần có đủ các custom nodes hỗ trợ các `class_type` sau (nếu thiếu node nào khi chạy, cài qua ComfyUI-Manager):
- `CLIPLoader`
- `CLIPTextEncode`
- `ClothesSegment`
- `ComfySwitchNode`
- `ConditioningZeroOut`
- `EditComposite`
- `EmptyLatentImage`
- `GrowMask`
- `ImageScale`
- `InvertMask`
- `JoinImageWithAlpha`
- `JsonExtractString`
- `KSampler`
- `KSamplerAdvanced`
- `Krea2EditRebalance`
- `LatentUpscaleBy`
- `LoadImage`
- `LoraLoaderModelOnly`
- `MOSSMergePreset`
- `MaskContourFillNode`
- `MiniMaxH3ImageConditioning`
- `ModelSamplingAuraFlow`
- `PreviewAny`
- `PrimitiveBoolean`
- `PrimitiveFloat`
- `PrimitiveInt`
- `PrimitiveStringMultiline`
- `RMBG`
- `RegexMatch`
- `RegexReplace`
- `RelayVSRConditioning`
- `ResolutionSelector`
- `SaveImage`
- `SeedVR2LoadDiTModel`
- `SeedVR2LoadVAEModel`
- `SeedVR2VideoUpscaler`
- `StringConcatenate`
- `TextGenerate`
- `TextGenerateV2`
- `UNETLoader`
- `VAEDecode`
- `VAEEncode`
- `VAELoader`
- `VSRDecode`

### Bước 2: Cấu hình đường dẫn (`web_app/paths_config.json`)
1. Sao chép `web_app/paths_config.example.json` thành `web_app/paths_config.json`.
2. Điền đúng đường dẫn trên máy mới:
   - `comfy_url`: Mặc định `"http://127.0.0.1:8188"`
   - `comfy_dir`: Thư mục gốc ComfyUI (chứa `main.py`)
   - `comfy_python`: File `python.exe` của ComfyUI (dùng để chạy cả `server.py` lẫn tự khởi động ComfyUI)
   - `comfy_input`: Thư mục `input` của ComfyUI
   - `comfy_output`: Thư mục `output` của ComfyUI
   - `models_root`: Thư mục `models` của ComfyUI (nơi chứa `diffusion_models/`, `loras/`, `vae/`, `text_encoders/`, `ultralytics/`, `seedvr2/`, v.v.)
   - `workflow_path`: Giữ `"../workflow/xuong_anh_krea2_api.json"` (hoặc đường dẫn tuyệt đối)
   - `extra_model_paths_configs`: Mảng đường dẫn file `.yaml` nếu dùng `extra_model_paths.yaml`, hoặc để `[]`.

> **Ghi chú cho AI Agent:** Nếu ComfyUI đã chạy sẵn ở `http://127.0.0.1:8188`, `server.py` sẽ tự kết nối trực tiếp mà không cần khởi động lại ComfyUI. Nếu chưa chạy, `server.py` sẽ dùng `comfy_dir` và `comfy_python` trong `paths_config.json` để tự bật ComfyUI.

### Bước 3: Tải Model theo `MODELS_MANIFEST.json`
Mở file `MODELS_MANIFEST.json` ở thư mục gốc của repo:
- Tải toàn bộ danh sách trong `base_models` về đúng vị trí `<models_root>/<rel_path>`.
- Tải toàn bộ hoặc các style bạn muốn dùng trong `styles[].loras` về đúng vị trí `<models_root>/<rel_path>`.
- Ngoài ra, sau khi bật Web App, bạn cũng có thể vào tab **Cài đặt & Model** ngay trên giao diện web để xem trạng thái thiếu/đủ, sửa link tải, hoặc bấm nút tải trực tiếp!

### Bước 4: Khởi chạy App
Chạy file:
```bat
web_app\start_web.bat
```
Hoặc chạy bằng lệnh:
```bash
"<comfy_python>" -X utf8 web_app/server.py
```
Sau đó mở trình duyệt tại: `http://127.0.0.1:8788`
