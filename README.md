# baihu-pack

Tool for compressing [Baihu robot dataset](https://ai.gitcode.com/openloong/baihu-dataset/blob/main/README.md) H5 files to MKV + HDF5 format.

## Installation

We use [uv](https://github.com/astral-sh/uv) for fast Python package management.

```bash
# Install uv (if you haven't already)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and install dependencies
git clone <repository-url>
cd depot
uv sync

# Enable development
uv pip install -e .
```

This will create a virtual environment and install all dependencies.

## Usage

### baihu-pack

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
- QINGLOONG (青龙): 3 cameras (hand_left, hand_right, head)
- FOURIER-GR2 (傅利叶): 2 cameras (head_left, head_right)
- ZY-A2D (智元): 3 cameras + depth (hand_left, hand_right, head, head_depth)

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

### export_video.py

Export video frames from H5 files for inspection.

```bash
uv run python export_video.py
```

## Dataset Information

See `docs/` directory for detailed dataset statistics and format documentation:
- `docs/白虎数据完整统计`: Dataset statistics and validation results
- `docs/数据格式`: Data format specifications for each robot type

## Development

### Code Quality

```bash
# Format code
uv run ruff format src

# Lint code
uv run ruff check src
```

### Type Checking

```bash
uv run mypy src/solarix_depot
```
