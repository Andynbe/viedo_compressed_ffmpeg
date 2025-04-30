# FFmpeg视频压缩加水印工具

## 环境要求
- Windows 10/11 操作系统
- Python 3.6+
- FFmpeg (需预先安装)

---

## 功能特性
1. 视频压缩功能
   - 支持多种压缩预设(HD/SD)
   - 保持原始分辨率
   - 支持MP4/MOV/AVI/MKV格式

2. 水印添加功能
   - 支持PNG透明水印
   - 可配置水印位置/大小/透明度
   - 自动适应不同分辨率视频

---

## 文件结构
```
ffmpeg/
├── 原视频/          # 存放原始视频文件
├── 压缩视频/        # 压缩后视频输出目录 
├── 水印/           # 水印图片存放目录
│   ├── FANUC lOGO-透明底(1).png  # 默认水印文件
│   └── ...其他水印文件
├── config.py        # 压缩和水印参数配置文件
└── compress_videos.py # 主程序
```

---

## 使用步骤
1. 将要处理的视频放入`原视频`目录
2. 将水印图片放入`水印`目录(默认使用FANUC lOGO-透明底(1).png)
3. 运行压缩程序：
```powershell
python compress_videos.py
```
4. 处理后的视频将输出到`压缩视频`目录

---

## 配置说明(config.py)

### 压缩预设
```python
presets = {
    'hd': {  # 高清预设
        'format': 'mp4',
        'video': {
            'codec': 'libx264',
            'crf': 23,  # 质量系数(18-28)
            'preset': 'slow'
        },
        'audio': {
            'codec': 'aac',
            'bitrate': '128k'
        }
    },
    # ...其他预设
}
```

### 水印配置
```python 
watermark = {
    'enable': 1,              # 是否启用水印(1:启用, 0:禁用)
    'image': '水印/FANUC lOGO-透明底(1).png',  # 水印图片路径
    'position': 'bottom-right',  # 位置(top-left/top-right/bottom-left/bottom-right/center)
    'size': '1500:-1',          # 水印大小(宽度1500px，高度自动缩放)
    'opacity': 0.8,             # 透明度(0.0-1.0)
    'margin': 10                # 边距(像素)
}
```

---

## 高级配置

### 修改水印设置
1. 更换水印图片：
   - 将新图片放入`水印`目录
   - 修改config.py中的`image`参数

2. 调整水印位置：
```python
# 可选位置：top-left/top-right/bottom-left/bottom-right/center
watermark['position'] = 'center'  
```

3. 调整水印大小：
```python
# 格式：'宽度:高度'，-1表示保持比例
watermark['size'] = '1200:-1'  # 宽度1200px
```

---

## 注意事项
1. 确保FFmpeg已正确安装并加入系统PATH
2. 原始视频文件名请勿包含特殊字符
3. 水印图片建议使用PNG透明背景
4. 输出视频将保持原始分辨率
5. 建议保留至少20%的磁盘空间