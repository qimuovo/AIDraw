# AIDraw

AIDraw 是一个在本机运行的 AI 创作工作台。电脑和手机浏览器共用一套图片、素材和任务队列，生成由电脑上的 ComfyUI 和 Ollama 完成。前端采用 Vue 3、TypeScript、Pinia、Tailwind CSS 和 Reka UI，后端采用 FastAPI、SQLAlchemy、Alembic 和 SQLite。

![AIDraw 网页版示例，使用独立的茶壶测试图片](docs/images/aidraw.png)

## 1. 安装和启动

在 Windows 安装 Git、uv、Node.js 22.12 或更新的兼容版本以及 pnpm。项目使用 Python 3.13。首次安装需联网获取依赖。

```powershell
git clone -b refactor/web https://github.com/qimuovo/AIDraw.git
cd AIDraw
.\Build-AIDraw.cmd
.\Start-AIDraw.cmd
```

已有仓库可在对应分支直接运行构建和启动脚本。日常双击 Start-AIDraw.cmd 即可。前端源代码修改后重新构建。

电脑打开 [本机网页](http://localhost:8000)。手机连接同一网络，扫描顶部连接面板的二维码或输入电脑的局域网地址和端口 8000。多网卡环境可用 ipconfig 确认正确地址。

**服务监听 0.0.0.0:8000，没有密码。** 可以访问该端口的设备都能查看、下载、永久删除图片、管理素材和提交任务。移动布局仅隐藏管理入口。请在可信网络使用。程序不会更改防火墙或模型服务的监听地址。

## 2. 配置 Ollama

安装并启动 [Ollama for Windows](https://ollama.com/download/windows)。需要改写提示词时，下载 AIDraw 预设的 [Gemma 4 E4B Heretic Q4](https://ollama.com/igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M)（约 5.3 GB）。

```powershell
ollama pull igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

AIDraw 会通过本地 API 启用思考模式，并从模型的最终回复读取 `{"prompt":"..."}`。只用「原样使用」模式时，可以跳过 Ollama 和 Gemma 的安装。

如果想把 Ollama 模型放到 E 盘，在下载前设置 Windows 用户变量 `OLLAMA_MODELS=E:\Ollama\models`，然后从托盘退出并重新打开 Ollama。[Ollama 模型目录说明](https://docs.ollama.com/windows#changing-model-location)

## 3. 配置 ComfyUI 并下载模型

安装并打开 [Comfy Desktop](https://comfy.org/download)，启动本地 ComfyUI 实例。图生图工作流需要包含 `TextEncodeQwenImage21` 和 `QwenImage21Cache` 的 ComfyUI 版本，项目已在 ComfyUI 0.50.0 验证。

```powershell
Invoke-RestMethod http://127.0.0.1:8188/system_stats
```

在 Comfy Desktop 的设置里找到共享模型目录。手动或便携安装通常使用 `ComfyUI\models`。把下表中的文件放入该目录对应的子目录。只使用一种生成模式时，下载对应的一组文件即可。[ComfyUI 模型目录说明](https://docs.comfy.org/get_started/first_generation)

### 文生图 · WinPic Krea 2 Turbo

| 文件 | 子目录 |
| --- | --- |
| `winpic_int8_1.6.safetensors` · [WinPic v1.6 模型页](https://civitai.red/models/2789796/kera2winpicasianrealism?modelVersionId=3500175) · [归档页](https://civarchive.com/models/2789796?modelVersionId=3500175) | `diffusion_models` |
| [`qwen3vl_4b_fp8_scaled.safetensors`](https://huggingface.co/Comfy-Org/Krea-2/resolve/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors) | `text_encoders` |
| [`qwen_image_vae.safetensors`](https://huggingface.co/Comfy-Org/Krea-2/resolve/main/vae/qwen_image_vae.safetensors) | `vae` |

### 图生图 · Qwen-Image-2.1 Omni Turbo

| 文件 | 子目录 |
| --- | --- |
| [`qwen-image-2.1-step90000-INT8-ConvRot-comfy.safetensors`](https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-Quantized/resolve/main/qwen-image-2.1-step90000-INT8-ConvRot-comfy.safetensors) | `diffusion_models` |
| [`qwen3vl_8b_w4a8.safetensors`](https://huggingface.co/Comfy-Org/Qwen-Image-2.1/resolve/main/text_encoders/qwen3vl_8b_w4a8.safetensors) | `text_encoders` |
| [`qwen_image_2.1_vae_bf16.safetensors`](https://huggingface.co/Comfy-Org/Qwen-Image-2.1/resolve/main/vae/qwen_image_2.1_vae_bf16.safetensors) | `vae` |
| [`chatrlabs-omni-turbo-8step-fp32.safetensors`](https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-LoRA-v0.1/resolve/main/chatrlabs-omni-turbo-8step-fp32.safetensors) | `loras` |

图生图和文生图各自使用配套的编码器与 VAE。默认模型名已写入工作流，下载后请保留文件名。若 ComfyUI 列表还看不到新文件，刷新模型列表或重启当前实例。

## 4. 创作与管理

- 文生图使用 WinPic。输入关键词，选择原样使用、轻微改写、适度扩充或按要求改写。Gemma 只收到同组关键词最近两条文本用于避免重复，本地使用全部历史进行查重。
- 图生图可上传图片，或从画廊选择多张参考图，连同姿势合计最多 10 张。可拖动或使用箭头排序。建议先用两张，例如“保留图 1 的构图，将色调改为图 2 的风格”。默认按第一张比例生成约 1 MP。
- 姿势编辑器提供六种预设。拖动关节后应用，自动追加骨架参考和说明。姿势仅供模型参考。
- 电脑的「素材管理」维护 LoRA、抽卡词库、模板与已保存姿势。模型库按相对文件名手动维护，不扫描目录。首次导入四个本地 LoRA 配置，其他机器请根据实际安装情况修改或关闭。图生图的固定加速模型不参与此列表。
- 创作时可以临时调整 LoRA 的顺序、权重和匹配词，未启用和零权重会跳过。触发词在改写后去重添加。模板可用 {主体} 等变量，抽卡可指定固定词或逐张随机。草稿保存在当前浏览器。
- 任务以单进程串行执行，张数为 0 时连续生成。每生成一张会重新排队。关闭网页不影响服务，停止任务会等待已提交的请求结束。服务重启时未完成的任务标为中断，需手动恢复。
- 点击作品查看提示词和参数，点击放大图标进入全屏浏览。支持滚轮、双指缩放及滑动。复刻只回填参数，默认原样使用和一张。再来一张会直接换种子生成。删除图片会永久移除原文件、缩略图和相应生成记录，其他作品引用该图片的位置会显示缺失。删除 LoRA 配置不会删除模型权重文件。

## 5. 数据与开发

默认生成目录为 `E:\Comfy-Desktop\ComfyUI-Shared\output\AIDraw`，应与 ComfyUI 输出目录下的 AIDraw 子目录一致。可复制 .env.example 为 .env 修改。使用独立输出目录，避免将无关图片纳入管理。

首次运行会执行数据库迁移，读取旧版 history.jsonl 和 .aidraw，导入记录及素材，写入 data/migration.json。缺失的参考图可以重新选择。之后以 data/aidraw.db 为准，不再重新导入已删除记录。请在停服后备份 data 目录和实际生成目录。历史备份、浏览器缓存及 ComfyUI 临时文件不随应用记录删除。

开发时在 backend 目录运行 `uv sync --frozen` 和 `uv run uvicorn app.main:app --port 8000`，在 frontend 目录运行 `pnpm install --frozen-lockfile` 和 `pnpm dev`。Vite 代理 /api，正式环境由 FastAPI 托管 frontend/dist。只启动一个后端进程，避免并行占用 GPU。接口文档位于 /docs，后端测试使用 `uv run python -m pytest`。
