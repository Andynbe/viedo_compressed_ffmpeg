# FFmpeg视频压缩工具使用指南

## 环境要求
- Windows 10/11 操作系统
- Python 3.6+
- FFmpeg (需预先安装)

---

## FFmpeg安装方法

### Windows系统安装
1. 访问[FFmpeg官网](https://ffmpeg.org/)下载最新Windows版本
2. 解压下载的压缩包（如您已有`ffmpeg-master-latest-win64-gpl-shared.rar`可直接解压）
3. 配置环境变量：
   - 右键"此电脑" → 属性 → 高级系统设置 → 环境变量
   - 在Path变量中添加FFmpeg的bin目录路径（如`C:\ffmpeg\bin`）

或使用winget安装：
```powershell
winget install Gyan.FFmpeg
```

验证安装：
```powershell
ffmpeg -version
```

---

## 工具使用说明

### 文件结构
```
ffmpeg/
├── 原视频/          # 存放原始视频文件
├── 压缩视频/        # 压缩后视频输出目录
├── config.py        # 压缩参数配置文件
└── compress_videos.py # 主程序
```

### 使用步骤
1. 将要压缩的视频文件放入`原视频`目录
2. 打开命令行工具，进入项目目录：
```powershell
cd c:\Users\andyy\Desktop\ffmpeg
```
3. 运行压缩程序：
```powershell
python compress_videos.py
```

### 配置说明（config.py）
```python
# 预设参数说明
presets = {
    'hd': {  # 高清预设
        'format': 'mp4',
        'video': {
            'codec': 'libx264',  # 视频编码
            'crf': 23,          # 质量系数(18-28)
            'preset': 'slow'    # 编码速度/质量平衡
        },
        'audio': {
            'codec': 'aac',     # 音频编码
            'bitrate': '128k'   # 音频比特率
        }
    },
    'sd': {  # 标清预设
        'video': {
            'codec': 'libx265',  # 更高效的H.265编码
            'crf': 28,
            'preset': 'fast'
        },
        # ...其他参数同hd预设
    }
}
```

### 高级使用
1. 修改压缩预设：
```python
# 在compress_videos.py第67行修改预设名称
compress_video(input_path, output_path, 'sd')  # 改为'sd'使用标清预设
```

2. 支持视频格式：
- MP4/MOV/AVI/MKV（可扩展）

---

## 注意事项
1. 原始视频文件名请勿包含特殊字符
2. 压缩过程会保持原始分辨率
3. 建议保留至少20%的磁盘空间
4. CRF值说明：
   - 18：近乎无损质量
   - 23：默认推荐值
   - 28：较高压缩率