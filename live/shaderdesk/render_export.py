import os
import math
import subprocess
from pathlib import Path
from tempfile import mkstemp


def export_video(source: Path, destination: Path, *, song: Path | None = None,
                 aspect: str = "landscape", start: float = 0, duration: float | None = None,
                 fps: int = 25, keep_recording_audio: bool = False) -> Path:
    """Export a KuboShow video to downloadable MP4 with specified parameters.

    Args:
        source: Path to source video file
        destination: Path for output MP4 (must not exist)
        song: Optional path to audio file to use instead of source audio
        aspect: "landscape" or "vertical" output aspect ratio
        start: Start time in seconds (must be >= 0)
        duration: Optional duration in seconds (must be > 0 and <= 3600)
        fps: Output frames per second (25 or 30)

    Returns:
        Path to the created MP4 file

    Raises:
        ValueError: For invalid input parameters
        RuntimeError: For ffmpeg processing failures
    """
    if not isinstance(source, Path) or not source.is_file() or source.is_symlink():
        raise ValueError("Source must be a regular non-symlink file")
    if destination.exists():
        raise ValueError("Destination file already exists")
    if aspect not in ("landscape", "vertical"):
        raise ValueError("Aspect must be 'landscape' or 'vertical'")
    if fps not in (25, 30):
        raise ValueError("FPS must be 25 or 30")
    if not isinstance(start, (int, float)) or not math.isfinite(start) or start < 0:
        raise ValueError("Start must be a finite number >= 0")
    if duration is not None:
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0 or duration > 3600:
            raise ValueError("Duration must be > 0 and <= 3600 if specified")
    if not isinstance(keep_recording_audio, bool):
        raise ValueError("keep_recording_audio must be a bool")

    if song is not None and (not isinstance(song, Path) or not song.is_file() or song.is_symlink()):
        raise ValueError("Song must be a regular non-symlink file")

    width, height = (1280, 720) if aspect == "landscape" else (720, 1280)

    # Build command: inputs first, then output-side -ss AFTER all -i inputs.
    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-threads", "2",
        "-i", str(source),
    ]
    if song is not None:
        ffmpeg_cmd.extend(["-i", str(song)])

    # Output-side trim: -ss applies to the output timeline, after all inputs.
    ffmpeg_cmd.extend(["-ss", str(start)])

    video_filters = [
        f"scale=w={width}:h={height}:force_original_aspect_ratio=decrease:force_divisible_by=2",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black",
        f"fps={fps}",
        "setsar=1",
    ]
    ffmpeg_cmd.extend([
        "-filter_complex", f"[0:v]{','.join(video_filters)}[v]",
        "-map", "[v]",
        "-c:v", "libx264",
        "-preset", "veryfast" if fps == 30 else "fast",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
    ])

    if song is not None:
        ffmpeg_cmd.extend(["-map", "1:a", "-c:a", "aac", "-b:a", "192k"])
        if keep_recording_audio:
            ffmpeg_cmd.extend(["-map", "0:a?", "-c:a", "aac", "-b:a", "192k"])
    else:
        ffmpeg_cmd.extend(["-map", "0:a?", "-c:a", "aac", "-b:a", "192k"])

    # Exact frame count via integer fps * duration.
    if duration is not None:
        frames = int(round(duration * fps))
        ffmpeg_cmd.extend(["-frames:v", str(frames)])

    # Fail if output has no streams (empty_output_stream).
    ffmpeg_cmd.extend(["-abort_on", "empty_output_stream"])

    temp_fd, temp_path = mkstemp(suffix=".mp4", dir=destination.parent)
    os.close(temp_fd)

    try:
        ffmpeg_cmd.append(str(temp_path))
        subprocess.run(
            ffmpeg_cmd,
            stdin=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=True,
            timeout=120,
        )

        if not os.path.exists(temp_path) or os.path.getsize(temp_path) == 0:
            raise RuntimeError("FFmpeg produced empty output file")

        # Verify playable first video stream via ffprobe.
        probe = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,nb_frames",
                "-of", "default=noprint_wrappers=1",
                str(temp_path),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=30,
        )
        info = probe.stdout.decode("utf-8", errors="replace")
        if "codec_name" not in info or "width" not in info:
            raise RuntimeError("Output has no playable video stream")

        os.replace(temp_path, destination)
        return destination
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.decode("utf-8", errors="replace") if e.stderr else "No error output"
        raise RuntimeError(f"FFmpeg processing failed: {stderr}") from e
    except Exception as e:
        raise RuntimeError(f"Export failed: {str(e)}") from e
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
