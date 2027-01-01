# -*- coding: utf-8 -*-
"""build_release.py — 跨平台发布打包脚本（Windows / Linux 自动构建）。

    python packaging/build_release.py            # 清理、打包、冒烟并生成当前平台发布包
    python packaging/build_release.py --clean-only
    python packaging/build_release.py --skip-smoke

产物：
    Windows: dist/PDF2CAD-<version>-win64.7z
    Linux:   dist/PDF2CAD-<version>-linux64.tar.gz

设计要点与 build_exe.py 一致：
    - 单目录（onedir）PyInstaller 构建；
    - 打包前后复制 LICENSE / README 到可执行文件同级目录；
    - 打包后对冻结可执行文件做 `--version` 冒烟测试；
    - 归档内顶层目录统一为 `PDF2CAD/`，便于用户解压即用。
"""
import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = HERE / "pdf2cad.spec"
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "PDF2CAD"


def read_version() -> str:
    text = (ROOT / "pdf2cad" / "version.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', text)
    if not m:
        raise RuntimeError("无法从 pdf2cad/version.py 读取 __version__")
    return m.group(1).strip()


def platform_tag() -> tuple[str, str]:
    if sys.platform.startswith("win"):
        return "win64", ".7z"
    if sys.platform.startswith("linux"):
        return "linux64", ".tar.gz"
    raise RuntimeError(f"不支持的目标平台: {sys.platform}")


def bundle_dir() -> Path:
    return DIST / APP_NAME


def executable_path() -> Path:
    name = APP_NAME + (".exe" if sys.platform.startswith("win") else "")
    return bundle_dir() / name


def clean() -> None:
    for p in (BUILD, bundle_dir()):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
            print(f"已清理 {p}")
    egg = ROOT / "pdf2cad.egg-info"
    if egg.exists():
        shutil.rmtree(egg, ignore_errors=True)


def copy_release_files() -> None:
    app_dir = bundle_dir()
    if not app_dir.is_dir():
        return
    for name in ("LICENSE", "README.md", "README.en.md"):
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, app_dir / name)
            print(f"已复制 {name} -> {app_dir.relative_to(ROOT)}")


def run_pyinstaller() -> None:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)]
    print("+ " + " ".join(cmd))
    p = subprocess.run(cmd, cwd=str(ROOT))
    if p.returncode != 0:
        raise RuntimeError(f"PyInstaller 打包失败，退出码 {p.returncode}")


def smoke_test() -> bool:
    exe = executable_path()
    if not exe.is_file():
        print(f"FAIL: 未找到打包产物 {exe}")
        return False
    total = sum(f.stat().st_size for f in bundle_dir().rglob("*") if f.is_file())
    print(f"产物：{exe} ({exe.stat().st_size / 1048576.0:.1f} MB)，总体积 {total / 1048576.0:.1f} MB")

    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("PDF2CAD_SMOKE", "1")
    try:
        p = subprocess.run(
            [str(exe), "--version"],
            cwd=str(bundle_dir()),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        print("FAIL: --version 冒烟超时（180s）")
        return False
    if p.returncode != 0:
        print(f"FAIL: --version 退出码 {p.returncode}")
        print("  stdout:", (p.stdout or "")[-800:])
        print("  stderr:", (p.stderr or "")[-1200:])
        return False
    print(f"  [OK] --version: {(p.stdout or p.stderr or '').strip()[:200]}")

    err_log = bundle_dir() / "error.log"
    if err_log.is_file():
        print("  [WARN] 运行产生 error.log：")
        print("    " + err_log.read_text(encoding="utf-8", errors="replace")[-1200:].replace("\n", "\n    "))
        return False
    return True


def _find_7z():
    cands = [
        "7z",
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
    ]
    for cand in cands:
        if os.path.isabs(cand):
            if os.path.isfile(cand):
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def package_windows_7z(out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    seven_z = _find_7z()
    if seven_z:
        cmd = [
            seven_z, "a", "-t7z", "-m0=lzma2", "-mx=7", "-mmt=on",
            str(out_path.resolve()), APP_NAME,
        ]
        rc = subprocess.call(cmd, cwd=str(DIST))
        if rc == 0 and out_path.exists():
            return out_path
        raise RuntimeError(f"7z 压缩失败，退出码 {rc}")
    try:
        import py7zr  # type: ignore
    except ImportError as exc:
        raise RuntimeError("未找到 7-Zip（7z.exe）且未安装 py7zr；请安装 7-Zip 或执行 pip install py7zr") from exc
    with py7zr.SevenZipFile(out_path, "w") as zf:
        zf.writeall(bundle_dir(), arcname=APP_NAME)
    return out_path


def package_linux_targz(out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    with tarfile.open(out_path, "w:gz") as tf:
        tf.add(str(bundle_dir()), arcname=APP_NAME)
    return out_path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Build PDF2CAD release archive for the current platform.")
    ap.add_argument("--clean-only", action="store_true", help="只清理构建目录")
    ap.add_argument("--skip-smoke", action="store_true", help="跳过产物冒烟测试")
    ap.add_argument("--out-dir", default=str(DIST), help="输出目录（默认 dist）")
    args = ap.parse_args()

    if args.clean_only:
        clean()
        return 0

    plat, suffix = platform_tag()
    version = read_version()
    out_path = Path(args.out_dir) / f"PDF2CAD-{version}-{plat}{suffix}"
    print(f"PDF2CAD v{version} / {plat} / Python {sys.version.split()[0]} / {platform.platform()}")

    clean()
    run_pyinstaller()
    copy_release_files()

    if not args.skip_smoke and not smoke_test():
        print("产物冒烟测试失败，终止发布打包。")
        return 1

    if plat == "win64":
        arc = package_windows_7z(out_path)
    else:
        arc = package_linux_targz(out_path)

    size_mb = arc.stat().st_size / 1048576.0
    print("")
    print("打包完成 ✓")
    print(f"  文件   : {arc}")
    print(f"  大小   : {size_mb:.2f} MB")
    print(f"  SHA256 : {sha256_file(arc)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
