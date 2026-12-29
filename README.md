# AIDraw

AIDraw 是一个 Windows 桌面生图工具。它调用本机 ComfyUI 做文生图和图生图，也可以先用本机 Ollama 改写提示词，再把改写结果提交给 ComfyUI。界面支持连续生成、历史回看和图片缩放。

![AIDraw 界面示例，展示生图设置、生成图片、提示词和历史列表](docs/images/aidraw.png)

## 1. 安装 AIDraw

准备 Git 和 uv。如果尚未安装 uv，在 PowerShell 运行 `winget install --id astral-sh.uv -e`，完成后重新打开终端。[uv 安装说明](https://docs.astral.sh/uv/getting-started/installation/#winget)

```powershell
git clone https://github.com/qimuovo/AIDraw.git
cd AIDraw
uv venv --managed-python --python 3.13
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
```

uv 会在项目中创建 `.venv`，并在缺少 Python 3.13 时下载解释器。界面使用 Python 自带的 Tkinter，图片处理使用 `requirements.txt` 中的 Pillow。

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

### 检查 AIDraw 的本地配置

在 [`aidraw_pkg/config.py`](aidraw_pkg/config.py) 检查本地服务地址和输出目录。

| 设置 | 默认值 |
| --- | --- |
| `OLLAMA` | `http://127.0.0.1:11434` |
| `COMFY` | `http://127.0.0.1:8188` |
| `OUTPUT` | `E:\Comfy-Desktop\ComfyUI-Shared\output\AIDraw` |

如果 ComfyUI 使用了其他端口，修改 `COMFY`。把 `OUTPUT` 改成你实际的 **ComfyUI 输出目录下的 `AIDraw` 子目录**。保存节点由 ComfyUI 写文件，AIDraw 用这个路径读取历史图和打开输出目录。工作流随项目打包，AIDraw 会直接提交给本机 ComfyUI。

## 4. 开始使用

双击 `Start-AIDraw.cmd`，或在项目目录运行 `.\.venv\Scripts\python.exe aidraw.py`。

### 文生图

选择「文生图」，输入关键词或完整提示词，选择尺寸和张数，然后点「开始生图」。例如：`海边小镇，日出，湿润石板路，写实摄影`。默认使用 WinPic，尺寸为 2560 × 1440，采样 10 步。首次验证时可以用 1024 × 1024 和 1 张。

### 文生图 LoRA

1. 把适用于 WinPic / Krea 2 的 LoRA 放进 ComfyUI 的 `models/loras/`，支持子目录。打开「文生图 → LoRA 管理」会自动读取本机 ComfyUI 的列表，新增文件后点「刷新」。离线时扫描共享模型目录，生成前会再次向 ComfyUI 核对文件。
2. 点击每行的「已关」启用，分别输入权重和可选触发词，多个词用逗号分隔。用 ↑ ↓ 调整加载顺序。点击「应用配置」保存，主界面显示生效数量。关闭或权重为 0 时跳过该模型及其自动触发词。
3. 启用的模型从上到下通过 `LoraLoaderModelOnly` 叠加。抽卡和提示词改写完成后，程序把缺少的触发词加到提示词开头。仅文生图生效。列表排除了内置的 Qwen Omni 加速 LoRA，其他文件的架构兼容性需自行确认。
4. 「一键复刻」回填当次的顺序、权重、开关和触发词，不自动出图。编辑区保留自动添加触发词之前的文本。「再来一张」直接复用当次 LoRA 和完整提示词。缺少已启用的文件时，请补回原文件或在管理面板关闭该项。

最近一次手动应用的配置保存在项目下的 `.aidraw/loras.json`。历史记录只保存 LoRA 配置，不复制模型文件。复刻旧记录不会覆盖已保存的默认配置，除非再次点「应用配置」。

### 图生图

1. 切换到「图生图」，点「本地图」多选文件，或在生成历史中选中图片后点「历史图」追加。两种来源可以混用。
2. 按缩略图上的编号写指令，例如 `保留图 1 人物的脸和背景，换上图 2 的外套，采用图 3 的配色。` 拖动缩略图可排序，点右上角 × 可移除。超过 5 张时用左右箭头翻页。
3. 选择尺寸，点「开始生图」。默认按图 1 的比例输出约 1 MP，使用 Qwen Omni 和 8 步 Turbo LoRA。

最多 10 张参考图（含姿势）。每张图独立上传到本机 ComfyUI 的临时目录，原图不变。参考图越多，显存和耗时通常越高，建议先用 2 张测试。

### 摆个姿势（可选）

在「图生图」点「摆个姿势」，选择站立、挥手、叉腰、坐姿、跳跃或回眸。拖动圆点调整关节，点「重置动作」还原当前预设，点「应用姿势」确认。点击动作名可继续编辑，旁边的 × 可关闭姿势。也可以只选姿势，输入人物描述来生成。

启用后，程序将骨架图作为最后一张参考图，给最终提示词追加姿势说明（包括「原样使用」模式）。无需自行编号或安装 ControlNet。模型可能偏离关节位置，建议在指令中写清动作，避免与所选姿势冲突。

### 提示词模板与随机抽卡

- 点「模板」选择示例，或输入名称和正文保存自己的模板。「读取输入框」可读取当前提示词。点「替换输入」或「追加」时再填写 `{主体}`、`{场景}` 等变量。
- 点「随机抽卡」配置服装、场景、动作、表情、镜头和光影。每项可随机、固定第一项或关闭。用顿号或逗号分隔自定义词条。「试抽一次」只做预览，「启用抽卡」后每张重新组合，可变化时避免与上一张完全相同。
- 开启抽卡后先拼接关键词和抽取结果，再按提示词模式处理。选择「原样使用」也可以离线抽卡，无需 Ollama。再次点抽卡按钮可关闭。下次启动保留词库，默认关闭抽卡。

### 提示词改写

| 模式 | 用法 |
| --- | --- |
| 轻微改写 | 调整措辞和词序，保留原有内容与约束。 |
| 适度扩充 | 保持原主体和风格，只补充少量光线、构图等细节。 |
| 按要求改写 | 填写原提示词，再在「改写要求」里输入具体修改，例如「改成阴天，保留构图与主体」。 |
| 原样使用 | 跳过 Ollama，直接把输入交给 ComfyUI。连续生成时仍会更换种子。 |

前三种模式会将 Gemma 生成的提示词直接提交生图，「本轮提示词 JSON」显示实际提交的文本。改写时只向 Gemma 提供同组关键词最近两条提示词，全量历史用于本地查重。

### 批量生成和历史

- 张数填 `0` 会持续生成。点「停止循环」后，当前请求完成即停止提交新任务。
- 历史记录保存在项目根目录的 `history.jsonl`。点一条记录会显示对应图片和实际提示词，提示词可以选中后按 `Ctrl+C` 复制。
- 双击图片可放大查看。滚轮围绕鼠标位置缩放，拖动平移，用左右箭头按钮或键盘方向键翻看历史图。
- 选中历史记录后，点「一键复刻」只回填编辑区，不提交任务。可编辑实际提示词、尺寸、首张种子、参考图和姿势，再点「开始生图」。默认 1 张，清空种子可随机生成，批量时从第二张起随机。
- 复刻时默认「原样使用」并关闭抽卡，避免再次改写或抽卡。姿势说明由姿势控件单独生成。若有原改写要求，切回「按要求改写」即可编辑。
- 「再来一张」沿用所选历史记录的最终提示词和图片参数，仅换种子并直接生成一张。模型、工作流或运行环境改变后，像素结果可能不同。
- 新记录的参考图原文件按内容去重保存在项目下的 `.aidraw/assets/`，删除原文件不会删除这些副本。旧记录若只有文件名，会优先查找输出目录中的同名图，找不到时需手动定位。
- `.aidraw/` 还存有模板和抽卡词库。该目录及 `history.jsonl` 已由 Git 忽略，迁移或备份时请一并保留。
