# 视频压缩配置文件
# 定义不同压缩预设参数和输出目录

# 输出目录配置
output_dir = "压缩视频"  # 压缩后视频的存储目录

# 视频压缩预设配置
presets = {
    # 高清预设 (HD Quality)
    'hd': {
        'format': 'mp4',      # 输出文件格式
        'video': {
            'codec': 'libx264',  # 视频编码器
            'crf': 23,           # 恒定质量系数 (18-28，值越小质量越高)
            'preset': 'slow'     # 编码速度/质量平衡 (slow质量更好但编码更慢)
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
            'codec': 'libx265',  # 更高效的H.265编码
            'crf': 28,           # 较高压缩率
            'preset': 'fast'     # 更快的编码速度
        },
        'audio': {
            'codec': 'aac',
            'bitrate': '96k'     # 较低音频比特率 (96kbps)
        }
    }
}