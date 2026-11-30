#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

EXIT_DRIFT = 1
EXIT_ERROR = 2

PCLNTAB_MAGIC = 0xFFFFFFF1

FUNC_CLEARCUT_LOG = "clearcut.(*Client).Log"
FUNC_CLEARCUT_FORWARD = "language_server.(*Server).handleUpstreamClearcutForwarding"

RET_ARM64 = struct.pack("<I", 0xD65F03C0)
RET_X64 = b"\xc3"


class PatchError(Exception):
    pass


def is_native_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            head = fh.read(4)
    except OSError:
        return False
    return head in (b"\xcf\xfa\xed\xfe", b"\x7fELF")


def find_text_section(data: bytes | bytearray) -> tuple[int, int, int, str]:
    try:
        if data[:4] == b"\xcf\xfa\xed\xfe":
            return _macho_text(data)
        if data[:4] == b"\x7fELF":
            return _elf_text(data)
    except (IndexError, OverflowError, struct.error) as exc:
        raise PatchError(f"truncated or malformed binary header: {exc}") from exc
    raise PatchError("unrecognised binary container (expected Mach-O or ELF)")


def _macho_text(data: bytes | bytearray) -> tuple[int, int, int, str]:
    if len(data) < 32:
        raise PatchError("truncated Mach-O header")
    ncmds, sizeofcmds = struct.unpack_from("<II", data, 16)
    cputype = struct.unpack_from("<I", data, 4)[0]
    arch = {0x0100000C: "arm64", 0x01000007: "x86-64"}.get(cputype)
    if arch is None:
        raise PatchError(f"unsupported Mach-O cputype {cputype:#x}")
    if 32 + sizeofcmds > len(data):
        raise PatchError("truncated Mach-O load commands")
    off = 32
    cmd_end = 32 + sizeofcmds
    for _ in range(ncmds):
        if off + 8 > cmd_end:
            raise PatchError(f"truncated Mach-O load command at {off:#x}")
        cmd, size = struct.unpack_from("<II", data, off)
        if size < 8 or off + size > cmd_end:
            raise PatchError(f"malformed Mach-O load command at {off:#x} (size={size})")
        if cmd == 0x19:
            if size < 72:
                raise PatchError(f"truncated Mach-O segment command at {off:#x}")
            nsects = struct.unpack_from("<I", data, off + 64)[0]
            sect = off + 72
            if sect + nsects * 80 > off + size:
                raise PatchError("truncated Mach-O segment sections")
            for _ in range(nsects):
                if data[sect : sect + 16].rstrip(b"\0") == b"__text":
                    addr, sz, offset = struct.unpack_from("<QQI", data, sect + 32)
                    if offset > len(data) or offset + sz > len(data):
                        raise PatchError("truncated __text section in Mach-O")
                    return addr, offset, sz, arch
                sect += 80
        off += size
    raise PatchError("__text section not found in Mach-O")


def _elf_go_text_start(
    data: bytes | bytearray,
    sections: dict[bytes, tuple[int, int, int]],
) -> int:
    # External-linked CGO ELF binaries place CRT startup before Go's runtime.text
    # inside .text; pclntab entryoff values are relative to moduledata.text.
    if b".go.module" in sections:
        mod_va, mod_off, mod_size = sections[b".go.module"]
        if mod_size >= 0xA8:
            if mod_off > len(data) or mod_off + 0xA8 > len(data):
                raise PatchError("truncated .go.module section in ELF")
            text_start = struct.unpack_from("<Q", data, mod_off + 0xA0)[0]
            if text_start:
                return text_start
            if b".rela.dyn" in sections:
                _rela_va, rela_off, rela_size = sections[b".rela.dyn"]
                if rela_off > len(data) or rela_off + rela_size > len(data):
                    raise PatchError("truncated .rela.dyn section in ELF")
                needle = struct.pack("<Q", mod_va + 0xA0)
                pos = rela_off
                rela_end = rela_off + rela_size
                while True:
                    hit = data.find(needle, pos, rela_end)
                    if hit < 0:
                        break
                    if (hit - rela_off) % 24 == 0 and hit + 24 <= rela_end:
                        return struct.unpack_from("<Q", data, hit + 16)[0]
                    pos = hit + 1
    try:
        base, _ = find_pclntab(data)
    except PatchError:
        return 0
    return struct.unpack_from("<Q", data, base + 24)[0]


def _elf_text(data: bytes | bytearray) -> tuple[int, int, int, str]:
    if len(data) < 64:
        raise PatchError("truncated ELF header")
    if data[4] != 2 or data[5] != 1:
        raise PatchError("only 64-bit little-endian ELF is supported")
    machine = struct.unpack_from("<H", data, 18)[0]
    arch = {0xB7: "arm64", 0x3E: "x86-64"}.get(machine)
    if arch is None:
        raise PatchError(f"unsupported ELF machine {machine:#x}")
    shoff = struct.unpack_from("<Q", data, 40)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 58)
    if (
        shentsize < 64
        or shnum == 0
        or shstrndx >= shnum
        or shoff > len(data)
        or shoff + shnum * shentsize > len(data)
    ):
        raise PatchError("malformed ELF section header table")
    strtab_sh = shoff + shstrndx * shentsize
    strtab_off, strtab_size = struct.unpack_from("<QQ", data, strtab_sh + 24)
    if strtab_off > len(data) or strtab_off + strtab_size > len(data):
        raise PatchError("truncated ELF section string table")
    sections: dict[bytes, tuple[int, int, int]] = {}
    for i in range(shnum):
        sh = shoff + i * shentsize
        nameoff = struct.unpack_from("<I", data, sh)[0]
        if nameoff >= strtab_size:
            raise PatchError("ELF section name offset out of range")
        end = data.find(b"\0", strtab_off + nameoff, strtab_off + strtab_size)
        if end < 0:
            raise PatchError("unterminated ELF section name")
        name = bytes(data[strtab_off + nameoff : end])
        addr, offset, size = struct.unpack_from("<QQQ", data, sh + 16)
        sections[name] = (addr, offset, size)
    if b".text" not in sections:
        raise PatchError(".text section not found in ELF")
    text_addr, text_off, text_size = sections[b".text"]
    if text_off > len(data) or text_off + text_size > len(data):
        raise PatchError("truncated .text section in ELF")
    text_start = _elf_go_text_start(data, sections)
    if text_start:
        if not (text_addr <= text_start < text_addr + text_size):
            raise PatchError(
                f"Go text start {text_start:#x} outside ELF .text "
                f"[{text_addr:#x}, {text_addr + text_size:#x})"
            )
        delta = text_start - text_addr
        text_addr += delta
        text_off += delta
        text_size -= delta
    return text_addr, text_off, text_size, arch


def find_pclntab(data: bytes | bytearray) -> tuple[int, int]:
    magic = struct.pack("<I", PCLNTAB_MAGIC) + b"\x00\x00"
    pos = 0
    while True:
        i = data.find(magic, pos)
        if i < 0:
            raise PatchError("Go pclntab not found")
        pos = i + 1
        if i + 72 > len(data):
            continue
        if data[i + 6] not in (1, 2, 4) or data[i + 7] != 8:
            continue
        nfunc = struct.unpack_from("<Q", data, i + 8)[0]
        if not 1000 < nfunc < 5_000_000:
            continue
        fn_off = struct.unpack_from("<Q", data, i + 32)[0]
        if i + fn_off + 16 > len(data):
            continue
        head = data[i + fn_off : i + fn_off + 16]
        if not head or not all(0x20 <= c < 0x7F or c == 0 for c in head):
            continue
        return i, nfunc


def build_functions(data: bytes | bytearray) -> dict[str, tuple[int, int] | None]:
    base, nfunc = find_pclntab(data)
    try:
        fnstart = base + struct.unpack_from("<Q", data, base + 32)[0]
        pcln = base + struct.unpack_from("<Q", data, base + 64)[0]

        funcs: dict[str, tuple[int, int] | None] = {}
        for i in range(nfunc):
            off = pcln + i * 8
            if off + 16 > len(data):
                break
            entryoff, funcoff = struct.unpack_from("<II", data, off)
            next_entryoff = struct.unpack_from("<I", data, off + 8)[0]
            rec = pcln + funcoff
            if rec + 8 > len(data):
                continue
            nameoff = struct.unpack_from("<i", data, rec + 4)[0]
            start = fnstart + nameoff
            if start < 0:
                continue
            end = data.find(b"\x00", start, start + 1024)
            if end < 0:
                continue
            try:
                name = data[start:end].decode("ascii")
            except UnicodeDecodeError:
                continue
            size = max(0, next_entryoff - entryoff)
            short = name.rsplit("/", 1)[-1]
            if short not in funcs:
                funcs[short] = (entryoff, size)
            else:
                prev = funcs[short]
                if prev is not None and prev[0] != entryoff:
                    funcs[short] = None
    except (IndexError, OverflowError, struct.error) as exc:
        raise PatchError(f"truncated or malformed Go pclntab: {exc}") from exc
    if not funcs:
        raise PatchError("functab produced no symbols")
    return funcs


def _validate_entry_target(
    symbol: str,
    data: bytes | bytearray,
    funcs: dict[str, tuple[int, int] | None],
    text_off: int,
    text_size: int,
    arch: str,
) -> tuple[int, int, bytes]:
    if symbol not in funcs:
        raise PatchError(f"symbol not found: {symbol}")
    entry = funcs[symbol]
    if entry is None:
        raise PatchError(f"ambiguous duplicate symbol: {symbol}")
    entryoff, size = entry
    blob = RET_ARM64 if arch == "arm64" else RET_X64
    if arch == "arm64" and entryoff % 4 != 0:
        raise PatchError(
            f"unaligned arm64 symbol entry: {symbol} (entryoff={entryoff:#x})"
        )
    if size < len(blob):
        raise PatchError(
            f"symbol too small to patch: {symbol} (size={size}, need={len(blob)})"
        )
    off = text_off + entryoff
    if entryoff < 0 or entryoff + len(blob) > text_size or off + len(blob) > len(data):
        raise PatchError(
            f"symbol outside executable text section: {symbol} "
            f"(entryoff={entryoff:#x}, text_size={text_size:#x})"
        )
    return entryoff, size, blob


def _patch_entry_ret(
    tag: str,
    symbol: str,
    data: bytearray,
    funcs: dict[str, tuple[int, int] | None],
    text_va: int,
    text_off: int,
    text_size: int,
    arch: str,
) -> tuple[bool, str]:
    entryoff, _size, blob = _validate_entry_target(
        symbol, data, funcs, text_off, text_size, arch
    )
    off = text_off + entryoff
    if bytes(data[off : off + len(blob)]) == blob:
        return False, f"[{tag}] {symbol}: already disabled"
    data[off : off + len(blob)] = blob
    return True, (
        f"[{tag}] {symbol}: entry {text_va + entryoff:#x} -> "
        f"ret ({blob.hex(' ')})"
    )


def patch_disable_clearcut(
    data: bytearray,
    funcs: dict[str, tuple[int, int] | None],
    text_va: int,
    text_off: int,
    text_size: int,
    arch: str,
) -> list[tuple[bool, str]]:
    # Both functions return void in Go's register ABI; an early return from
    # handleUpstreamClearcutForwarding produces an empty HTTP 200 OK matching
    # the server's built-in dev-mode /clearcut_proxy no-op response.
    return [
        _patch_entry_ret(
            "Clearcut", FUNC_CLEARCUT_LOG, data, funcs, text_va, text_off, text_size, arch
        ),
        _patch_entry_ret(
            "ClearcutProxy",
            FUNC_CLEARCUT_FORWARD,
            data,
            funcs,
            text_va,
            text_off,
            text_size,
            arch,
        ),
    ]


def _extract_adhoc_safe_entitlements(src_path: Path) -> bytes | None:
    if sys.platform != "darwin" or not src_path.exists():
        return None
    res = subprocess.run(
        ["codesign", "-d", "--entitlements", ":-", str(src_path)],
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        stderr = (res.stderr or b"").decode("utf-8", errors="replace").strip()
        if "code object is not signed at all" in stderr.lower():
            return None
        raise PatchError(
            f"failed to extract entitlements from {src_path}: {stderr or f'exit {res.returncode}'}"
        )
    raw_xml = res.stdout.strip()
    if not raw_xml:
        return None
    if not raw_xml.startswith(b"<?xml"):
        raise PatchError(f"unexpected entitlements output from codesign on {src_path}")
    try:
        ent = plistlib.loads(raw_xml)
    except (plistlib.InvalidFileException, ValueError) as exc:
        raise PatchError(f"invalid entitlements plist on {src_path}: {exc}") from exc
    if not isinstance(ent, dict):
        raise PatchError(f"unexpected entitlements plist type on {src_path}")
    filtered = {
        k: v
        for k, v in ent.items()
        if not k.startswith("com.apple.developer.")
        and k not in ("keychain-access-groups", "com.apple.application-identifier")
    }
    return plistlib.dumps(filtered) if filtered else None


def _extract_identifier(src_path: Path) -> str | None:
    # Signing a temp path without --identifier bakes "<name>.tmp.<pid>" into the
    # code directory, breaking TCC and keychain bindings that match the original identifier.
    if sys.platform != "darwin" or not src_path.exists():
        return None
    res = subprocess.run(
        ["codesign", "-d", "--verbose=2", str(src_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"^Identifier=(.+)$", res.stderr or res.stdout, re.MULTILINE)
    return m.group(1).strip() if m else None


def resign(
    path: Path,
    entitlements_xml: bytes | None = None,
    identifier: str | None = None,
) -> None:
    if sys.platform != "darwin":
        return
    ent_file = None
    try:
        cmd = ["codesign", "--force", "--sign", "-", "--options", "runtime"]
        if identifier:
            cmd.extend(["--identifier", identifier])
        if entitlements_xml:
            fd, ent_file = tempfile.mkstemp(suffix=".entitlements.plist")
            os.write(fd, entitlements_xml)
            os.close(fd)
            cmd.extend(["--entitlements", ent_file])
        cmd.append(str(path))
        subprocess.run(cmd, check=True, capture_output=True)
        subprocess.run(
            ["codesign", "--verify", "--verbose=1", str(path)],
            check=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or b"").decode("utf-8", errors="replace").strip()
        raise PatchError(f"codesign failed on {path}: {stderr or exc}") from exc
    finally:
        if ent_file and os.path.exists(ent_file):
            os.unlink(ent_file)


def write_atomic_signed(dst: Path, data: bytearray) -> None:
    # Write and sign a fresh inode before os.replace so macOS refreshes the vnode
    # cs_blob cache instead of sending SIGKILL (Code Signature Invalid).
    is_macho = data[:4] == b"\xcf\xfa\xed\xfe"
    if is_macho and sys.platform != "darwin":
        raise PatchError("cannot patch Mach-O binary on non-macOS host (codesign required)")
    ent_xml = _extract_adhoc_safe_entitlements(dst) if is_macho else None
    ident = _extract_identifier(dst) if is_macho else None

    tmp: Path | None = None
    try:
        try:
            with tempfile.NamedTemporaryFile(
                dir=dst.parent,
                prefix=f".{dst.name}.tmp.",
                delete=False,
            ) as fh:
                tmp = Path(fh.name)
                fh.write(data)
            try:
                mode = stat.S_IMODE(dst.stat().st_mode)
            except FileNotFoundError:
                mode = 0o755
            tmp.chmod(mode)
            if is_macho:
                resign(tmp, entitlements_xml=ent_xml, identifier=ident)
            os.replace(tmp, dst)
        except PermissionError as exc:
            raise PatchError(
                f"cannot overwrite {dst} ({exc.strerror or 'access denied'})"
            ) from exc
    except Exception:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def discover_binaries() -> list[Path]:
    home = Path.home()
    candidates = [home / ".local" / "bin" / "agy"]
    which_cli = shutil.which("agy")
    if which_cli:
        candidates.append(Path(which_cli))

    discovered: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_file() or not is_native_binary(resolved):
            continue
        seen.add(resolved)
        discovered.append(resolved)
    return discovered


def apply_pipeline(data: bytearray) -> list[tuple[bool, str]]:
    text_va, text_off, text_size, arch = find_text_section(data)
    funcs = build_functions(data)
    if "store.ParseSettingsFile" not in funcs and "updater.CheckForUpdate" not in funcs:
        raise PatchError(
            "not an agy CLI binary (Desktop language_server is not supported by this package)"
        )
    return patch_disable_clearcut(data, funcs, text_va, text_off, text_size, arch)


def _verify_macho_signature(path: Path) -> bool:
    if sys.platform != "darwin":
        return True
    res = subprocess.run(
        ["codesign", "--verify", "--verbose=1", str(path)],
        capture_output=True,
        check=False,
    )
    return res.returncode == 0


def locate_symbols(src: Path) -> bool:
    data = src.read_bytes()
    text_va, text_off, text_size, arch = find_text_section(data)
    funcs = build_functions(data)
    print(f"[i] binary : {src}")
    print(
        f"[i] target : arch={arch} text_va={text_va:#x} "
        f"text_off={text_off:#x} symbols={len(funcs)}"
    )
    all_valid = True
    for key in (FUNC_CLEARCUT_LOG, FUNC_CLEARCUT_FORWARD):
        if key not in funcs:
            print(f"[i] symbol : {key} -> MISSING")
            all_valid = False
            continue
        if funcs[key] is None:
            print(f"[i] symbol : {key} -> AMBIGUOUS")
            all_valid = False
            continue
        try:
            eoff, sz, _ = _validate_entry_target(key, data, funcs, text_off, text_size, arch)
        except PatchError as exc:
            print(f"[i] symbol : {key} -> INVALID ({exc})")
            all_valid = False
            continue
        print(f"[i] symbol : {key} -> {text_va + eoff:#x} (size={sz:#x})")
    return all_valid


def process_binary(src: Path, *, mode: str) -> int:
    try:
        raw = src.read_bytes()
    except OSError as exc:
        print(f"patch-context {src}: cannot read binary: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if mode == "apply" and raw[:4] == b"\xcf\xfa\xed\xfe" and sys.platform != "darwin":
        print(
            f"patch-context {src}: cannot patch Mach-O binary on non-macOS host (codesign required)",
            file=sys.stderr,
        )
        return EXIT_ERROR

    data = bytearray(raw)
    try:
        results = apply_pipeline(data)
    except PatchError as exc:
        print(f"patch-context {src}: {exc}", file=sys.stderr)
        return EXIT_ERROR

    code_changed = [msg for did_change, msg in results if did_change]
    changed = list(code_changed)
    is_macho = sys.platform == "darwin" and raw[:4] == b"\xcf\xfa\xed\xfe"
    sig_invalid = False

    if is_macho and not code_changed and not _verify_macho_signature(src):
        sig_invalid = True
        changed.append("[Codesign] Mach-O code signature invalid")

    if not changed:
        print(f"[satisfied] {src}")
        return 0

    if mode == "check":
        for msg in changed:
            print(f"[drift] {src}: {msg}")
        return EXIT_DRIFT

    try:
        pre_verify = bytearray(data)
        pre_results = apply_pipeline(pre_verify)
        if any(did_change for did_change, _ in pre_results):
            raise PatchError("in-memory pre-write verification failed")

        if code_changed or sig_invalid:
            write_atomic_signed(src, data)
        print(f"[applied] {src}")

        verify_data = bytearray(src.read_bytes())
        verify_results = apply_pipeline(verify_data)
        if any(did_change for did_change, _ in verify_results):
            raise PatchError("post-write verification failed")
        if is_macho and not _verify_macho_signature(src):
            raise PatchError("post-write Mach-O signature verification failed")
    except (OSError, PatchError) as exc:
        print(f"patch-context {src}: {exc}", file=sys.stderr)
        return EXIT_ERROR

    print(f"[verified] {src}")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("check", "apply"), default="check")
    ap.add_argument(
        "--binary",
        action="append",
        default=[],
        type=Path,
        help="target binary path (repeatable; defaults to auto-discovered agy)",
    )
    ap.add_argument("--locate", action="store_true", help="print target symbols only")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.binary:
        targets = []
        for path in args.binary:
            expanded = path.expanduser()
            if not expanded.is_file():
                print(f"patch-context {expanded}: no such file", file=sys.stderr)
                return EXIT_ERROR
            targets.append(expanded.resolve())
    else:
        targets = discover_binaries()

    if not targets:
        print("patch-context: no binaries found; specify --binary", file=sys.stderr)
        return EXIT_ERROR

    if args.locate:
        missing = False
        try:
            for target in targets:
                if not locate_symbols(target):
                    missing = True
        except (OSError, PatchError) as exc:
            print(f"patch-context: {exc}", file=sys.stderr)
            return EXIT_ERROR
        return EXIT_ERROR if missing else 0

    rc = 0
    for target in targets:
        one_rc = process_binary(target, mode=args.mode)
        rc = max(rc, one_rc)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
