#!/usr/bin/env python3
"""导出 H5 中的视频帧"""

import h5py
import os
from PIL import Image

output_dir = '/mnt/workspace/videos'
os.makedirs(output_dir, exist_ok=True)

# 打开 step4 文件
h5_path = '/mnt/raw_data/baihu-dataset-untar/食物拾取（胡萝卜）/FOURIER-GR2/食物拾取（胡萝卜）/step4.h5'
files = [f for f in os.listdir(h5_path) if f.endswith('.h5')]
f = h5py.File(os.path.join(h5_path, files[0]), 'r')

cam_name = list(f['cameras'].keys())[0]
print(f'摄像头: {cam_name}')

# 查看 color 数据结构
color = f['cameras'][cam_name]['color']
print(f'color 类型: {type(color)}')

if hasattr(color, 'keys'):
    print(f'color 是 group，包含: {list(color.keys())}')
    # 查看具体结构
    for key in color.keys():
        data = color[key]
        if hasattr(data, 'shape'):
            print(f'  {key}: shape={data.shape}')
else:
    print(f'color shape: {color.shape}')
    # 保存第一帧
    if len(color.shape) == 4:  # (frames, height, width, channels)
        img = Image.fromarray(color[0])
        img.save(f'{output_dir}/frame_00.jpg')
        print(f'已保存 frame_00.jpg')

f.close()
print(f'完成！输出目录: {output_dir}/')
