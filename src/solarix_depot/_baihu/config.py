"""Configuration for Baihu dataset packing.

This module provides robot type configurations, stream mappings, and codec settings
for converting Baihu H5 files to compressed MKV + HDF5 format.
"""

from dataclasses import dataclass
from enum import Enum


class RobotType(str, Enum):
    """Baihu robot types detected from directory structure."""

    QINGLOONG = "QINGLOONG"  # 国地中心青龙
    FOURIER_GR2 = "FOURIER-GR2"  # 傅利叶 GR2
    ZY_A2D = "ZY-A2D"  # 智元 A2D

    @classmethod
    def from_dir_name(cls, dir_name: str) -> "RobotType | None":
        """Detect robot type from directory name.

        Args:
            dir_name: Directory name (e.g., "QINGLOONG", "FOURIER-GR2", "ZY-A2D")

        Returns:
            RobotType if detected, None otherwise
        """
        mapping = {
            "QINGLOONG": cls.QINGLOONG,
            "FOURIER-GR2": cls.FOURIER_GR2,
            "ZY-A2D": cls.ZY_A2D,
        }
        return mapping.get(dir_name.upper())


class StreamType(str, Enum):
    """Stream type categories for determining encoding settings."""

    RGB = "color"  # RGB cameras (JPEG source)
    DEPTH = "depth"  # Depth cameras (PNG source, 16-bit)


class VideoCodec(str, Enum):
    """Video codec options."""

    H264 = "h264"  # H.264/AVC - good compression, widely supported
    H265 = "h265"  # H.265/HEVC - better compression, slower
    FFV1 = "ffv1"  # FFV1 - lossless, for depth data


@dataclass(frozen=True)
class StreamConfig:
    """Configuration for a single image stream.

    Attributes:
        h5_path: Path within H5 file (e.g., "cameras/hand_left/color")
        output_name: Output filename (e.g., "hand_left")
        stream_type: Stream type category for codec settings
        codec: Video codec to use
    """

    h5_path: str
    output_name: str
    stream_type: StreamType
    codec: VideoCodec


@dataclass(frozen=True)
class RobotConfig:
    """Complete configuration for a robot type.

    Attributes:
        robot_type: Robot type enum
        cameras: List of camera stream configurations
        joint_dims: Joint dimensions (for validation)
        end_effector_dims: End effector dimensions
    """

    robot_type: RobotType
    cameras: list[StreamConfig]
    joint_dims: int
    end_effector_dims: int


# QINGLOONG (青龙) configuration
# - 3 cameras: hand_left, hand_right, head
# - No depth data
# - 14 joints, 2-dim end effector (gripper)
QINGLOONG_CONFIG = RobotConfig(
    robot_type=RobotType.QINGLOONG,
    cameras=[
        StreamConfig(
            "cameras/hand_left/color",
            "hand_left",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/hand_right/color",
            "hand_right",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/head/color",
            "head",
            StreamType.RGB,
            VideoCodec.H264,
        ),
    ],
    joint_dims=14,
    end_effector_dims=2,
)

# FOURIER-GR2 (傅利叶 GR2) configuration
# - 2 cameras: head_left, head_right
# - No depth data
# - 29 joints, 12-dim end effector + pose (dexterous hand)
FOURIER_GR2_CONFIG = RobotConfig(
    robot_type=RobotType.FOURIER_GR2,
    cameras=[
        StreamConfig(
            "cameras/head_left/color",
            "head_left",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/head_right/color",
            "head_right",
            StreamType.RGB,
            VideoCodec.H264,
        ),
    ],
    joint_dims=29,
    end_effector_dims=12,  # + pose data
)

# ZY-A2D (智元 A2D) configuration
# - 3 cameras: hand_left, hand_right, head
# - Has depth data on head camera
# - 14 joints, multi-dim end effector (dexterous hand)
ZY_A2D_CONFIG = RobotConfig(
    robot_type=RobotType.ZY_A2D,
    cameras=[
        StreamConfig(
            "cameras/hand_left/color",
            "hand_left",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/hand_right/color",
            "hand_right",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/head/color",
            "head",
            StreamType.RGB,
            VideoCodec.H264,
        ),
        StreamConfig(
            "cameras/head/depth",
            "head_depth",
            StreamType.DEPTH,
            VideoCodec.FFV1,
        ),
    ],
    joint_dims=14,
    end_effector_dims=12,  # dexterous hand
)


# Robot type to config mapping
ROBOT_CONFIGS: dict[RobotType, RobotConfig] = {
    RobotType.QINGLOONG: QINGLOONG_CONFIG,
    RobotType.FOURIER_GR2: FOURIER_GR2_CONFIG,
    RobotType.ZY_A2D: ZY_A2D_CONFIG,
}


def get_robot_config(robot_type: RobotType) -> RobotConfig:
    """Get configuration for a robot type.

    Args:
        robot_type: Robot type enum

    Returns:
        RobotConfig for the specified robot type

    Raises:
        ValueError: If robot type is not recognized
    """
    if robot_type not in ROBOT_CONFIGS:
        raise ValueError(f"Unknown robot type: {robot_type}")
    return ROBOT_CONFIGS[robot_type]


def get_pixel_format(stream_type: StreamType, codec: VideoCodec) -> str:
    """Get output pixel format for a stream type and codec.

    Args:
        stream_type: Stream type category
        codec: Video codec

    Returns:
        FFmpeg pixel format string
    """
    if stream_type == StreamType.RGB:
        # RGB cameras use yuv420p for H.264/H.265
        return "yuv420p"
    elif stream_type == StreamType.DEPTH:
        # Depth cameras use gray16le for FFV1 (16-bit depth)
        return "gray16le"
    else:
        return "yuv420p"


def get_ffmpeg_codec_args(codec: VideoCodec) -> list[str]:
    """Get FFmpeg codec-specific arguments.

    Args:
        codec: Video codec

    Returns:
        List of FFmpeg arguments
    """
    if codec == VideoCodec.H264:
        return [
            "-c:v", "libx264",
            "-preset", "medium",  # encoding speed vs compression
            "-crf", "16",  # quality (lower = better, 16 = high quality)
            "-pix_fmt", "yuv420p",
        ]
    elif codec == VideoCodec.H265:
        return [
            "-c:v", "libx265",
            "-preset", "medium",
            "-crf", "28",  # H.265 CRF is different scale
            "-pix_fmt", "yuv420p",
        ]
    elif codec == VideoCodec.FFV1:
        return [
            "-c:v", "ffv1",
            "-level", "3",
            "-coder", "range_def",
            "-context", "1",
            "-threads", "4",
        ]
    else:
        raise ValueError(f"Unknown codec: {codec}")
