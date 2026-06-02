# 视频压缩配置文件
# 定义不同压缩预设参数和输出目录

# 全局配置
enable_cuda = 1     # 是否启用CUDA加速(1:启用, 0:禁用)
default_preset = 'hd'  # 默认压缩预设名称（参考下方 presets 字典）

# 输出目录配置
output_dir = "压缩视频"  # 压缩后视频的存储目录

# 水印配置
watermark = {
    'enable': 0,              # 是否启用水印(1:启用, 0:禁用)
    'image': '水印/FANUCLOGO.png',  # 水印图片路径
    'position': 'center',     # 水印位置(top-left/top-right/bottom-left/bottom-right/center)
    'size': '1500:-1',             # 水印宽度1500px(约80%屏幕宽度)，高度按比例缩放
    'opacity': 0.1,                 # 水印透明度(0.0-1.0)
    'margin': 10                    # 水印边距(像素)
}

# 视频压缩预设配置
presets = {
    # 高清预设 (HD Quality)
    'hd': {
        'format': 'mp4',      # 输出文件格式
        'video': {
            'codec': 'libx264',  # 默认视频编码器
            'cuda_codec': 'h264_nvenc',  # CUDA加速编码器
            'crf': 23,           # 恒定质量系数 (18-28，值越小质量越高)
            'preset': 'slow',    # 编码速度/质量平衡 (slow质量更好但编码更慢)
            'cuda_preset': 'p7',  # nvenc专用预设(p1-p7, p7质量最好)
            'rc': 'constqp',     # nvenc速率控制模式
            'gpu': 0             # GPU设备编号
        },
        'audio': {
            'codec': 'aac',      # 音频编码器
            'bitrate': '128k'    # 音频比特率 (128kbps)
        }
    },
    
    # 标清预设 (Standard Definition)
    'sd': {
        'format': 'mp4',
        'video': {
            'codec': 'libx265',  # 默认视频编码器
            'cuda_codec': 'hevc_nvenc',  # CUDA加速编码器
            'crf': 28,           # 较高压缩率
            'preset': 'fast',    # 编码速度/质量平衡
            'cuda_preset': 'p7',
            'rc': 'constqp',
            'gpu': 0
        },
        'audio': {
            'codec': 'aac',
            'bitrate': '96k'     # 较低音频比特率 (96kbps)
        }
    }
}