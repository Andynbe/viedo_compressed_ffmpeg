# 轻映压缩

Windows 本地视频压缩和水印工具。双击 [launch_app.bat](launch_app.bat) 打开独立窗口，或在项目目录运行 `python -B app.py`。应用只监听本机 `127.0.0.1` 的随机端口，优先使用 Edge 应用窗口，其次是 Chrome，最后使用默认浏览器。无需安装前端框架或启动额外服务。

## 环境

- Windows 10/11，Python 3.10 或更新版本，包含 tkinter。启动脚本先检查 Python 3.14 的常用安装位置，再查找其他解释器和启动器。跳过 WindowsApps 占位别名。
- `ffmpeg` 和 `ffprobe` 已加入 PATH。可用 `ffmpeg -version` 和 `ffprobe -version` 检查。
- 建议使用 Pillow。缺少时由 FFmpeg 生成透明 PNG 水印。
- 运行 `./launch_app.bat --check` 可检查实际选中的解释器、Tk 和 FFmpeg 路径，不会打开窗口。
- 硬件加速取决于本机 FFmpeg、驱动和设备。启动时实际试编码 H.264 和 HEVC，顶部徽章显示当前选择。下拉菜单只提供当前预设验证可用的引擎。

## 桌面使用

1. 选压缩预设。点击「添加视频文件」多选，或「添加文件夹」导入该目录第一层的视频。「导入默认原视频目录」读取项目的 `原视频/`。支持 MP4、MOV、AVI、MKV、WebM、FLV 和 WMV。
2. 点击列表中的任一视频，检查源目录、分辨率、帧率、时长、大小和音视频编码。预览区会显示该视频首帧。未导入视频时使用 1920 × 1080 示例画面。
3. 选择项目 `水印/` 中的图片或本地 PNG、JPEG、WebP。设置位置、宽度、不透明度和边距。居中时忽略边距。按比例模式以输出视频宽度为基准，固定像素宽度也会限制在画面内。关闭开关即可纯压缩。
4. 原视频同目录模式为每个源文件单独生成 MP4，默认后缀为 `_compressed`。自定义目录模式默认写到 `压缩视频/`，可用「选择目录」更换。列表中的输出路径会随设置更新。
5. 默认重名时追加 `_1`、`_2`。自定义目录可以允许覆盖已有输出。同批源文件、已导入的视频和项目 `原视频/`、`压缩视频/`、`水印/` 内的已有素材始终受保护。编码先写入目标目录下的独立临时目录，验证后才发布。遇到其他程序抢先创建同名文件时，安全模式会报错并保留已有文件。
6. 选择并发数 1 至 3，默认 2。显存紧张时用 1。点「开始压缩」查看进度、编码倍速、预计剩余时间和当前输出大小。进行中的节省比例按已写入数据估算，完成后按实际字节计算。可逐项取消或在完成后打开资源管理器定位文件。

任务运行中关闭窗口会继续完成本批任务。使用 `app.py` 启动时，窗口关闭且队列空闲约两分钟后服务退出。独立运行 `python -B server.py` 可在控制台看到本机 URL，用 Ctrl+C 结束服务。

## 预设与处理方式

| 预设 | 输出 | NVENC | CPU | 音频目标 |
| --- | --- | --- | --- | --- |
| 极速压缩 fast | H.264 | p4、CQ 27 | veryfast、CRF 26 | 128k |
| 均衡高清 balanced | H.264 | p5、CQ 23 | medium、CRF 23 | 128k |
| 极致小体积 compact | HEVC | p5、CQ 33 | fast、CRF 29 | 128k |
| 高画质归档 archive | H.264 | p5、CQ 18 | slow、CRF 18 | 192k |

- 自动引擎依次尝试 NVENC、QSV、AMF 和 CPU。手动选择时锁定编码引擎，仍允许解码和滤镜回退。NVENC 用 `-rc vbr -cq N -b:v 0`。均衡、紧凑和归档预设在支持时启用空间自适应量化。QSV 用 `-global_quality`，AMF 用 CQP，CPU 用 libx264 或 libx265。
- NVENC 纯压缩优先使用 CUDA 解码和显存直通，限制分辨率时使用 scale_cuda。1080p 和 720p 分别限制在 1920 × 1080、1280 × 720 内，保持比例，不放大小视频。输出尺寸对齐到偶数。
- 水印按目标尺寸和透明度预先生成一次，按源图片、修改时间、尺寸和透明度复用缓存。带透明通道的 GPU 叠加需要平面 YUV。为减少本机 scale_cuda 转换开销，先将解码帧转为 yuv420p，再上传给 overlay_cuda。该路径包含主存传输。遇到滤镜不兼容，保留水印并切换到 CUDA 解码和 CPU overlay，然后尝试软件解码。队列中可展开查看回退原因。
- 取首个有效视频流和首个音频流，忽略封面、字幕和其他音轨。AAC 码率已知且不高于目标时直接复制，否则转为 AAC。无音轨时保持静音。MP4 启用 `+faststart`。输出大小取决于源素材，低码率录屏可能增大。高画质归档仍是有损压缩。
- 本地 API 使用同源检查和会话令牌，供本机窗口使用。前端通过 SSE 接收进度。仅允许访问在应用中选择或从默认目录导入的素材。

## 保留原命令行

在项目目录运行 `python -B compress_videos.py`，按 [config.py](config.py) 的 `default_preset`、`presets`、`enable_cuda`、`watermark`、`output_dir` 处理 `原视频/`。保留 `compress_video(input_path, output_path, preset)`、`hd` 和 `sd`。默认输出保留原文件名，发生冲突时编号。指定单个已有文件作为目标时不覆盖。

原有 `crf` 值在 NVENC 上映射为 CQ。旧配置的 `p7 + constqp` 组合映射为 `p5 + vbr`。关闭 `enable_cuda` 强制 CPU。CLI 的水印宽度取自 `size` 的第一项，例如 `1500:-1`，高度等比缩放。桌面设置独立于 CLI，操作窗口不会改写配置文件。

## 自测

在 PowerShell 中运行以下命令。如已配置可用的 Python，可直接把 `& $py` 换成 `python`。

```powershell
$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
& $py -B -X utf8 -m unittest discover -s tests -v
& $py -B -X utf8 -c "import compress_videos, config; print('OK')"
node --check ui/app.js
& $py -B -X utf8 tests/benchmark.py --runs 3
```

Node 仅用于可选的 JS 语法检查。测试会启动临时服务，验证接口、真实压缩、水印和取消行为。原生选择器使用模拟返回值，独立窗口启动测试检查命令参数。

基准依赖 `原视频/roboguide仿真2.mp4`、`水印/FANUCLOGO.png` 和可用的 NVIDIA NVENC。只读取源文件，截取前 20 秒到系统临时目录。对比旧参数、极速纯压缩、极速水印、均衡水印和 HEVC 水印。带水印组统一使用居中、1500 px 和 10% 不透明度。测试后自动清理。

多次运行时报告中位耗时。计时排除切片、硬件探测和独立校验，新引擎计时包含预烘焙或缓存读取、编码、输出探测及发布。每组首个输出另做 ffprobe、完整解码和 AAC 数据哈希对比。SSIM 使用解码后的切片作参考，带水印组先按同一预烘焙图叠加参考水印。该指标只用于同片段对照，无法代表所有素材的主观画质。
