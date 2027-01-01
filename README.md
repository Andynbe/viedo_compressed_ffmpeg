# 轻映压缩（FFmpeg 视频压缩与水印工具）

面向 Windows 10/11 的本地视频批量压缩与透明水印桌面工具。基于 **FFmpeg 硬件加速引擎** 与 **Python 标准库** 构建，零外部前端框架与重型桌面运行库依赖，双击即可在独立桌面窗口中运行；同时完整保留原有命令行批处理入口。

界面采用**扁平化工业设计风格（遵循 FANUC VI 视觉体系）**，提供浅色与深色双主题，聚焦信息清晰、操作直达与高效批量处理。

---

## 核心特性

- **独立桌面应用，开箱即用**：提供带专用扁平图标的微型原生启动器 `轻映压缩.exe`（并保留 [launch_app.bat](launch_app.bat) 兼容入口），自动探测本机 Python 3.10+ 与 Tkinter（跳过 WindowsApps 占位别名），无黑框以 Edge / Chrome `--app=` 独立窗口打开，仅监听本机 `127.0.0.1` 随机端口，采用同源校验与会话令牌保护。
- **App 内直接选择视频与水印**：
  - 调用 Windows 原生置顶文件/文件夹选择器多选视频（支持 MP4、MOV、AVI、MKV、WebM、FLV、WMV）或批量导入目录，也可一键载入项目 `原视频/` 目录。
  - 自动解析分辨率、帧率、时长、体积与音视频编码；点击任意视频即可在预览舞台加载**真实视频首帧**。
  - 支持随时开关图片水印，自由选用项目 `水印/` 目录或本地任意 PNG / JPG / WebP；提供五方位定位、按视频宽度比例自适应或固定像素宽度、透明度与边距实时调节预览。
- **灵活且安全的输出路径策略**：
  - **原视频同目录生成新文件**：在每个源视频各自文件夹下生成新文件，默认附加可自定义后缀 `_compressed`，列表实时预览完整输出路径。
  - **自定义输出目录**：原生目录选择器指定任意输出位置（默认 `压缩视频/`），可选覆盖模式。
  - **防误覆盖保护**：默认重名自动追加 `_1`、`_2`；源视频与项目目录素材始终受保护；编码先写入独立临时目录并完成流校验后原子发布；任务完成后支持一键打开资源管理器定位文件。
- **深度优化的 FFmpeg 硬件压缩引擎**：
  - **自动实测硬件探测**：启动时实际试编码探测可用后端，按 `NVIDIA NVENC → Intel QSV → AMD AMF → CPU` 自动优选，也可手动切换。
  - **真正的恒定视觉质量控制**：修复旧版 NVENC 传入 `-crf` 失效的问题，采用 `-rc vbr -cq <N> -b:v 0`（并按需开启 `-spatial-aq 1`）、QSV `-global_quality`、AMF `CQP` 与 CPU `-crf`。
  - **全 GPU 管线与预烘焙水印缓存**：纯压缩优先走 CUDA 解码与显存直通（限高缩放启用 `scale_cuda`）；带水印任务使用 Pillow（缺失时自动回退 FFmpeg）按目标尺寸与透明度**预先一次性烘焙透明 PNG 并按条件复用缓存**，优先走 GPU `overlay_cuda`，遇不兼容像素格式自动平滑回退，兼顾速度与 100% 成功率。
  - **智能音频直通与 Web 秒开**：源音频为 AAC 且码率不高于目标值时直接 `-c:a copy` 无损零耗时直通；MP4 自动开启 `-movflags +faststart`。
  - **多任务并发与实时状态推送**：支持 1~3 任务并行，通过 SSE 实时展示进度条、编码倍速、预计剩余时间、压缩率，并支持随时取消单个任务。

---

## 环境要求

| 组件 | 要求说明 |
|---|---|
| 操作系统 | Windows 10 / 11 |
| Python | Python 3.10 及以上版本（需包含标准库 `tkinter`） |
| FFmpeg / FFprobe | 已安装并加入系统 `PATH`（包含 NVENC / QSV / AMF 时自动启用硬件加速） |
| Pillow（可选推荐） | 用于高速预烘焙透明 PNG 水印；未安装时自动回退至 FFmpeg 烘焙 |
| 桌面窗口宿主 | 系统自带 Microsoft Edge（优先）或 Google Chrome，均缺失时自动打开默认浏览器 |

---

## 快速开始

### 1. 检查本地运行环境

在项目目录打开 PowerShell 运行环境自检（不会弹出窗口）：

```powershell
.\launch_app.bat --check
```

确认输出了有效的 Python 解释器、`Tk` 版本以及 `ffmpeg` / `ffprobe` 路径。

### 2. 启动桌面应用

- **推荐方式**：直接双击项目根目录带专用图标的 **`轻映压缩.exe`**（无命令行黑框）。
- **脚本方式**：双击 [launch_app.bat](launch_app.bat)，或在终端运行：

```powershell
python -B app.py
```

> 如修改了启动器或图标，可运行 `python -B launcher/build_launcher.py` 重新生成 `ui/app.ico` 与轻量启动器 `轻映压缩.exe`（使用 Windows 自带 .NET `csc.exe`，无需额外安装 SDK）。
> 如需打包**全内置单文件分发版**（仅一个 `.exe`，内置 Python 运行时、UI、专用图标与 FFmpeg，拷贝到无 Python/FFmpeg 的 Windows 电脑也可直接双击运行），请运行：
>
> ```powershell
> python -B launcher/build_standalone.py        # 全内置单文件版 -> dist/轻映压缩.exe
> python -B launcher/build_standalone.py --lite # 轻量单文件版（不含 FFmpeg，复用系统 PATH）
> ```

> **提示**：项目已通过 [.gitignore](.gitignore) 忽略 `/水印/*` 下的本地素材文件。你可以将常用 PNG 透明水印放入 `水印/` 目录以便在下拉框快速切换；如果在该目录放入 `fanuc徽章+LOGO.png`，桌面端顶部品牌栏将自动显示该横版标识（缺省时自动以纯文本标题展示）。

### 3. 使用流程

1. 在左侧栏选择压缩预设，在左下角查看或手动切换编码引擎。
2. 点击「添加视频文件」「添加文件夹」或「导入默认原视频目录」导入待处理素材。
3. 在「输出设置」中切换**原视频同目录**或**自定义输出目录**，设置文件名后缀与分辨率上限（保持原分辨率 / 1080p / 720p）。
4. 在右侧「图片水印」区开关水印，选择水印图片并拖动滑块实时预览效果。
5. 设置并发任务数（1~3，默认 2），点击右下角「开始压缩」进入任务队列查看实时进度，完成后可点击「打开所在目录」直接定位新文件。

---

## 压缩预设说明

| 预设 | 编码格式 | NVENC 参数 | CPU 参数 | 音频目标 | 推荐场景 |
|---|---|---|---|---|---|
| 极速压缩 `fast` | H.264 | `p4` · `CQ 27` | `veryfast` · `CRF 26` | 128k | 日常批量快速压缩（默认推荐） |
| 均衡高清 `balanced` | H.264 | `p5` · `CQ 23` · AQ | `medium` · `CRF 23` | 128k | 通用分享与高兼容高清输出 |
| 极致小体积 `compact` | HEVC (H.265) | `p5` · `CQ 33` · AQ | `fast` · `CRF 29` | 128k | 优先控制体积与存储空间 |
| 高画质归档 `archive` | H.264 | `p5` · `CQ 18` · AQ | `slow` · `CRF 18` | 192k | 尽量保留画面细节 |

---

## 压缩效率实测参考

测试素材：`2560×1440`、20.015 秒录屏切片（原始大小 3,487,791 B，含 97 kbps AAC 音频），测试环境：NVIDIA GeForce RTX 4070 Laptop GPU + FFmpeg，每组 3 轮中位耗时：

| 测试组 | 中位耗时 | 处理倍速 | 输出体积 | 体积节省 | 音频处理 | SSIM |
|---|---:|---:|---:|---:|---|---:|
| 旧版参数（NVENC `p7` + 水印） | 2.593 s | 7.72x | 1,451,079 B | 58.40% | 重编码 AAC | 0.996117 |
| 新版极速纯压缩 (`fast`) | **1.704 s** | **11.75x** | 2,099,978 B | 39.79% | **AAC 直通** | 0.998421 |
| 新版极速带水印 (`fast`) | **1.999 s** | **10.01x** | 2,108,342 B | 39.55% | **AAC 直通** | 0.998267 |
| 新版均衡高清带水印 (`balanced`) | 2.510 s | 7.97x | 2,954,792 B | 15.28% | **AAC 直通** | **0.998979** |
| 新版极致小体积 (`compact` HEVC) | 2.183 s | 9.17x | **1,407,917 B** | **59.63%** | **AAC 直通** | 0.994331 |

> 实际耗时与压缩率取决于片源码率、画面复杂度与本机显卡性能。

---

## 保留命令行模式

若习惯原有批处理方式，仍可直接编辑 [config.py](config.py) 后运行：

```powershell
python -B compress_videos.py
```

- 兼容原有 `default_preset`（`hd` / `sd`）、`presets`、`enable_cuda`、`watermark`、`output_dir` 配置项。
- 底层自动复用 `core/` 优化引擎（旧配置中的 NVENC `p7 + constqp + crf` 自动映射为高效的 `p5 + vbr + cq`，并自动启用预烘焙水印缓存与 AAC 智能直通）。
- 桌面端界面设置独立运行，不会改写 `config.py`。

---

## 项目结构

```text
ffmpeg/
├── 轻映压缩.exe          # 带专用图标的 Windows 原生无黑框启动器（推荐双击启动）
├── launch_app.bat        # Windows 批处理兼容启动脚本（支持 --check 环境检查）
├── launcher/
│   ├── Launcher.cs       # 原生启动器源码（自动查找 Python 3.10+ 并静默启动）
│   └── build_launcher.py # 生成多尺寸 ui/app.ico 并调用系统 csc.exe 编译启动器
├── app.py                # 桌面应用入口（启动本地服务与独立窗口）
├── server.py             # 本机 HTTP API、SSE 进度推送与原生文件选择器接口
├── compress_videos.py    # 兼容保留的命令行批处理入口
├── config.py             # 命令行模式配置文件
├── core/
│   ├── hardware.py       # 实测硬件编码器与 CUDA 滤镜能力探测
│   ├── probe.py          # FFprobe 视频元数据解析、旋转校正与首帧提取
│   ├── watermark.py      # 透明 PNG 水印预烘焙与缓存复用
│   ├── encoder.py        # 多后端命令构建、智能音频直通、自动降级与原子发布
│   ├── paths.py          # 同目录 / 自定义目录输出规划与防覆盖保护
│   └── queue_manager.py  # 1~3 并发任务队列与实时取消控制
├── ui/
│   ├── index.html        # 桌面端页面结构
│   ├── styles.css        # 扁平化 FANUC VI 样式表（浅色 / 深色双主题）
│   ├── app.js            # 前端交互、SSE 进度监听与实时水印预览
│   ├── icon.svg          # 扁平工业几何应用图标
│   └── scenery.svg       # 水印预览测绘网格参考底图
├── tests/
│   ├── test_core.py      # 核心引擎单元测试
│   ├── test_api.py       # 本地服务 API、并发与 CLI 端到端测试
│   └── benchmark.py      # 可复现的真实视频性能基准脚本
├── 原视频/               # 默认源视频目录
├── 压缩视频/             # 默认输出目录
└── 水印/                 # 本地水印图片目录（已加入 .gitignore）
```

---

## 开发与自测

```powershell
# 运行全部单元测试与 API / CLI 端到端验证
python -B -X utf8 -m unittest discover -s tests -v

# 检查前端脚本语法（可选，需 Node.js）
node --check ui/app.js

# 运行真实视频 20 秒切片性能对比基准（全部输出到临时目录并自动清理）
python -B -X utf8 tests/benchmark.py --runs 3
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
