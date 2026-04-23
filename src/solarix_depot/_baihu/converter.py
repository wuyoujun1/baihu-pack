"""Core converter logic for Baihu datasets.

This module converts Baihu H5 files to MKV + HDF5 format:
- RGB images are extracted and compressed to H.264/H.265 MKV videos
- Depth images are extracted and compressed to FFV1 MKV videos (lossless)
- Joint data is saved to HDF5
- Metadata is saved as JSON
"""

import json
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import h5py
import numpy as np
from PIL import Image
from rich.console import Console
from rich.progress import Progress, TaskID

from .config import (
    RobotType,
    StreamType,
    VideoCodec,
    get_ffmpeg_codec_args,
    get_pixel_format,
    get_robot_config,
)

console = Console()

# Fixed FPS for all videos
DEFAULT_FPS = 30.0


@dataclass
class EpisodeInfo:
    """Information about a single episode."""

    task_name: str
    robot_type: str
    episode_id: str
    h5_path: Path
    is_step4: bool = False


def discover_episodes(input_root: Path, progress: Progress) -> list[EpisodeInfo]:
    """Scan for H5 files in Baihu dataset directory.

    Args:
        input_root: Root directory containing Baihu dataset
        progress: Progress object for progress tracking

    Returns:
        List of EpisodeInfo objects
    """
    episodes = []

    # Scan task directories
    for task_dir in progress.track(
        sorted(input_root.iterdir()), description="Scanning tasks..."
    ):
        if not task_dir.is_dir():
            continue

        task_name = task_dir.name

        # Scan robot type directories
        for robot_dir in sorted(task_dir.iterdir()):
            if not robot_dir.is_dir():
                continue

            robot_type = robot_dir.name

            # 1. Scan regular H5 files (in robot directory)
            for h5_file in sorted(robot_dir.glob("*.h5")):
                episode_id = h5_file.stem
                episodes.append(
                    EpisodeInfo(
                        task_name=task_name,
                        robot_type=robot_type,
                        episode_id=episode_id,
                        h5_path=h5_file,
                        is_step4=False,
                    )
                )

            # 2. Scan step4 H5 files (in step4.h5 subdirectory)
            step4_dir = robot_dir / task_name / "step4.h5"
            if step4_dir.exists() and step4_dir.is_dir():
                for h5_file in sorted(step4_dir.glob("*.h5")):
                    episode_id = h5_file.stem
                    episodes.append(
                        EpisodeInfo(
                            task_name=task_name,
                            robot_type=robot_type,
                            episode_id=episode_id,
                            h5_path=h5_file,
                            is_step4=True,
                        )
                    )

    # Count by type
    regular_count = sum(1 for e in episodes if not e.is_step4)
    step4_count = sum(1 for e in episodes if e.is_step4)

    console.print(f"[cyan]Found {len(episodes)} episodes:[/cyan]")
    console.print(f"  [green]Regular: {regular_count}[/green]")
    console.print(f"  [yellow]Step4: {step4_count}[/yellow]")

    return episodes


def _extract_rgb_stream_to_video(
    h5_file: h5py.File,
    h5_path: str,
    output_path: Path,
    fps: float,
    codec: VideoCodec,
) -> bool:
    """Extract RGB image stream to H.264/H.265 MKV video.

    Args:
        h5_file: Open H5 file
        h5_path: Path to image stream in H5 file (e.g., "cameras/hand_left/color")
        output_path: Output video path
        fps: Frames per second
        codec: Video codec (H264 or H265)

    Returns:
        True if successful
    """
    # Check if stream exists
    if h5_path not in h5_file:
        return False

    color_group = h5_file[h5_path]

    # Handle both group and dataset formats
    if isinstance(color_group, h5py.Group):
        if "data" not in color_group:
            return False
        color_data = color_group["data"]
    else:
        color_data = color_group

    num_frames = len(color_data)
    if num_frames == 0:
        return False

    # Detect image format from first frame
    first_frame = color_data[0]
    if isinstance(first_frame, np.ndarray):
        # Handle object dtype (step4 data has shape (N, 1) with object dtype)
        if first_frame.dtype == object:
            if first_frame.ndim > 1:
                first_frame = first_frame.flatten()
            if first_frame.size == 1:
                inner_data = first_frame.item()
                if isinstance(inner_data, np.ndarray) and len(inner_data) >= 4:
                    magic = inner_data[:4].tobytes()
                else:
                    magic = b""
            else:
                magic = b""
        elif first_frame.ndim == 1 and first_frame.size >= 4:
            # Direct bytes array
            magic = first_frame[:4].tobytes()
        else:
            magic = b""
        
        # Check magic bytes
        if magic[:2] == b"\xff\xd8":
            ext = ".jpg"
        elif magic[:4] == b"\x89PNG":
            ext = ".png"
        else:
            ext = ".jpg"
    else:
        ext = ".jpg"

    # Create temp directory for frames
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Extract frames
        for i in range(num_frames):
            frame_data = color_data[i]
            frame_path = temp_path / f"frame_{i:06d}{ext}"

            if isinstance(frame_data, np.ndarray):
                if frame_data.dtype == object:
                    # Object array containing bytes (handles both shape (N,) and (N, 1))
                    # Flatten in case of (N, 1) shape
                    if frame_data.ndim > 1:
                        frame_data = frame_data.flatten()
                    if frame_data.size == 1:
                        # Single element object array containing the image bytes array
                        inner_data = frame_data.item()
                        if isinstance(inner_data, np.ndarray):
                            frame_path.write_bytes(inner_data.tobytes())
                        else:
                            frame_path.write_bytes(inner_data)
                    else:
                        # Direct bytes
                        frame_path.write_bytes(frame_data.tobytes())
                elif frame_data.ndim == 1 and frame_data.size > 1000:
                    # Encoded bytes (JPEG/PNG)
                    frame_path.write_bytes(frame_data.tobytes())
                elif frame_data.dtype == np.uint8 and frame_data.ndim == 3:
                    # Raw RGB image array (H, W, C)
                    img = Image.fromarray(frame_data)
                    img.save(frame_path, format="JPEG")
                else:
                    # Try to convert to bytes
                    frame_path.write_bytes(frame_data.tobytes())
            else:
                frame_path.write_bytes(frame_data)

        # Use ffmpeg to encode
        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-r",
            str(fps),
            "-i",
            str(temp_path / f"frame_%06d{ext}"),
        ]
        ffmpeg_cmd.extend(get_ffmpeg_codec_args(codec))
        ffmpeg_cmd.append(str(output_path))

        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            check=False,
        )

        return result.returncode == 0


def _extract_depth_stream_to_video(
    h5_file: h5py.File,
    h5_path: str,
    output_path: Path,
    fps: float,
) -> bool:
    """Extract depth image stream to FFV1 MKV video (lossless).

    Args:
        h5_file: Open H5 file
        h5_path: Path to depth stream in H5 file (e.g., "cameras/head/depth")
        output_path: Output video path
        fps: Frames per second

    Returns:
        True if successful
    """
    # Check if stream exists
    if h5_path not in h5_file:
        return False

    depth_group = h5_file[h5_path]

    # Handle both group and dataset formats
    if isinstance(depth_group, h5py.Group):
        if "data" not in depth_group:
            return False
        depth_data = depth_group["data"]
    else:
        depth_data = depth_group

    num_frames = len(depth_data)
    if num_frames == 0:
        return False

    # Create temp directory for 16-bit PNG frames
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Extract frames as 16-bit PNG
        for i in range(num_frames):
            frame = depth_data[i]
            frame_path = temp_path / f"frame_{i:06d}.png"

            # Handle object dtype (ZY-A2D depth has shape (N, 1) with object dtype)
            if isinstance(frame, np.ndarray) and frame.dtype == object:
                if frame.ndim > 1:
                    frame = frame.flatten()
                if frame.size == 1:
                    inner_data = frame.item()
                    if isinstance(inner_data, np.ndarray):
                        frame = inner_data
                    else:
                        # Raw bytes, assume PNG
                        frame_path.write_bytes(inner_data if isinstance(inner_data, bytes) else inner_data.tobytes())
                        continue

            # Depth data should be 16-bit
            if isinstance(frame, np.ndarray):
                if frame.dtype == np.uint16:
                    Image.fromarray(frame, mode="I;16").save(frame_path)
                elif frame.dtype == np.uint8:
                    # Assume it's PNG encoded bytes
                    frame_path.write_bytes(frame.tobytes())
                else:
                    # Convert to uint16 if needed
                    frame_uint16 = frame.astype(np.uint16)
                    Image.fromarray(frame_uint16, mode="I;16").save(frame_path)
            else:
                # Raw bytes, assume PNG
                frame_path.write_bytes(frame)

        # Use ffmpeg to encode to FFV1 with gray16le
        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(temp_path / "frame_%06d.png"),
            "-c:v",
            "ffv1",
            "-level",
            "3",
            "-coder",
            "range_def",
            "-context",
            "1",
            "-threads",
            "4",
            "-pix_fmt",
            "gray16le",
            str(output_path),
        ]

        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            check=False,
        )

        return result.returncode == 0


def _extract_joints_to_hdf5(
    h5_file: h5py.File,
    output_path: Path,
) -> bool:
    """Extract joint data to HDF5 file.

    Args:
        h5_file: Open H5 file
        output_path: Output HDF5 path

    Returns:
        True if successful
    """
    if "joints" not in h5_file:
        return False

    with h5py.File(output_path, "w") as out_f:
        # Copy joints group
        joints_group = h5_file["joints"]
        out_joints = out_f.create_group("joints")

        # Copy timestamp
        if "timestamp" in joints_group:
            out_joints.create_dataset(
                "timestamp", data=joints_group["timestamp"][:]
            )

        # Copy action and state
        for action_type in ["action", "state"]:
            if action_type in joints_group:
                out_action = out_joints.create_group(action_type)
                action_group = joints_group[action_type]

                for key in action_group.keys():
                    data = action_group[key]
                    if isinstance(data, h5py.Group):
                        # Nested group (e.g., effector/position)
                        out_subgroup = out_action.create_group(key)
                        for subkey in data.keys():
                            out_subgroup.create_dataset(
                                subkey, data=data[subkey][:]
                            )
                    else:
                        out_action.create_dataset(key, data=data[:])

    return True


def _extract_metadata(
    h5_file: h5py.File,
    output_path: Path,
) -> bool:
    """Extract metadata to JSON file.

    Args:
        h5_file: Open H5 file
        output_path: Output JSON path

    Returns:
        True if successful
    """
    if "metadata.json" not in h5_file:
        return False

    metadata = json.loads(h5_file["metadata.json"][()])

    with open(output_path, "w") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    return True


def convert_episode(
    episode: EpisodeInfo,
    output_root: Path,
    fps: float = DEFAULT_FPS,
) -> bool:
    """Convert a single episode.

    Args:
        episode: EpisodeInfo object
        output_root: Root directory for output
        fps: Frames per second for videos

    Returns:
        True if successful
    """
    # Create output directory
    if episode.is_step4:
        episode_dir = (
            output_root
            / episode.task_name
            / episode.robot_type
            / "step4"
            / episode.episode_id
        )
    else:
        episode_dir = (
            output_root / episode.task_name / episode.robot_type / episode.episode_id
        )

    episode_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Get robot configuration
        robot_type = RobotType.from_dir_name(episode.robot_type)
        if robot_type is None:
            console.print(
                f"[yellow]Unknown robot type: {episode.robot_type}, using auto-detect[/yellow]"
            )
            config = None
        else:
            config = get_robot_config(robot_type)

        with h5py.File(episode.h5_path, "r") as h5_file:
            # 1. Extract camera videos
            if config:
                # Use configured cameras
                for stream_config in config.cameras:
                    video_path = episode_dir / f"{stream_config.output_name}.mkv"

                    if stream_config.stream_type == StreamType.RGB:
                        success = _extract_rgb_stream_to_video(
                            h5_file,
                            stream_config.h5_path,
                            video_path,
                            fps,
                            stream_config.codec,
                        )
                    else:  # DEPTH
                        success = _extract_depth_stream_to_video(
                            h5_file, stream_config.h5_path, video_path, fps
                        )

                    if not success:
                        console.print(
                            f"[yellow]Failed to extract {stream_config.output_name}[/yellow]"
                        )
            else:
                # Auto-detect cameras from H5 file
                if "cameras" in h5_file:
                    for camera_name in h5_file["cameras"].keys():
                        camera_group = h5_file["cameras"][camera_name]

                        # Extract color stream
                        if "color" in camera_group:
                            video_path = episode_dir / f"{camera_name}.mkv"
                            success = _extract_rgb_stream_to_video(
                                h5_file,
                                f"cameras/{camera_name}/color",
                                video_path,
                                fps,
                                VideoCodec.H264,
                            )
                            if not success:
                                console.print(
                                    f"[yellow]Failed to extract {camera_name}[/yellow]"
                                )

                        # Extract depth stream if exists
                        if "depth" in camera_group:
                            video_path = episode_dir / f"{camera_name}_depth.mkv"
                            success = _extract_depth_stream_to_video(
                                h5_file,
                                f"cameras/{camera_name}/depth",
                                video_path,
                                fps,
                            )
                            if not success:
                                console.print(
                                    f"[yellow]Failed to extract {camera_name}_depth[/yellow]"
                                )

            # 2. Extract joints to HDF5
            joints_path = episode_dir / "joints.h5"
            _extract_joints_to_hdf5(h5_file, joints_path)

            # 3. Extract metadata to JSON
            metadata_path = episode_dir / "metadata.json"
            _extract_metadata(h5_file, metadata_path)

        return True

    except Exception as e:
        console.print(f"[red]Error converting {episode.episode_id}: {e}[/red]")
        import traceback

        console.print(traceback.format_exc())
        return False


def pack_baihu_dataset(
    input_root: Path,
    output_root: Path,
    *,
    num_workers: int = 4,
    fps: float = DEFAULT_FPS,
    test_mode: bool = False,
) -> None:
    """Pack Baihu dataset from H5 to MKV + HDF5 format.

    Args:
        input_root: Root directory of Baihu dataset
        output_root: Output directory
        num_workers: Number of parallel workers
        fps: Frames per second for videos
        test_mode: Process only first episode
    """
    console.print("[bold blue]Baihu Dataset Converter[/bold blue]")
    console.print(f"Input: {input_root}")
    console.print(f"Output: {output_root}")
    console.print(f"FPS: {fps}")
    console.print()

    # Discover episodes
    with Progress() as progress:
        episodes = discover_episodes(input_root, progress)

    if not episodes:
        console.print("[yellow]No episodes found![/yellow]")
        return

    # Test mode: only process first episode
    if test_mode:
        episodes = episodes[:1]
        console.print("[yellow][TEST MODE] Processing only first episode[/yellow]")

    # Convert episodes
    console.print(f"\n[bold]Converting {len(episodes)} episodes...[/bold]")

    success_count = 0
    fail_count = 0

    with Progress() as progress:
        task = progress.add_task("Converting...", total=len(episodes))

        if num_workers == 1:
            # Sequential processing (easier to debug)
            for episode in episodes:
                success = convert_episode(episode, output_root, fps)
                if success:
                    success_count += 1
                else:
                    fail_count += 1
                progress.advance(task)
        else:
            # Parallel processing
            with ProcessPoolExecutor(max_workers=num_workers) as executor:
                future_to_episode = {
                    executor.submit(convert_episode, episode, output_root, fps): episode
                    for episode in episodes
                }

                for future in as_completed(future_to_episode):
                    success = future.result()
                    if success:
                        success_count += 1
                    else:
                        fail_count += 1
                    progress.advance(task)

    console.print()
    console.print(f"[bold green]Success: {success_count}[/bold green]")
    console.print(f"[bold red]Failed: {fail_count}[/bold red]")
