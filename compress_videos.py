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
    """使用FFmpeg压缩视频文件并添加水印
    
    Args:
        input_path (str): 原始视频文件路径
        output_path (str): 压缩后输出路径
        preset (str): 使用的压缩预设名称（参考config.py）
    """
    preset_config = config.presets[preset]  # 从配置中获取指定预设的参数
    
    # 检查是否启用水印
    use_watermark = False
    if config.watermark['enable'] == 1:
        # 检查水印文件是否存在
        watermark_path = config.watermark['image']
        if not os.path.exists(watermark_path):
            print(f"警告: 水印文件 {watermark_path} 不存在，将跳过添加水印")
        else:
            use_watermark = True
    
    # 构建FFmpeg命令参数列表
    ffmpeg_cmd = ['ffmpeg', '-i', input_path]  # 输入文件
    
    # 添加水印处理
    if use_watermark:
        # 根据配置生成水印位置参数
        position_map = {
            'top-left': f"{config.watermark['margin']}:{config.watermark['margin']}",
            'top-right': f"main_w-overlay_w-{config.watermark['margin']}:{config.watermark['margin']}",
            'bottom-left': f"{config.watermark['margin']}:main_h-overlay_h-{config.watermark['margin']}",
            'bottom-right': f"main_w-overlay_w-{config.watermark['margin']}:main_h-overlay_h-{config.watermark['margin']}",
            'center': f"(main_w-overlay_w)/2:(main_h-overlay_h)/2"
        }
        
        ffmpeg_cmd.extend([
            '-i', watermark_path,  # 水印文件
            '-filter_complex',
            f"[1:v]scale={config.watermark['size']},format=rgba,colorchannelmixer=aa={config.watermark['opacity']}[wm];" +
            f"[0:v][wm]overlay={position_map[config.watermark['position']]}:format=auto,format=yuv420p",
        ])
    
    # 添加视频编码参数
    if config.enable_cuda == 1:
        ffmpeg_cmd.extend([
            '-c:v', preset_config['video']['cuda_codec'],
            '-preset', preset_config['video']['cuda_preset'],
            '-rc', preset_config['video']['rc'],
            '-gpu', str(preset_config['video']['gpu']),
            '-crf', str(preset_config['video']['crf']),
        ])
    else:
        ffmpeg_cmd.extend([
            '-c:v', preset_config['video']['codec'],
            '-preset', preset_config['video']['preset'],
            '-crf', str(preset_config['video']['crf']),
        ])
    
    # 添加音频参数和输出
    ffmpeg_cmd.extend([
        '-c:a', preset_config['audio']['codec'],
        '-b:a', preset_config['audio']['bitrate'],
        '-y', output_path  # 覆盖输出文件（如果存在）
    ])
    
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
    # 使用绝对路径处理目录
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(base_dir, '原视频')  # 原始视频存放目录
    output_dir = os.path.join(base_dir, config.output_dir)  # 输出目录
    
    # 确保目录存在
    if not os.path.exists(input_dir):
        raise FileNotFoundError(f"输入目录不存在: {input_dir}")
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