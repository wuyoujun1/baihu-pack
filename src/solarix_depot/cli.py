"""Command-line interface for baihu-pack."""

from typing import Annotated, Any

import tyro
from tyro import conf


def main() -> None:
    """baihu-pack: Tool for compressing Baihu dataset H5 files to MKV + HDF5 format."""
    tyro.cli(
        Annotated[Any, conf.subcommand(name="baihu-pack", constructor=baihu_pack)]
    )


def baihu_pack(
    input_root: Annotated[str, conf.Positional()],
    output: Annotated[str, conf.arg(name="output", aliases=["-o"])],
    num_workers: Annotated[int | None, conf.arg(name="num-workers")] = None,
    fps: Annotated[float, conf.arg(name="fps")] = 30.0,
    test: Annotated[bool, conf.arg(name="test")] = False,
) -> None:
    """Pack Baihu dataset H5 files to MKV + HDF5 format.

    This command compresses Baihu robot datasets by extracting image streams to
    compressed MKV videos and numeric data to HDF5 files.

    Encoding:
    - RGB cameras: H.264 (good compression, widely supported)
    - Depth cameras: FFV1 (lossless, for 16-bit depth data)

    Supports both regular episodes and step4 subsets.
    Auto-detects robot types from directory structure (QINGLOONG/FOURIER-GR2/ZY-A2D).

    Input structure: input_root/{task}/{robot}/*.h5
                     input_root/{task}/{robot}/{task}/step4.h5/*.h5
    Output structure: output_root/{task}/{robot}/{episode}/*.mkv + joints.h5 + metadata.json
                      output_root/{task}/{robot}/step4/{episode}/*.mkv + joints.h5 + metadata.json

    Example:
        # Test on single episode
        baihu-pack /mnt/raw_data/baihu-dataset-untar \\
            -o /mnt/workspace/baihu-packed --test

        # Parallel processing with 8 workers
        baihu-pack /mnt/raw_data/baihu-dataset-untar \\
            -o /mnt/workspace/baihu-packed --num-workers 8

        # Custom FPS
        baihu-pack /mnt/raw_data/baihu-dataset-untar \\
            -o /mnt/workspace/baihu-packed --fps 30
    """
    from pathlib import Path

    from ._baihu import pack_baihu_dataset

    pack_baihu_dataset(
        input_root=Path(input_root),
        output_root=Path(output),
        num_workers=num_workers or 4,
        fps=fps,
        test_mode=test,
    )


if __name__ == "__main__":
    main()
