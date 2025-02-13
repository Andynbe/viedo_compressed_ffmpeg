import os
import subprocess
from pathlib import Path
import config

def load_config():
    """加载并返回视频压缩预设配置
    
    Returns:
        dict: 包含不同压缩预设的配置字典
    """
    return config.presets

def compress_video(input_path, output_path, preset):
    """使用FFmpeg压缩视频文件
    
    Args:
        input_path (str): 原始视频文件路径
        output_path (str): 压缩后输出路径
        preset (str): 使用的压缩预设名称（参考config.py）
    """
    preset_config = config.presets[preset]  # 从配置中获取指定预设的参数
    
    # 构建FFmpeg命令参数列表
    ffmpeg_cmd = [
        'ffmpeg',
        '-i', input_path,  # 输入文件
        '-c:v', preset_config['video']['codec'],  # 视频编码器
        '-crf', str(preset_config['video']['crf']),  # 恒定质量系数（值越小质量越高）
        '-preset', preset_config['video']['preset'],  # 编码速度/质量平衡预设
        '-c:a', preset_config['audio']['codec'],  # 音频编码器
        '-b:a', preset_config['audio']['bitrate'],  # 音频比特率
        '-y', output_path  # 覆盖输出文件（如果存在）
    ]
    
    try:
        subprocess.run(ffmpeg_cmd, check=True)
        print(f"成功压缩: {input_path} -> {output_path}")
    except subprocess.CalledProcessError as e:
        print(f"压缩失败: {input_path} - {e}")  # 输出详细错误信息

def main():
    """主函数，执行视频压缩流程
    
    功能：
    - 设置输入输出目录
    - 创建输出目录（如果不存在）
    - 遍历输入目录中的视频文件
    - 调用压缩函数处理每个视频
    """
    input_dir = '原视频'  # 原始视频存放目录
    output_dir = config.output_dir  # 从配置读取输出目录
    
    # 确保输出目录存在
    Path(output_dir).mkdir(exist_ok=True)
    
    # 遍历输入目录中的所有文件
    for video_file in os.listdir(input_dir):
        # 过滤视频文件（支持格式：mp4/mov/avi/mkv）
        if video_file.lower().endswith(('.mp4', '.mov', '.avi', '.mkv')):
            input_path = os.path.join(input_dir, video_file)  # 构造完整输入路径
            # 生成输出文件名（保留原名+配置中的格式后缀）
            output_name = f"{os.path.splitext(video_file)[0]}.{config.presets['hd']['format']}"
            output_path = os.path.join(output_dir, output_name)  # 构造完整输出路径
            
            # 调用压缩函数，使用hd预设
            compress_video(input_path, output_path, 'hd')

if __name__ == "__main__":
    main()  # 程序入口