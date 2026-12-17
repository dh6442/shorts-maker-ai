"""Narration audio: edge-tts per line, padded and concatenated, with fallback."""
from __future__ import annotations

import asyncio
import json
import shlex
import subprocess
from pathlib import Path
from typing import List, Tuple

from .config import Settings, settings as default_settings
from .languages import LANGUAGES

LINE_GAP = 0.30  # seconds of silence after each line
SAMPLE_RATE = 24000


class TTSUnavailable(RuntimeError):
    pass


def _run(cmd: List[str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe_duration(path: Path, cfg: Settings | None = None) -> float:
    cfg = cfg or default_settings
    try:
        result = _run(
            [
                cfg.ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path),
            ],
            timeout=30,
        )
        if result.returncode != 0:
            return 0.0
        return float(json.loads(result.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return 0.0


def estimated_line_seconds(text: str, language: str) -> float:
    cps = LANGUAGES.get(language, LANGUAGES["ko"])["chars_per_sec"]
    return max(1.6, len(text) / cps)


async def _synth_mp3(text: str, voice: str, out_path: Path, rate: str = "+0%") -> None:
    try:
        import edge_tts
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise TTSUnavailable("edge-tts is not installed") from exc
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await asyncio.wait_for(communicate.save(str(out_path)), timeout=90)


def _pad_to_wav(mp3: Path, wav: Path, cfg: Settings) -> float:
    _run(
        [
            cfg.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(mp3),
            "-af",
            f"apad=pad_dur={LINE_GAP}",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(wav),
        ]
    )
    return probe_duration(wav, cfg)


def _concat(wavs: List[Path], out_wav: Path, workdir: Path, cfg: Settings) -> float:
    list_file = workdir / "concat.txt"
    list_file.write_text(
        "".join(f"file '{wav.as_posix()}'\n" for wav in wavs), encoding="utf-8"
    )
    _run(
        [
            cfg.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c",
            "copy",
            str(out_wav),
        ]
    )
    return probe_duration(out_wav, cfg)


def _silence(seconds: float, out_wav: Path, cfg: Settings) -> None:
    seconds = max(seconds, 3.0)
    _run(
        [
            cfg.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r={SAMPLE_RATE}:cl=mono",
            "-t",
            f"{seconds:.2f}",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ]
    )


async def build_narration(
    lines: List[str],
    language: str,
    voice: str,
    workdir: Path,
    base_name: str,
    target_seconds: int,
    settings: Settings | None = None,
) -> Tuple[Path, List[Tuple[float, float, str]], float, bool]:
    """Create one narration WAV and per-line timings.

    Returns (audio_path, timings, total_seconds, used_real_tts).
    The audio path always exists: on TTS failure we return silence sized to the
    estimated script length so the video can still be rendered.
    """
    cfg = settings or default_settings
    workdir.mkdir(parents=True, exist_ok=True)
    out_wav = workdir / f"{base_name}.wav"
    timings: List[Tuple[float, float, str]] = []

    if not cfg.tts_enabled:
        total = sum(estimated_line_seconds(line, language) + LINE_GAP for line in lines)
        _silence(total, out_wav, cfg)
        cursor = 0.0
        for line in lines:
            span = estimated_line_seconds(line, language)
            timings.append((cursor, cursor + span, line))
            cursor += span + LINE_GAP
        return out_wav, timings, cursor, False

    wavs: List[Path] = []
    for index, line in enumerate(lines):
        mp3 = workdir / f"{base_name}_line{index}.mp3"
        wav = workdir / f"{base_name}_line{index}.wav"
        try:
            await _synth_mp3(line, voice, mp3)
            duration = _pad_to_wav(mp3, wav, cfg)
            if duration <= 0:
                raise RuntimeError("empty audio")
            wavs.append(wav)
        except Exception:  # noqa: BLE001 - keep the pipeline alive
            fallback = workdir / f"{base_name}_line{index}_silence.wav"
            span = estimated_line_seconds(line, language) + LINE_GAP
            _silence(span, fallback, cfg)
            wavs.append(fallback)

    total = _concat(wavs, out_wav, workdir, cfg)
    cursor = 0.0
    for index, line in enumerate(lines):
        span = probe_duration(wavs[index], cfg) or (estimated_line_seconds(line, language) + LINE_GAP)
        timings.append((cursor, cursor + max(span - LINE_GAP, 0.6), line))
        cursor += span

    # If the read is much longer than requested, redo once slightly faster.
    if total > target_seconds * 1.35 and total > 0:
        faster = workdir / f"{base_name}_fast"
        faster.mkdir(exist_ok=True)
        fast_wavs: List[Path] = []
        ok = True
        for index, line in enumerate(lines):
            mp3 = faster / f"line{index}.mp3"
            wav = faster / f"line{index}.wav"
            try:
                await _synth_mp3(line, voice, mp3, rate="+12%")
                if _pad_to_wav(mp3, wav, cfg) <= 0:
                    raise RuntimeError("empty audio")
                fast_wavs.append(wav)
            except Exception:  # noqa: BLE001
                ok = False
                break
        if ok:
            fast_total = _concat(fast_wavs, out_wav, faster, cfg)
            if 0 < fast_total < total:
                total = fast_total
                timings = []
                cursor = 0.0
                for index, line in enumerate(lines):
                    span = probe_duration(fast_wavs[index], cfg) or (
                        estimated_line_seconds(line, language) + LINE_GAP
                    )
                    timings.append((cursor, cursor + max(span - LINE_GAP, 0.6), line))
                    cursor += span
                for leftover in workdir.glob(f"{base_name}_line*.wav"):
                    leftover.unlink(missing_ok=True)
                for leftover in workdir.glob(f"{base_name}_line*.mp3"):
                    leftover.unlink(missing_ok=True)
                for leftover in faster.glob("*"):
                    leftover.unlink(missing_ok=True)
                faster.rmdir()

    return out_wav, timings, total, True


def cleanup_intermediate(workdir: Path, base_name: str) -> None:
    for path in workdir.glob(f"{base_name}_line*"):
        try:
            path.unlink()
        except OSError:
            pass
    list_file = workdir / "concat.txt"
    list_file.unlink(missing_ok=True)


def ffmpeg_escape(path: str) -> str:
    return shlex.quote(path)
