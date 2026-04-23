"""solarix-depot: Tools for processing MCAP files with video compression/decompression."""

__version__ = "0.1.0"

from .video_codec import VideoEncodingFilter, VideoDecodingFilter
from .mcap_converter import McapConverter, ChannelFilter
from .lerobot_converter import LerobotConverter
from ._lerobot.channel_mapper import (
    ChannelMapping,
    auto_detect_channels,
    validate_mapping,
)
from ._lerobot.frame_builder import FrameBuilder

__all__ = [
    "VideoEncodingFilter",
    "VideoDecodingFilter",
    "McapConverter",
    "ChannelFilter",
    "LerobotConverter",
    "ChannelMapping",
    "auto_detect_channels",
    "validate_mapping",
    "FrameBuilder",
]
