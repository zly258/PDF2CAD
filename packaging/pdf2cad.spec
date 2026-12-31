# -*- coding: utf-8 -*-
"""
PyInstaller 打包配置（由 packaging/build_exe.py 调用，也可直接
`pyinstaller packaging/pdf2cad.spec`）。

目标：单目录 exe，只带必要依赖（仅打印版矢量 PDF，不含图片/扫描管线）
    解析：numpy / pdfplumber / pypdf
    OCR ：rapidocr_onnxruntime + onnxruntime（SHX 拓扑兜底，模型权重随包分发）
    GUI ：PySide6（纯原生风格桌面界面）
默认不含：Tkinter / opencv / Pillow / Tesseract / torch / tensorflow 等无关依赖

刻意不做两件事：
    - 不启用 UPX：避免杀软误报，启动也更快；
    - 不用 optimize=2：保留 docstring 与断言，行为与源码完全一致。
"""
import os

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

NAME = "PDF2CAD"

here = os.path.dirname(os.path.abspath(SPEC))   # noqa: F821  PyInstaller 注入 spec 文件路径
ROOT = os.path.dirname(here)                     # 项目根目录
PKG = os.path.join(ROOT, "pdf2cad")

# ---------------------------------------------------------------- 数据文件
datas = []
# 启动提示 / 关于窗口使用的支付宝二维码（裁剪后的纯码图片）
datas.append((os.path.join(PKG, "ui", "assets", "alipay_qr.png"), "pdf2cad/ui/assets"))
datas.append((os.path.join(PKG, "ui", "assets", "check_white.png"), "pdf2cad/ui/assets"))
# RapidOCR：config.yaml + models/*.onnx（约 16 MB）。
# 该库按自身 __file__ 定位模型，collect_data_files 会保持相对目录结构，冻结后可直接命中。
datas += collect_data_files("rapidocr_onnxruntime")

binaries = []
try:
    binaries += collect_dynamic_libs("onnxruntime")
except Exception:
    pass

hiddenimports = [
    "rapidocr_onnxruntime",
    "onnxruntime",
    # fontTools TTFont loads SFNT table implementations by name at runtime.
    # Keep the source cmap and existing outline-fallback paths importable
    # in the frozen Windows application; no external CJK fonts are bundled.
    "fontTools.ttLib.tables._c_m_a_p",
    "fontTools.ttLib.tables._g_l_y_f",
    "fontTools.ttLib.tables._h_e_a_d",
    "fontTools.ttLib.tables._m_a_x_p",
    "fontTools.ttLib.tables._l_o_c_a",
    "fontTools.ttLib.tables._p_o_s_t",
    "fontTools.ttLib.tables._h_m_t_x",
    "fontTools.ttLib.tables._h_h_e_a",
    # rapidocr 内部依赖（PyInstaller 对 rapidocr 的钩子不完善，手动带上）
    "pyclipper",
    "shapely",
    "yaml",
    # PySide6 GUI（PyInstaller 自带 PySide6 钩子）
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
]

# ---------------------------------------------------------------- 排除项
# 明确排除无关依赖，防止被间接引入而撑大体积
excludes = [
    "paddleocr", "paddle", "paddlepaddle",
    "pytesseract",
    # 旧 Tkinter / wxPython 界面已由 PySide6 取代，整体排除
    "tkinter",
    "wx",
    "torch", "torchvision", "torchaudio", "transformers", "tokenizers",
    "tensorflow", "tensorboard", "keras", "jax",
    "PyQt5", "PySide2", "gi",
    # 光栅管线已移除：构建环境若残留 cv2 / PIL 一并排除，防止被间接拉入
    "cv2", "PIL",
    "matplotlib", "scipy", "sklearn", "pandas", "sympy", "mpmath",
    "notebook", "IPython", "jupyter", "pytest",
    "unittest", "pydoc_data",
]

a = Analysis(  # noqa: F821
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[os.path.join(here, "runtime_hook.py")],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)  # noqa: F821

# ---------------------------------------------------------------- 体积裁剪
# 程序已不依赖 OpenCV / Pillow（仅打印版矢量 PDF 管线），无视频后端需要剔除；
# numpy 的 MKL/OpenBLAS 后端保留（矩阵最小二乘拟合需要），不做裁剪以免影响数值行为。

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,               # GUI 程序：不弹黑色控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name=NAME,
)

# 注：LICENSE / README 由 build_exe.copy_release_files() 在构建后复制到 exe 同级目录。
# 不放在 datas 里，是因为 datas 会把文件塞进 _internal/，用户看不到。
