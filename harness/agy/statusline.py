#!/usr/bin/env python3
import argparse
import json
import logging
import os
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from fractions import Fraction
from pathlib import Path

logger = logging.getLogger(__name__)
CONFIG_DIR = Path.home() / ".gemini/antigravity-cli"
BAR_WIDTH = 9
BAR_SCALE = 1_000_000
YELLOW_AT = 30
RED_AT = 50
AGY_REDUCED_LIMITS = frozenset({128_000, 256_000, 512_000})
EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
BAR_PALETTES = {
    "light": {
        "green": (136, 174, 163),
        "yellow": (201, 173, 115),
        "red": (206, 150, 145),
        "empty": (221, 226, 229),
        "filled_text": (32, 60, 52),
        "empty_text": (72, 81, 90),
    },
    "dark": {
        "green": (129, 169, 155),
        "yellow": (187, 160, 108),
        "red": (191, 137, 134),
        "empty": (40, 45, 50),
        "filled_text": (23, 45, 37),
        "empty_text": (217, 222, 227),
    },
}
YELLOW = "\033[33m"
RED = "\033[31m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"


def render_bar(pct: int, theme: str = "light") -> str:
    palette = BAR_PALETTES[theme]
    color = "red" if pct >= RED_AT else "yellow" if pct >= YELLOW_AT else "green"
    fill_bg = ";".join(map(str, palette[color]))
    empty_bg = ";".join(map(str, palette["empty"]))
    fill_fg = ";".join(map(str, palette["filled_text"]))
    empty_fg = ";".join(map(str, palette["empty_text"]))

    LABEL_W = 4

    pct_capped = max(0, min(100, pct))
    label = f"{pct_capped}%".ljust(LABEL_W)[:LABEL_W]
    filled = round(pct_capped * BAR_WIDTH / 100)
    filled = max(0, min(BAR_WIDTH, filled))

    out = []
    for i in range(BAR_WIDTH):
        bg = fill_bg if i < filled else empty_bg
        fg = fill_fg if i < filled else empty_fg
        ch = label[i] if i < LABEL_W else " "
        out.append(f"\033[22;1;48;2;{bg};38;2;{fg}m{ch}")
    out.append(RESET)
    return "".join(out)


def format_size(n: int) -> str:
    if n >= 1_000_000:
        m = n / 1_000_000
        return f"{m:g}M"
    if n >= 1_000:
        return f"{n // 1_000}k"
    return str(n)


def protobuf_fields(data: bytes) -> tuple[dict[int, int], dict[int, bytes]]:
    offset = 0
    varints: dict[int, int] = {}
    blobs: dict[int, bytes] = {}

    def varint() -> int:
        nonlocal offset
        value = 0
        for shift in range(0, 70, 7):
            if offset >= len(data):
                raise ValueError("truncated protobuf varint")
            byte = data[offset]
            offset += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError("invalid protobuf varint")

    while offset < len(data):
        key = varint()
        number, wire = key >> 3, key & 7
        if not number:
            raise ValueError("invalid protobuf field")
        if wire == 0:
            varints[number] = varint()
            continue
        if wire == 2:
            size = varint()
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
        else:
            raise ValueError(f"unsupported protobuf wire type: {wire}")
        end = offset + size
        if end > len(data):
            raise ValueError("truncated protobuf field")
        if wire == 2:
            blobs[number] = data[offset:end]
        offset = end
    return varints, blobs


def protobuf_bytes(data: bytes) -> dict[int, bytes]:
    return protobuf_fields(data)[1]


def packed_varints(data: bytes) -> list[int]:
    offset = 0
    values = []
    while offset < len(data):
        value = 0
        for shift in range(0, 70, 7):
            if offset >= len(data):
                raise ValueError("truncated protobuf varint")
            byte = data[offset]
            offset += 1
            value |= (byte & 127) << shift
            if byte < 128:
                values.append(value)
                break
        else:
            raise ValueError("invalid protobuf varint")
    return values


def parse_window_preset(raw: object, model_window: int = 0) -> int | None:
    if isinstance(raw, int) and not isinstance(raw, bool):
        if not (0 < raw <= 0xFFFFFFFF):
            return None
        return raw if model_window <= 0 or raw <= model_window else None
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    suffix = text[-1]
    if suffix == "%":
        if model_window <= 0:
            return None
        body = text[:-1]
        if not re.fullmatch(r"\d+(?:\.\d+)?", body):
            return None
        pct = Fraction(body)
        if pct <= 0 or pct > 100:
            return None
        value = int((pct * model_window) // 100)
        return value if 0 < value <= model_window else None
    if suffix in "KkMm":
        body = text[:-1]
        if not re.fullmatch(r"\d+(?:\.\d+)?", body):
            return None
        scale = 1_000 if suffix in "Kk" else 1_000_000
        num = Fraction(body)
        if num <= 0:
            return None
        value = int(num * scale)
    elif text.isascii() and text.isdigit():
        value = int(text)
    else:
        return None
    if not (0 < value <= 0xFFFFFFFF):
        return None
    if model_window > 0 and value > model_window:
        return None
    return value


def agy_payload_tokens(ctx: dict) -> int | None:
    usage = ctx.get("current_usage")
    if isinstance(usage, dict):
        billed = (
            int(usage.get("input_tokens") or 0)
            + int(usage.get("cache_creation_input_tokens") or 0)
            + int(usage.get("cache_read_input_tokens") or 0)
        )
        if billed > 0:
            return billed
    total = ctx.get("total_input_tokens")
    if isinstance(total, int | float) and not isinstance(total, bool):
        return max(0, int(total))
    return None


def bar_percentage(ctx: dict, used_tokens: int | None = None) -> int | None:
    if used_tokens is not None:
        return used_tokens * 100 // BAR_SCALE
    pct = ctx.get("used_percentage")
    if pct is None or isinstance(pct, bool):
        return None
    raw_window = ctx.get("context_window_size")
    window = (
        raw_window
        if isinstance(raw_window, int) and not isinstance(raw_window, bool) and raw_window > 0
        else BAR_SCALE
    )
    return int(pct * window // BAR_SCALE)


def agy_bucket(bucket):
    if not isinstance(bucket, dict) or bucket.get("disabled"):
        return None
    try:
        reset = datetime.fromisoformat(bucket.get("reset_time"))
    except (ValueError, TypeError):
        reset = None
    if reset and (reset.tzinfo is None or reset.timestamp() <= 86400):
        reset = None
    if "remaining_fraction" not in bucket:
        return (0.0, reset) if reset else None
    raw = bucket["remaining_fraction"]
    if isinstance(raw, bool):
        return None
    try:
        fraction = float(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    return (fraction, reset) if 0 <= fraction <= 1 else None


def format_model(model_id: str, fallback: str) -> str:
    if fallback:
        if fallback.endswith(")") and " (" in fallback:
            head, _, tail = fallback.rpartition(" (")
            if tail[:-1].lower() in EFFORTS:
                return head
        return fallback
    parts = [part for part in model_id.split("[")[0].split("-") if part]
    if parts and len(parts[-1]) == 8 and parts[-1].isdigit():
        parts.pop()
    if parts and parts[-1].lower() in EFFORTS:
        parts.pop()
    if parts and parts[-1].lower() == "preview":
        parts.pop()
    return " ".join(part.capitalize() for part in parts) or "?"


def agy_configured_limit(model_window: int = 0) -> int | None:
    return parse_window_preset(os.environ.get("AGY_CLI_AUTO_COMPACT_OVERRIDE"), model_window)


def badge_window(raw_window: int, compact_limit: int | None) -> int:
    if compact_limit is not None:
        return compact_limit if compact_limit in AGY_REDUCED_LIMITS else 0
    return raw_window if raw_window in AGY_REDUCED_LIMITS else 0


def app_data_dir() -> Path:
    env_dir = os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
    return Path(env_dir).expanduser() if env_dir else CONFIG_DIR


def agy_stats(data: dict) -> dict:
    raw_window = (data.get("context_window") or {}).get("context_window_size")
    model_window = (
        raw_window
        if isinstance(raw_window, int) and not isinstance(raw_window, bool) and raw_window > 0
        else 0
    )
    configured_limit = agy_configured_limit(model_window)
    base = {"compact_limit": configured_limit, "count": 0}
    conversation = data.get("conversation_id") or data.get("session_id")
    if (
        not isinstance(conversation, str)
        or not conversation
        or conversation in (".", "..")
        or Path(conversation).name != conversation
    ):
        return base
    path = app_data_dir() / "conversations" / f"{conversation}.db"
    try:
        if not path.exists() or not path.is_file():
            return base
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
        ) as db:
            compactions, last_checkpoint = db.execute(
                "SELECT COUNT(*), COALESCE(MAX(idx), -1) FROM steps "
                "WHERE step_type = 23 AND status = 3"
            ).fetchone()
            exec_row = db.execute(
                "SELECT data FROM executor_metadata ORDER BY idx DESC LIMIT 1"
            ).fetchone()
            gen_row = db.execute(
                "SELECT data FROM gen_metadata ORDER BY idx DESC LIMIT 1"
            ).fetchone()

        exec_limit = None
        if exec_row and exec_row[0]:
            checkpoint_cfg = protobuf_bytes(protobuf_bytes(exec_row[0]).get(10, b"")).get(2, b"")
            limit = protobuf_fields(checkpoint_cfg)[0].get(5, 0) if checkpoint_cfg else 0
            if limit > 0:
                exec_limit = limit

        last_billed = 0
        estimated_tokens = None
        cwm_limit = None
        step_indices = []
        if gen_row and gen_row[0]:
            outer_vars, outer = protobuf_fields(gen_row[0])
            if 2 in outer:
                step_indices = packed_varints(outer[2])
            elif 2 in outer_vars:
                step_indices.append(outer_vars[2])
            metadata = protobuf_bytes(outer.get(1, b""))
            if 4 in metadata:
                usage, _ = protobuf_fields(metadata[4])
                last_billed = usage.get(2, 0) + usage.get(4, 0) + usage.get(5, 0)
            cwm = protobuf_bytes(metadata.get(9, b"")).get(10, b"")
            cwm_vars = protobuf_fields(cwm)[0] if cwm else {}
            if cwm_vars.get(4, 0) > 0:
                cwm_limit = cwm_vars[4]
            estimated_tokens = cwm_vars.get(1)
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return base

    if last_checkpoint >= 0 and (
        not gen_row or not step_indices or max(step_indices) < last_checkpoint
    ):
        used_tokens = 0
    else:
        used_tokens = last_billed if last_billed > 0 else estimated_tokens
    return {
        "compact_limit": exec_limit or cwm_limit or configured_limit,
        "used_tokens": used_tokens,
        "count": compactions,
    }


def quota_segment(quota: dict, model_id: str = "") -> str:
    if not isinstance(quota, dict) or not quota:
        return ""
    # Antigravity sends the display name ("Claude Opus 5.5 (Medium)") as model.id.
    slug = model_id.lower()
    if slug.startswith(("claude", "gpt")):
        specs: tuple[tuple[tuple[str, ...], str, bool], ...] = (
            (("3p-5h",), "5h", True),
            (("3p-weekly",), "1w", False),
        )
    else:
        weekly = (
            ("gemini-weekly", "gemini-argon-wtu-weekly")
            if "argon" in slug
            else ("gemini-weekly",)
        )
        specs = ((("gemini-5h",), "5h", True), (weekly, "1w", False))
    parts = []
    for keys, label, show_reset in specs:
        buckets = (agy_bucket(quota.get(key)) for key in keys)
        picked = min(filter(None, buckets), key=lambda bucket: bucket[0], default=None)
        if picked is None:
            continue
        fraction, reset = picked
        remaining = round(fraction * 100)
        color = "" if remaining >= 50 else YELLOW if remaining >= 20 else RED
        seg = f"{DIM}{label}{RESET} {color}{remaining}%{RESET}"
        if show_reset and reset:
            seg += f" {DIM}{reset.astimezone():%H:%M}{RESET}"
        parts.append(seg)
    if not parts:
        return ""
    return " │ " + " │ ".join(parts)


def main() -> None:
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--theme", choices=BAR_PALETTES, default="light")
        args = parser.parse_args()
        data = json.load(sys.stdin)
        ctx = data.get("context_window") or {}
        stats = agy_stats(data)
        used_tokens = stats.get("used_tokens")
        if used_tokens is None:
            used_tokens = agy_payload_tokens(ctx)
        pct = bar_percentage(ctx, used_tokens)
        bar = "💤" if pct is None else render_bar(pct, args.theme)
        model_obj = data.get("model") or {}
        model_id = model_obj.get("id") or ""
        model_label = f"{BOLD}{format_model(model_id, model_obj.get('display_name') or '')}{RESET}"
        raw_window = ctx.get("context_window_size")
        model_window = (
            raw_window if isinstance(raw_window, int) and not isinstance(raw_window, bool) else 0
        )
        badge_size = badge_window(model_window, stats.get("compact_limit"))
        badge = f" {BOLD}{format_size(badge_size)}{RESET}" if badge_size else ""
        compactions = stats.get("count", 0)
        compact = f" │ ▸{compactions}◂" if compactions else ""
        limits = quota_segment(data.get("quota") or {}, model_id)
        print(f"{bar} {model_label}{badge}{limits}{compact}")
    except Exception as error:
        logger.exception("statusline failed")
        print(f"statusline error: {type(error).__name__}")


if __name__ == "__main__":
    main()
