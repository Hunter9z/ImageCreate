# Xưởng Ảnh Krea 2 — Portable Web App (No Models Included)

[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-orange)](LICENSE)

Gói này chỉ chứa mã nguồn Web App, giao diện, workflow ComfyUI và danh sách model cần tải (không bao gồm file model `.safetensors`/`.pt` và không bao gồm ảnh/lịch sử cá nhân).
Phù hợp để clone từ GitHub, tải model theo `MODELS_MANIFEST.json` và chạy ngay.

> ⚠️ **Miễn trừ trách nhiệm:** app được cung cấp nguyên trạng, chạy hoàn toàn trên máy của bạn, **không dành cho người dưới 18 tuổi**. Bạn tự chịu trách nhiệm về nội dung mình tạo ra và phải tuân thủ giấy phép của từng model/LoRA/custom node. Đọc toàn văn tại [DISCLAIMER.md](DISCLAIMER.md). Trong app có nút **⚠️ Miễn trừ trách nhiệm** trên thanh tiêu đề, và cửa sổ này tự hiện ở lần mở đầu tiên.

---

## Hướng dẫn cài đặt nhanh (Cho người dùng & AI Agent)

### Bước 1: Kiểm tra môi trường ComfyUI & Python
1. Máy đích cần có **ComfyUI** đã cài đặt (khuyên dùng bản có `.venv` hoặc `python_embeded`).
2. Python chạy `web_app/server.py` cần có các thư viện:
   ```bash
   pip install aiohttp psutil pillow ultralytics
   ```
   *(Tùy chọn)* Cài [Ollama](https://ollama.com) và chạy `ollama pull qwen2.5:7b` để app tự viết/dịch prompt và storyboard. Không có Ollama thì app dùng Qwen trong ComfyUI (chậm hơn) hoặc bạn tự nhập prompt.
3. ComfyUI cần có đủ các custom nodes hỗ trợ các `class_type` sau (nếu thiếu node nào khi chạy, cài qua ComfyUI-Manager):
<details><summary>Danh sách 86 class_type (cũng có trong <code>MODELS_MANIFEST.json</code>)</summary>

- `AILab_Yolo`
- `AnimaV6PromptCheck`
- `AnimaV6PromptGrader`
- `BasicGuider`
- `BasicScheduler`
- `CFGNorm`
- `CLIPLoader`
- `CLIPTextEncode`
- `CheckpointLoaderSimple`
- `ClothesSegment`
- `ComfySwitchNode`
- `ConditioningKrea2Rebalance`
- `ConditioningZeroOut`
- `DenoMiniMaxH3ReferenceImageLoader`
- `DenoMiniMaxH3ReferenceToVideo`
- `DenoMiniMaxH3TiledSampler`
- `DenoPromptText`
- `DenoTextEncoderUnload`
- `DetailerForEach`
- `EditComposite`
- `EmptyLatentImage`
- `FluxKontextMultiReferenceLatentMethod`
- `GrowMask`
- `H3MemoryOptimization`
- `H3SparseAttentionAdvanced`
- `ImageScale`
- `ImageScaleBy`
- `ImageScaleToTotalPixels`
- `InvertMask`
- `JoinImageWithAlpha`
- `JsonExtractString`
- `KSampler`
- `KSamplerAdvanced`
- `KSamplerSelect`
- `Krea2EditGroundedEncode`
- `Krea2EditModelPatch`
- `Krea2EditRebalance`
- `LTXVConcatAVLatent`
- `LTXVSeparateAVLatent`
- `LatentUpscaleBy`
- `LatentUpscaleModelLoader`
- `LayerUtility: ImageScaleByAspectRatio V2`
- `LoadImage`
- `LoraLoader`
- `LoraLoaderModelOnly`
- `MOSSMergePreset`
- `ManualSigmas`
- `MaskContourFillNode`
- `MaskToSEGS`
- `MiniMaxH3ImageConditioning`
- `MiniMaxH3LatentUpscaleWithModel`
- `MiniMaxH3SigmaShift`
- `ModelAttentionBackend`
- `ModelSamplingAuraFlow`
- `PreviewAny`
- `PrimitiveBoolean`
- `PrimitiveFloat`
- `PrimitiveInt`
- `PrimitiveStringMultiline`
- `RMBG`
- `RandomNoise`
- `RegexMatch`
- `RegexReplace`
- `RelayVSRConditioning`
- `ResolutionSelector`
- `SamplerCustomAdvanced`
- `SaveImage`
- `SeedVR2LoadDiTModel`
- `SeedVR2LoadVAEModel`
- `SeedVR2VideoUpscaler`
- `SplitSigmas`
- `StringConcatenate`
- `TextEncodeQwenImageEdit`
- `TextEncodeQwenImageEditPlus`
- `TextGenerate`
- `TextGenerateV2`
- `UNETLoader`
- `VAEDecode`
- `VAEDecodeAudio`
- `VAEEncode`
- `VAEEncodeAudio`
- `VAELoader`
- `VHS_LoadVideo`
- `VHS_VideoCombine`
- `VRAM_Debug`
- `VSRDecode`

</details>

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
Mở file `MODELS_MANIFEST.json` ở thư mục gốc của repo (cập nhật 2026-12-08):
- `base_models`: model của từng xưởng, tổng khoảng 137.4 GB nếu tải hết. **Chỉ cần tải nhóm của xưởng bạn dùng.** Mỗi mục có `used_by` cho biết tính năng nào cần nó.
- `styles[].loras`: LoRA theo từng style (tùy chọn, tải style nào dùng style đó).
- `optional_models`: dùng cho Inpaint, workflow phụ và Custom Workflow.
- Đặt mỗi file vào `<models_root>/<rel_path>`. Một số link Civitai là link tìm kiếm, cần tự chọn đúng phiên bản. Mục nào có `note` thì đọc ghi chú trước khi tải.
- Sau khi bật Web App, tab **Cài đặt & Model** cho biết file nào còn thiếu, sửa link tải, hoặc tải trực tiếp.

| Nhóm | Số file | Dung lượng | File |
|---|---|---|---|
| Krea 2 (tạo ảnh) | 7 | 31.4 GB | `krea2_photographic_turbo_fp8_scaled.safetensors`, `krea-2-turbo.safetensors`, `qwen3vl_4b_int8_convrot.safetensors`, `qwen_image_vae.safetensors`, `krea2_identity_edit_v2.safetensors`, `krea2_identity_edit_v1_2_r64.safetensors`, `face_yolov8n.pt` |
| Anima | 4 | 10.6 GB | `Async's_MIX_ANIMA29B_V1_MODEL.safetensors`, `anima-turbo-v1.2b.safetensors`, `qwen_3_06b_base.safetensors`, `anima-turbo-lora-v0.2.safetensors` |
| Xưởng Edit / Qwen | 3 | 28.7 GB | `qwen_image_edit_2511_fp8mixed.safetensors`, `qwen_2.5_vl_7b_fp8_scaled.safetensors`, `Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors` |
| Xưởng Video | 7 | 53.5 GB | `MiniMax-H3_DenoMix_ref2va_pruned_int8_v3.safetensors`, `qwen3vl_32b_minimax_h3_int8_convrot.safetensors`, `minimax_h3_video_vae_fp16.safetensors`, `minimax_h3_audio_vae_fp32.safetensors`, `minimax_h3_dmd_ref2va_8step_turbo_pruned.safetensors`, `pika_h3_flex_ref2va_v1_avg_rank_55_bf16.safetensors`, `minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors` |
| Upscale | 4 | 13.3 GB | `relayvsr_x2_lightx2v_int8_convrot.safetensors`, `relayvsr_flash_vae_x2_fp32.safetensors`, `seedvr2_ema_7b_sharp_fp8_e4m3fn_mixed_block35_fp16.safetensors`, `ema_vae_fp16.safetensors` |

> `qwen_image_vae.safetensors` (nhóm Krea 2) dùng chung cho cả Anima và Xưởng Edit, nên luôn tải file này.

### Bước 3b (tùy chọn): Cài node cho tab Anima Wardrobe và K2 Editorial
Chỉ cần làm bước này nếu bạn dùng hai tab **Anima Wardrobe** và **K2 Editorial**. Hai node không cần cài thêm thư viện Python.

1. Mở terminal trong thư mục `custom_nodes` của ComfyUI (`<comfy_dir>/custom_nodes`).
2. Tải hai node **từ repo gốc của tác giả**:
   ```bash
   git clone https://github.com/lingdongbudong/Comfyui-Anima-Wardrobe-V6
   git clone https://github.com/lingdongbudong/Comfyui-K2-Editorial
   ```
   Không có Git thì tải ZIP từ hai trang trên (nút **Code → Download ZIP**) rồi giải nén vào `custom_nodes`, giữ đúng tên thư mục.
3. Khởi động lại ComfyUI. App sẽ tự kết nối tới hai node qua ComfyUI.
4. Kiểm tra: mở `http://127.0.0.1:8188/object_info/AnimaV6RandomPrompt`. Nếu trang trả về JSON (không phải `{}`) là đã cài xong.
5. Muốn cập nhật thì chạy `git pull` trong từng thư mục node.

> **Ghi chú cho AI Agent:** chỉ clone từ hai URL gốc ở trên, **không sửa code của node** và không chép node vào repo này. Hai node dùng giấy phép PolyForm Strict 1.0.0 (chỉ dùng cá nhân, phi thương mại, cấm sửa đổi và phân phối lại). Nếu node lỗi, báo cho người dùng để họ liên hệ tác giả.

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

---

## Đổi thumbnail của style

Trong bảng **Chọn Style**, rê chuột lên một thẻ style rồi bấm **🖼️ Đổi ảnh** để chọn ảnh từ máy. Ảnh được tự cắt về khung dọc 3:4 và lưu vào `web_app/data/style_thumbs/<style>.jpg`. Bấm **✕** để xóa thumbnail.

> Nếu bạn cập nhật app bằng `git pull`, hãy sao lưu thư mục `web_app/data/style_thumbs/` trước, vì các ảnh mặc định trong repo có thể ghi đè ảnh bạn đã đổi.

## Thành phần của bên thứ ba

- Repo **không chứa file model nào**. Mỗi model, LoRA trong `MODELS_MANIFEST.json` có giấy phép riêng do tác giả của nó quy định (một số chỉ cho phép dùng phi thương mại). Đọc giấy phép ở trang tải trước khi dùng kết quả cho mục đích thương mại.
- Tab **Anima Wardrobe** và **K2 Editorial** chỉ điều khiển hai custom node của tác giả 灵冻不冻 (lingdongbudong): [Comfyui-Anima-Wardrobe-V6](https://github.com/lingdongbudong/Comfyui-Anima-Wardrobe-V6), [Comfyui-K2-Editorial](https://github.com/lingdongbudong/Comfyui-K2-Editorial). Repo này **không kèm mã của hai node đó**. Cách cài xem ở **Bước 3b**. Hai node dùng giấy phép **PolyForm Strict 1.0.0: chỉ dùng cá nhân, phi thương mại, không được sửa đổi hay phân phối lại**.
- Lời nhắc prompt và storyboard được viết bằng Ollama trên máy (`qwen2.5:7b`) nếu bạn có cài.

## Giấy phép

Mã nguồn của repo này (web app, giao diện, workflow) dùng giấy phép **[PolyForm Noncommercial 1.0.0](LICENSE)**:

- ✅ Được dùng, sửa và chia sẻ lại cho mục đích **cá nhân, học tập, nghiên cứu, sở thích**, và cho tổ chức phi lợi nhuận, trường học.
- ✅ Ảnh và video bạn tạo ra bằng app là của bạn. Giấy phép này không giới hạn chúng. Riêng giấy phép của từng model vẫn áp dụng.
- ❌ **Không được dùng vào mục đích thương mại**: bán lại app, đóng gói vào sản phẩm, dịch vụ hay khóa học có thu phí.
- Khi chia sẻ lại phải giữ nguyên file `LICENSE` cùng dòng `Required Notice`.
- Model, LoRA và custom node của bên thứ ba **không thuộc** giấy phép này (xem mục trên).

Muốn dùng thương mại, hãy liên hệ tác giả qua GitHub.

## Miễn trừ trách nhiệm

Xem [DISCLAIMER.md](DISCLAIMER.md).
