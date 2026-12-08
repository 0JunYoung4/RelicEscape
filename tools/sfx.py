"""Build reproducible WAV sound effects from project recipes."""
import argparse
import math
import random
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECIPES = ROOT / "data" / "sfx-recipes.json"
DEFAULT_OUTPUT = ROOT / "tmp" / "sfx"
PCM_MAX = 32767
PEAK = 0.85


def number(data, field, low, high, default=None):
    value = data.get(field, default)
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{field}: expected a number in [{low}, {high}]")
    return value


def sample_wav(layer, rate, base):
    for field in ("source_url", "license"):
        if not isinstance(layer.get(field), str) or not layer[field].strip():
            raise ValueError(f"wav layer: {field} is required")
    path = base / layer["path"]
    with wave.open(str(path), "rb") as source:
        channels = source.getnchannels()
        if (source.getsampwidth() != 2 or channels not in (1, 2)
                or source.getframerate() != rate):
            raise ValueError(f"{path.name}: use 16-bit mono/stereo WAV at {rate} Hz; run convert first")
        if source.getnframes() > 30 * rate:
            raise ValueError(f"{path.name}: WAV layers must be at most 30 seconds")
        pcm = struct.unpack(f"<{source.getnframes() * channels}h", source.readframes(source.getnframes()))
    return [sum(pcm[i:i + channels]) / (channels * 32768) for i in range(0, len(pcm), channels)]


def synth(layer, rate, rng):
    duration = number(layer, "duration", 0.01, 10)
    attack = number(layer, "attack", 0.001, duration, 0.005)
    decay = number(layer, "decay", 0.1, 25, 2)
    count = round(duration * rate)
    if layer["type"] == "tone":
        f0 = number(layer, "hz", 10, rate / 2)
        f1 = number(layer, "end_hz", 10, rate / 2, f0)
        def raw(t):
            return math.sin(math.tau * (f0 * t + (f1 - f0) * t * t / (2 * duration)))
    elif layer["type"] == "noise":
        smoothing = number(layer, "smoothing", 0, 0.999, 0)
        last = 0
        def raw(t):
            nonlocal last
            last = smoothing * last + (1 - smoothing) * rng.uniform(-1, 1)
            return last
    else:
        raise ValueError(f"unknown layer type: {layer['type']}")
    result = []
    for i in range(count):
        t = i / rate
        release = 1 - i / (count - 1)
        result.append(raw(t) * min(1, t / attack) * release ** decay)
    return result


def render(recipe, rate, base):
    seed = number(recipe, "seed", 0, 2**32 - 1, 0)
    rng = random.Random(seed)
    if not isinstance(recipe.get("layers"), list) or not 1 <= len(recipe["layers"]) <= 24:
        raise ValueError("layers: expected a list of 1 to 24 layers")
    output = []
    for layer in recipe["layers"]:
        start = round(rate * number(layer, "at", 0, 10, 0))
        gain = number(layer, "gain", 0, 2, 1)
        samples = sample_wav(layer, rate, base) if layer["type"] == "wav" else synth(layer, rate, rng)
        output.extend([0.0] * max(0, start + len(samples) - len(output)))
        for i, value in enumerate(samples, start):
            output[i] += gain * value
    overlap = round(rate * number(recipe, "loop_overlap", 0, 5, 0))
    if overlap:
        if overlap < 2 or overlap * 2 >= len(output):
            raise ValueError("loop_overlap must be shorter than half the render")
        head = []
        for i in range(overlap):
            blend = (1 - math.cos(math.pi * i / (overlap - 1))) / 2
            head.append(output[i - overlap] * (1 - blend) + output[i] * blend)
        output = head + output[overlap:-overlap]
    peak = max(map(abs, output), default=0)
    if not peak:
        raise ValueError("recipe produced silence")
    scale = min(1, PEAK / peak) * PCM_MAX
    return struct.pack(f"<{len(output)}h", *(round(value * scale) for value in output))


def write_wav(path, pcm, rate, force):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb" if force else "xb") as fp, wave.open(fp, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(pcm)


def main(argv=None):
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipes", type=Path, default=DEFAULT_RECIPES)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check", help="check available audio tools")
    build = sub.add_parser("build", help="render one or all recipes to WAV")
    build.add_argument("name", help="recipe ID or 'all'")
    build.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    build.add_argument("--force", action="store_true", help="allow overwriting existing output")
    convert = sub.add_parser("convert", help="convert imported audio using FFmpeg")
    convert.add_argument("source", type=Path)
    convert.add_argument("destination", type=Path)
    convert.add_argument("--trim-start", type=float)
    convert.add_argument("--duration", type=float)
    args = parser.parse_args(argv)
    try:
        if args.action == "check":
            print(f"Python: {sys.executable}")
            for executable in ("ffmpeg", "audacity"):
                print(f"{executable}: {shutil.which(executable) or 'not on PATH (optional)'}")
            return 0
        data = json.loads(args.recipes.read_text(encoding="utf-8"))
        if data.get("version") != 1:
            raise ValueError("unsupported recipe version")
        rate = number(data, "sample_rate", 8000, 96000)
        if type(rate) is not int:
            raise ValueError("sample_rate must be an integer")
        if args.action == "convert":
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise ValueError("FFmpeg not on PATH; see docs/sfx-workflow.md")
            if args.source.resolve() == args.destination.resolve() or args.destination.suffix.lower() != ".wav":
                raise ValueError("destination must be a different .wav file")
            cmd = [ffmpeg, "-nostdin", "-n", "-i", str(args.source.resolve())]
            if args.trim_start is not None:
                cmd += ["-ss", str(number(vars(args), "trim_start", 0, 86400))]
            if args.duration is not None:
                cmd += ["-t", str(number(vars(args), "duration", 0.01, 30))]
            args.destination.parent.mkdir(parents=True, exist_ok=True)
            cmd += ["-vn", "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", str(args.destination.resolve())]
            return subprocess.run(cmd, check=False).returncode
        recipes = data["effects"]
        names = list(recipes) if args.name == "all" else [args.name]
        if not names or not isinstance(recipes, dict):
            raise ValueError("effects must be a nonempty object")
        paths = {}
        for name in names:
            if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in name):
                raise ValueError(f"invalid recipe ID: {name}")
            if name not in recipes:
                raise ValueError(f"unknown recipe: {name}. Available: {', '.join(recipes)}")
            path = args.out / f"{name}.wav"
            if path.exists() and not args.force:
                raise FileExistsError(f"{path} already exists (use --force to replace it)")
            paths[name] = path
        for name, path in paths.items():
            write_wav(path, render(recipes[name], rate, args.recipes.resolve().parent), rate, args.force)
            print(path)
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, wave.Error, struct.error) as error:
        print(f"SFX: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
