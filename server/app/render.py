"""9:16 MP4 rendering with ffmpeg.

v0.4 builds a real multi-scene timeline: every script segment gets its own
B-roll clip (stock video, stock photo with Ken Burns motion, or a generated
animated card), the clips are cut together in order, and the narration plus
burned-in ASS subtitles are laid over the top.

If the multi-scene graph fails for any reason (old ffmpeg, broken clip) the
renderer falls back to the v0.3 gradient renderer so a job never ends empty.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .config import Settings, settings as default_settings
from .languages import LANGUAGES

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{font},{title_size},&H00FFFFFF,&H00FFFFFF,&H00120E0A,&H96000000,-1,0,0,0,100,100,0,0,1,6,3,5,80,80,0,1
Style: Sub,{font},{sub_size},&H00FFFFFF,&H00FFFFFF,&H00120E0A,&H96000000,0,0,0,0,100,100,0,0,1,5,2,2,86,86,300,1
Style: Brand,{font},{brand_size},&H00D8E8F4,&H00D8E8F4,&H00120E0A,&H00000000,0,0,0,0,100,100,2,0,1,2,0,7,64,64,64,1
Style: Badge,{font},{badge_size},&H00A8F0D6,&H00A8F0D6,&H00120E0A,&H00000000,-1,0,0,0,100,100,1,0,1,2,0,9,64,64,64,1
Style: Cue,{font},{cue_size},&H00E8F6FF,&H00E8F6FF,&H00120E0A,&H00000000,-1,0,0,0,100,100,1,0,1,3,0,8,64,64,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

ASS_FOOTER = ""

# Motion presets for still images: (zoom expression, x expression, y expression)
# `on` is the output frame number, `{n}` the frame count of the shot.
MOTION_PRESETS = {
    "zoom_in": (
        "min(1+{amp}*on/{n},{zmax})",
        "iw/2-(iw/zoom/2)",
        "ih/2-(ih/zoom/2)",
    ),
    "zoom_out": (
        "max({zmax}-{amp}*on/{n},1.0)",
        "iw/2-(iw/zoom/2)",
        "ih/2-(ih/zoom/2)",
    ),
    "pan_right": (
        "{zmid}",
        "(iw-iw/zoom)*on/{n}",
        "ih/2-(ih/zoom/2)",
    ),
    "pan_left": (
        "{zmid}",
        "(iw-iw/zoom)*(1-on/{n})",
        "ih/2-(ih/zoom/2)",
    ),
    "pan_up": (
        "{zmid}",
        "iw/2-(iw/zoom/2)",
        "(ih-ih/zoom)*(1-on/{n})",
    ),
    "diagonal": (
        "{zmid}",
        "(iw-iw/zoom)*on/{n}",
        "(ih-ih/zoom)*on/{n}",
    ),
}


def _ts(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("\\", "＼")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\r", "")
        .replace("\n", "\\N")
        .strip()
    )


def build_ass(
    script: Dict,
    timings: List[Tuple[float, float, str]],
    language: str,
    total_seconds: float,
    settings: Optional[Settings] = None,
) -> str:
    cfg = settings or default_settings
    width, height = cfg.render_width, cfg.render_height
    scale = height / 1920
    body = ASS_HEADER.format(
        width=width,
        height=height,
        font="Noto Sans CJK KR",
        title_size=int(74 * scale),
        sub_size=int(60 * scale),
        brand_size=int(30 * scale),
        badge_size=int(28 * scale),
        cue_size=int(30 * scale),
    )
    events = []

    lang_meta = LANGUAGES.get(language, LANGUAGES["ko"])
    events.append(
        f"Dialogue: 0,{_ts(0.0)},{_ts(max(total_seconds, 1.0))},Brand,,0,0,0,,SHORTS MAKER AI"
    )
    events.append(
        f"Dialogue: 0,{_ts(0.0)},{_ts(max(total_seconds, 1.0))},Badge,,0,0,0,,{_esc(lang_meta['name_local'])} · {language}"
    )

    title = script.get("title") or script.get("hook") or ""
    title_end = min(3.2, max(1.8, total_seconds * 0.18))
    if title:
        events.append(
            f"Dialogue: 1,{_ts(0.25)},{_ts(title_end)},Title,,0,0,0,,{_esc(title)}"
        )

    for start, end, text in timings:
        if not text.strip():
            continue
        events.append(
            f"Dialogue: 2,{_ts(start)},{_ts(max(end, start + 0.5))},Sub,,0,0,0,,{_esc(text)}"
        )

    return body + "\n".join(events) + "\n" + ASS_FOOTER


def _kenburns(motion: str, duration: float, fps: int, width: int, height: int) -> str:
    frames = max(int(round(duration * fps)), 2)
    zoom, xexpr, yexpr = MOTION_PRESETS.get(motion, MOTION_PRESETS["zoom_in"])

    def fill(expr: str) -> str:
        return (
            expr.replace("{amp}", "0.11")
            .replace("{zmax}", "1.12")
            .replace("{zmid}", "1.08")
            .replace("{n}", str(frames))
        )

    return (
        f"zoompan=z='{fill(zoom)}':x='{fill(xexpr)}':y='{fill(yexpr)}':d={frames}:"
        f"s={width}x{height}:fps={fps}"
    )


def render_video(
    audio_path: Path,
    ass_path: str,
    out_path: Path,
    total_seconds: float,
    workdir: Path,
    settings: Optional[Settings] = None,
    scenes: Optional[Sequence[Dict]] = None,
) -> bool:
    """Render the 9:16 MP4. Returns False when ffmpeg is unavailable or fails."""
    if scenes:
        if _render_scenes(audio_path, ass_path, out_path, total_seconds, workdir, scenes, settings):
            return True
    return _render_gradient(audio_path, ass_path, out_path, total_seconds, workdir, settings)


def _render_scenes(
    audio_path: Path,
    ass_path: str,
    out_path: Path,
    total_seconds: float,
    workdir: Path,
    scenes: Sequence[Dict],
    settings: Optional[Settings] = None,
) -> bool:
    cfg = settings or default_settings
    fps = cfg.render_fps
    duration = min(max(total_seconds + 0.15, 6.0), cfg.render_max_seconds)

    inputs: List[str] = []
    chains: List[str] = []
    count = 0
    for scene in scenes:
        media = scene.get("media") or {}
        path = media.get("path")
        if not path or not Path(path).exists():
            continue
        shot = max(float(scene.get("duration") or 3.0), 0.4)
        width, height = cfg.render_width, cfg.render_height
        if media.get("kind") == "video":
            inputs += ["-stream_loop", "-1", "-t", f"{shot + 0.6:.2f}", "-i", str(path)]
            chain = (
                f"[{count}:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=bicubic,"
                f"crop={width}:{height},setsar=1,"
                f"fps={fps},trim=duration={shot:.2f},setpts=PTS-STARTPTS,format=yuv420p"
            )
        else:
            inputs += ["-i", str(path)]
            chain = (
                f"[{count}:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={width * 2}:{height * 2},setsar=1,"
                f"{_kenburns(scene.get('motion') or 'zoom_in', shot, fps, width, height)},"
                f"trim=duration={shot:.2f},setpts=PTS-STARTPTS,format=yuv420p"
            )
        chains.append(chain + f"[v{count}]")
        count += 1

    if count < 1:
        return False

    audio_index = count
    concat_inputs = "".join(f"[v{i}]" for i in range(count))
    tail = (
        f"[vc]eq=saturation=1.06:contrast=1.02,vignette=PI/6,"
        f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(duration - 0.45, 0.1):.2f}:d=0.45,"
        f"drawbox=x=0:y=ih-{max(5, int(6 * cfg.render_height / 1920))}:w=iw*t/{duration:.2f}"
        f":h={max(5, int(6 * cfg.render_height / 1920))}:color=0x35D6A4@0.85:t=fill,"
        f"ass={ass_path}[v]"
    )
    graph = ";".join(chains) + f";{concat_inputs}concat=n={count}:v=1:a=0[vc];" + tail

    cmd = [cfg.ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    cmd += inputs
    cmd += ["-i", str(audio_path)]
    cmd += [
        "-filter_complex",
        graph,
        "-map",
        "[v]",
        "-map",
        f"{audio_index}:a",
        "-t",
        f"{duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        cfg.render_preset,
        "-crf",
        str(cfg.render_crf),
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "44100",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=SHORTS MAKER AI",
        str(out_path),
    ]
    try:
        result = subprocess.run(
            cmd, cwd=str(workdir), capture_output=True, text=True, timeout=1500
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    if result.returncode != 0 or not out_path.exists() or out_path.stat().st_size <= 4096:
        return False
    return True


def _render_gradient(
    audio_path: Path,
    ass_path: str,
    out_path: Path,
    total_seconds: float,
    workdir: Path,
    settings: Optional[Settings] = None,
) -> bool:
    """v0.3 fallback: animated gradient background (no stock footage)."""
    cfg = settings or default_settings
    width, height = cfg.render_width, cfg.render_height
    duration = min(max(total_seconds + 0.4, 6.0), cfg.render_max_seconds)
    accent_y = int(height * 0.585)
    video_filter = (
        f"drawbox=x={int(width * 0.08)}:y={accent_y}:w={int(width * 0.84)}:h={max(4, int(6 * height / 1920))}"
        f":color=0x35D6A4@0.85:t=fill,"
        f"ass={ass_path}"
    )
    cmd = [
        cfg.ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        (
            f"gradients=s={width}x{height}:c0=0x091320:c1=0x1B4A78:c2=0x0E2233"
            f":x0=0:y0=0:x1={width}:y1={height}:d={duration:.2f}:r={cfg.render_fps}:speed=0.0"
        ),
        "-i",
        str(audio_path),
        "-filter_complex",
        f"[0:v]{video_filter}[v]",
        "-map",
        "[v]",
        "-map",
        "1:a",
        "-t",
        f"{duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        cfg.render_preset,
        "-crf",
        str(cfg.render_crf),
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(cfg.render_fps),
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "44100",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=SHORTS MAKER AI",
        str(out_path),
    ]
    try:
        result = subprocess.run(
            cmd, cwd=str(workdir), capture_output=True, text=True, timeout=600
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and out_path.exists() and out_path.stat().st_size > 4096


def render_poster(video_path: Path, out_path: Path, settings: Optional[Settings] = None) -> bool:
    cfg = settings or default_settings
    cmd = [
        cfg.ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        "1.0",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-vf",
        "scale=540:-2",
        "-q:v",
        "4",
        str(out_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and out_path.exists()
