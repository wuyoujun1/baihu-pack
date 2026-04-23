# baihu-pack

[English](#english) | [中文](#中文)

---

## English

Tool for compressing [Baihu robot dataset](https://ai.gitcode.com/openloong/baihu-dataset/blob/main/README.md) H5 files to MKV + HDF5 format.

### Installation

We use [uv](https://github.com/astral-sh/uv) for fast Python package management.

```bash
# Install uv (if you haven't already)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and install dependencies
git clone https://github.com/wuyoujun1/baihu-pack.git
cd baihu-pack
uv sync

# Enable development
uv pip install -e .
```

### Usage

#### baihu-pack

Compress Baihu dataset H5 files to MKV videos + HDF5 joints data.

```bash
# Test on single episode
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --test

# Pack all episodes with 8 workers
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --num-workers 8

# Custom FPS
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --fps 30
```

**Encoding:**
- RGB cameras: H.264 (CRF=16, high quality)
- Depth cameras: FFV1 (lossless, for 16-bit depth data)

**Supported robot types:**
- QINGLOONG: 3 cameras (hand_left, hand_right, head)
- FOURIER-GR2: 2 cameras (head_left, head_right)
- ZY-A2D: 3 cameras + depth (hand_left, hand_right, head, head_depth)

**Input structure:**
```
input_root/{task}/{robot}/*.h5
input_root/{task}/{robot}/{task}/step4.h5/*.h5
```

**Output structure:**
```
output_root/{task}/{robot}/{episode}/*.mkv + joints.h5 + metadata.json
output_root/{task}/{robot}/step4/{episode}/*.mkv + joints.h5 + metadata.json
```

#### export_video.py

Export video frames from H5 files for inspection.

```bash
uv run python export_video.py
```

### Dataset Information

See `docs/` directory for detailed dataset statistics and format documentation.

---

## 中文

用于压缩 [白虎机器人数据集](https://ai.gitcode.com/openloong/baihu-dataset/blob/main/README.md) H5 文件到 MKV + HDF5 格式的工具。

### 安装

我们使用 [uv](https://github.com/astral-sh/uv) 进行快速的 Python 包管理。

```bash
# 安装 uv（如果还没有安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 克隆并安装依赖
git clone https://github.com/wuyoujun1/baihu-pack.git
cd baihu-pack
uv sync

# 启用开发模式
uv pip install -e .
```

### 使用方法

#### baihu-pack

将白虎数据集 H5 文件压缩为 MKV 视频 + HDF5 关节数据。

```bash
# 测试单个 episode
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --test

# 使用 8 个线程压缩所有 episodes
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --num-workers 8

# 自定义 FPS
uv run baihu-pack /mnt/raw_data/baihu-dataset-untar \
    -o /mnt/workspace/baihu-packed --fps 30
```

**编码格式：**
- RGB 摄像头：H.264（CRF=16，高质量）
- 深度摄像头：FFV1（无损，用于 16-bit 深度数据）

**支持的机器人类型：**
- 青龙 (QINGLOONG)：3 个摄像头（左手、右手、头部）
- 傅利叶 GR-2 (FOURIER-GR2)：2 个摄像头（头部左、头部右）
- 智元 A2-D (ZY-A2D)：3 个摄像头 + 深度（左手、右手、头部、头部深度）

**输入结构：**
```
input_root/{任务}/{机器人}/*.h5
input_root/{任务}/{机器人}/{任务}/step4.h5/*.h5
```

**输出结构：**
```
output_root/{任务}/{机器人}/{episode}/*.mkv + joints.h5 + metadata.json
output_root/{任务}/{机器人}/step4/{episode}/*.mkv + joints.h5 + metadata.json
```

#### export_video.py

从 H5 文件导出视频帧用于检查。

```bash
uv run python export_video.py
```

### 数据集信息

查看 `docs/` 目录获取详细的数据集统计和格式文档。

---

## Development / 开发

### Code Quality / 代码质量

```bash
# Format code / 格式化代码
uv run ruff format src

# Lint code / 代码检查
uv run ruff check src
```

### Type Checking / 类型检查

```bash
uv run mypy src/solarix_depot
```
