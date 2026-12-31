# -*- coding: utf-8 -*-
# PDF2CAD — 打印 PDF 图纸转 DXF
# Copyright (C) 2026 zhangly1403 <zhangly1403@gmail.com>
#
# 本程序为自由软件：您可依据 GNU 通用公共许可证（GPL）第 3 版或您选择的
# 任何更新版本条款重新分发和/或修改它。
#
# 本程序基于“有用”之目的分发，但不提供任何担保，甚至不含适销性或
# 特定用途适用性的默示担保。详见 GNU 通用公共许可证。
#
# 您应已随本程序收到 GNU 通用公共许可证副本；若无，请见
# <https://www.gnu.org/licenses/>。
"""基础矩阵运算、颜色映射、AIGDT 工程符号解码与全自动防乱码编码器（参考脚本 §1）。"""
from functools import lru_cache
import math
import re


# 1. 基础矩阵运算、颜色映射、AIGDT 工程符号解码与全自动防乱码编码器
# ==============================================================================

# 严格映射为符合国标机械制图且 100% 属于 GB2312 (gbcbig.shx) 字库的字符，杜绝 4 字节 GB18030 错位乱码
GDT_SYMBOL_MAP = {
    "n": "Φ",
    "`": "±",
    "x": "深",
    "v": "锪平",
    "w": "∨",
    "b": "⊥",
    "f": "∥",
    "g": "↑",
    "j": "⊕",
    "r": "◎",
    "e": "○",
    "a": "∠",
    "c": "○",
    "d": "∥",
    "h": "⌒",
    "i": "⌯",
    "k": "⌓",
    "l": "⌖",
    "m": "Ⓜ",
    "s": "Ⓢ",
    "p": "Ⓟ",
    "u": "↕",
    "y": "锥度",
    "z": "斜度",
}

ANNOTATION_LAYERS_KEYWORDS = (
    "DIM", "TXT", "TEXT", "ANNO", "LEADER", "WELD", "GRID", "AXIS_NUM", "TABLE",
    "NOTE", "CALLOUT", "LABEL", "SYMBOL", "MARK", "TAG",
    "螺栓", "载荷", "标注", "文字", "引线", "尺寸", "说明", "符号", "焊缝", "轴号", "表格", "技术要求"
)
GEOMETRY_LAYERS_KEYWORDS = (
    "DRAW", "HATCH", "CENTER", "DASH", "HIDE", "HIDDEN", "DIVIDE", "TK", "TC_ATTRIB", "MAX-",
    "WALL", "AXIS", "CONT", "OUTLINE", "VISIBLE", "SECT", "实线", "虚线", "中心", "剖面", "轮廓", "墙", "轴线"
)
TITLE_OR_FRAME_KEYWORDS = ("TK", "TC_ATTRIB", "MAX-", "TITLE", "BORDER", "FRAME", "图框", "标题")

# 标准四层关键字（标准图层分层输出用）：文字 / 标注 / 图框，其余归轮廓
STANDARD_TEXT_KEYWORDS = ("TXT", "TEXT", "HZ", "汉字", "注释", "说明", "文字", "表格", "TABLE", "技术要求", "NOTES")
STANDARD_DIM_KEYWORDS = ("DIM", "尺寸", "标注", "引线", "LEADER", "公差", "TOL")
# 标准图层的显示名（zh / en / bilingual 三种命名）与 ACI 表颜色
STANDARD_LAYER_NAMES = {
    "TEXT":     {"zh": "文字",   "en": "TEXT",    "bilingual": "TEXT-文字"},
    "DIM":      {"zh": "标注",   "en": "DIM",     "bilingual": "DIM-标注"},
    "CONTOUR":  {"zh": "轮廓",   "en": "CONTOUR", "bilingual": "CONTOUR-轮廓"},
    "FRAME":    {"zh": "图框",   "en": "FRAME",   "bilingual": "FRAME-图框"},
}

# 预编译正则，消除高频调用时的重复正则查找开销
_RE_RESTORE_1 = re.compile(r'([a-zA-Z]\.:)(?=[A-Za-z0-9])')
_RE_RESTORE_2 = re.compile(r'\.(?=[A-Za-z]{2,})')
_RE_DECIMAL_PLACEHOLDER = re.compile(r'(?<![A-Za-z0-9])(?:[Xx]+|[0-9]+)\.[Xx]+(?![A-Za-z0-9])')
_RE_DECIMAL_COMMA = re.compile(r'^(\d+),(\d+)(.*)$')
_RE_RESTORE_3 = re.compile(r',(?=[A-Za-z])')
_RE_RESTORE_4 = re.compile(r'([a-z]{2,})([A-Z][a-z]{2,})')
_RE_RESTORE_5 = re.compile(r'([A-Za-z]{6,})')
_RE_SYMBOL_ILLEGAL = re.compile(
    r'[\x00-\x1f\x7f<>/?":;*|,=`\\&\s()\[\]{}（）【】｛｝！！＃＄％＾＆－＿＋＝、。·．]+'
)
_RE_MULTI_UNDERSCORE = re.compile(r'_+')
_RE_PHI_SPACE = re.compile(r'Ø\s*')
_RE_DIM_NUM = re.compile(r'^(\d+(?:\.\d+)?)(.*)$')


@lru_cache(maxsize=512)
def is_title_or_frame_layer(layer_name):
    lu = str(layer_name).upper()
    return any(k in lu for k in TITLE_OR_FRAME_KEYWORDS)


@lru_cache(maxsize=512)
def is_geometry_layer(layer_name):
    lu = str(layer_name).upper()
    return any(k in lu for k in GEOMETRY_LAYERS_KEYWORDS)


@lru_cache(maxsize=512)
def is_annotation_layer(layer_name):
    lu = str(layer_name).upper()
    if is_geometry_layer(lu):
        return False
    return any(k in lu for k in ANNOTATION_LAYERS_KEYWORDS) or lu in ("0",)


@lru_cache(maxsize=512)
def is_pure_dim_or_text_layer(layer_name):
    lu = str(layer_name).upper()
    if is_geometry_layer(lu):
        return False
    return any(k in lu for k in ANNOTATION_LAYERS_KEYWORDS)


@lru_cache(maxsize=512)
def is_shx_text_candidate_layer(layer_name):
    """判断图层是否可能包含 SHX 单线矢量文字。

    除标准标注/文字层及默认层 '0' 外，还允许非几何轮廓/非剖面/非中心/非虚线层
    （例如标题栏文字层、自定义注释层、未分类图层），确保图形区与图签区的 SHX 文字均可进入候选。
    """
    lu = str(layer_name).upper()
    if not lu or lu == "0":
        return True
    if any(k in lu for k in ANNOTATION_LAYERS_KEYWORDS):
        return True
    if any(k in lu for k in ("TITLE", "标题", "TC_ATTRIB")):
        return True
    # 明确排除纯几何/剖面/中心线/虚线/图框外框层，避免几何区域大量假阳性
    if is_geometry_layer(lu):
        return False
    return True


@lru_cache(maxsize=512)
def classify_standard_layer(layer_name, is_text=False, is_dimension=False):
    """将任意 PDF 图层名归入标准四层键：TEXT / DIM / CONTOUR / FRAME。

    实体级语义标志（is_text / is_dimension）优先于图层名关键字；
    图框关键字最优先，避免 TK/MAX- 等同时命中几何关键字时误归轮廓。
    """
    if is_title_or_frame_layer(layer_name):
        return "FRAME"
    if is_dimension:
        return "DIM"
    if is_text:
        return "TEXT"
    lu = str(layer_name).upper()
    if lu in ("", "0"):
        return "CONTOUR"
    if any(k in lu for k in STANDARD_DIM_KEYWORDS):
        return "DIM"
    if any(k in lu for k in STANDARD_TEXT_KEYWORDS):
        return "TEXT"
    return "CONTOUR"


def standard_layer_name(std_key, naming="zh"):
    """标准层键 → 实际图层名（zh=中文 / en=英文 / bilingual=双语）。"""
    names = STANDARD_LAYER_NAMES.get(std_key)
    if names is None:
        return str(std_key)
    return names.get(naming, names["zh"])


def remap_to_standard_layer(layer_name, naming="zh", is_text=False, is_dimension=False):
    """任意图层名 → 标准图层名（一步到位）。"""
    return standard_layer_name(classify_standard_layer(layer_name, is_text=is_text, is_dimension=is_dimension), naming)


def mat_mul(m1, m2):
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


def apply_mat(x, y, m):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


# AutoCAD 标准线宽枚举值（单位：0.01mm，用于 DXF 组码 370）
ACAD_LINEWEIGHTS = (
    0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50,
    53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211,
)

# 标准线型定义表：(名称, 描述, dash元素元组, 总周期mm)
STANDARD_LTYPE_DEFS = (
    ("CONTINUOUS", "Solid line", (), 0.0),
    ("CENTER", "Center ____ _ ____ _ ____ _ ____", (30.0, -5.0, 10.0, -5.0), 50.0),
    ("DASHED", "Dashed __ __ __ __ __", (10.0, -5.0), 15.0),
    ("HIDDEN", "Hidden _ _ _ _ _ _ _", (5.0, -2.5), 7.5),
    ("DASHDOT", "Dash dot __ . __ . __ . __", (12.0, -4.0, 0.0, -4.0), 20.0),
    ("PHANTOM", "Phantom ______  __  __  ______", (25.0, -5.0, 5.0, -5.0, 5.0, -5.0), 50.0),
)
LTYPE_PATTERN_LENGTHS = {name: total_len for name, _, _, total_len in STANDARD_LTYPE_DEFS}
SUPPORTED_LTYPE_NAMES = frozenset(LTYPE_PATTERN_LENGTHS.keys())
PT_TO_MM = 25.4 / 72.0


class StyledTuple(tuple):
    """与普通 4/5/7 元组完全兼容的图元容器，附加实体级 ltype / ltscale / lineweight / width_factor 透传属性。"""

    def __new__(cls, items, ltype=None, ltscale=None, lineweight=None, width_factor=None):
        obj = super().__new__(cls, items)
        obj.ltype = ltype
        obj.ltscale = ltscale
        obj.lineweight = lineweight
        obj.width_factor = width_factor
        return obj


def get_entity_style(item):
    """读取图元对象附带的 (ltype, ltscale, lineweight)；普通元组返回 (None, None, None)。"""
    if isinstance(item, StyledTuple):
        return item.ltype, item.ltscale, item.lineweight
    return None, None, None


def get_text_width_factor(item, default=0.78):
    """读取 TEXT 图元附带的自适应宽度因子 width_factor（DXF 组码 41）；未设置时返回 default。"""
    if isinstance(item, StyledTuple) and item.width_factor is not None:
        return item.width_factor
    return default


def with_style(items, src=None, ltype=None, ltscale=None, lineweight=None, width_factor=None):
    """构造带实体样式属性的 StyledTuple；若显式属性为空则从 src 继承。"""
    s_lt, s_sc, s_lw = get_entity_style(src) if src is not None else (None, None, None)
    s_wf = src.width_factor if isinstance(src, StyledTuple) else None
    eff_lt = ltype if ltype is not None else s_lt
    eff_sc = ltscale if ltscale is not None else s_sc
    eff_lw = lineweight if lineweight is not None else s_lw
    eff_wf = width_factor if width_factor is not None else s_wf
    if eff_lt is None and eff_sc is None and eff_lw is None and eff_wf is None:
        return tuple(items)
    return StyledTuple(items, ltype=eff_lt, ltscale=eff_sc, lineweight=eff_lw, width_factor=eff_wf)


def snap_lineweight_pt_to_acad(lw_pt):
    """将 PDF 纸面线宽（pt）换算为纸面毫米并吸附到最接近的 AutoCAD 标准线宽枚举（0..211）。"""
    if lw_pt is None:
        return None
    try:
        val = float(lw_pt)
    except (TypeError, ValueError):
        return None
    if val < 0.0:
        return None
    hundredths_mm = val * PT_TO_MM * 100.0
    if hundredths_mm <= 0.0:
        return 0
    return min(ACAD_LINEWEIGHTS, key=lambda enum_v: abs(enum_v - hundredths_mm))


def classify_pdf_dash_pattern(nums, ctm_scale=1.0):
    """根据 PDF `[...] phase d` 虚线数组与当前 CTM 缩放因子推断标准 DXF 线型名与纸面周期（pt）。"""
    clean = [abs(float(x)) for x in (nums or []) if abs(float(x)) >= 0.0]
    if not clean or sum(clean) <= 1e-3:
        return "CONTINUOUS", 0.0
    if len(clean) == 1:
        clean = [clean[0], clean[0]]
    elif len(clean) % 2 == 1:
        clean = clean + clean
    sc = abs(float(ctm_scale)) if ctm_scale and abs(float(ctm_scale)) > 1e-6 else 1.0
    period_pt = sum(clean) * sc
    if len(clean) >= 6:
        return "PHANTOM", period_pt
    if len(clean) >= 4:
        d_long = max(clean[0], clean[2])
        d_short = min(clean[0], clean[2])
        if d_short * sc <= 1.2 or d_short <= 0.15 * max(d_long, 1e-6):
            return "DASHDOT", period_pt
        return "CENTER", period_pt
    # len == 2: [dash, gap]
    if clean[0] * sc <= 3.5:
        return "HIDDEN", period_pt
    return "DASHED", period_pt


def gray_to_rgb(g):
    """PDF 灰度算子 G/g（0..1）转换为归一化 RGB 三元组。"""
    v = max(0.0, min(1.0, float(g)))
    return (v, v, v)


def cmyk_to_rgb(c, m, y, k):
    """PDF CMYK 算子 K/k（0..1）转换为归一化 RGB 三元组。"""
    cf = max(0.0, min(1.0, float(c)))
    mf = max(0.0, min(1.0, float(m)))
    yf = max(0.0, min(1.0, float(y)))
    kf = max(0.0, min(1.0, float(k)))
    return (
        (1.0 - cf) * (1.0 - kf),
        (1.0 - mf) * (1.0 - kf),
        (1.0 - yf) * (1.0 - kf),
    )


def rgb_to_aci(rgb):
    if not rgb or len(rgb) < 3:
        return 7
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    max_c, min_c = max(r, g, b), min(r, g, b)
    if max_c - min_c < 0.15:
        return 7 if (max_c > 0.8 or max_c < 0.2) else 8
    if r > 0.75 and g < 0.25 and b < 0.25:
        return 1
    if r > 0.75 and g > 0.75 and b < 0.25:
        return 2
    if r < 0.25 and g > 0.75 and b < 0.25:
        return 3
    if r < 0.25 and g > 0.75 and b > 0.75:
        return 4
    if r < 0.25 and g < 0.25 and b > 0.75:
        return 5
    if r > 0.75 and g < 0.25 and b > 0.75:
        return 6
    return 7


# Internal entity color tokens preserve the full RGB payload through the existing
# tuple slots, equality-based geometry merge/group keys and block remapping.
# Ordinary ACI values remain unchanged. The marker is outside the 24-bit range;
# never serialize the token itself as an ACI or DXF true-color value.
_TRUE_COLOR_MARKER = 1 << 24


def color_token_truecolor(color):
    if isinstance(color, int) and _TRUE_COLOR_MARKER <= color < 2 * _TRUE_COLOR_MARKER:
        return color - _TRUE_COLOR_MARKER
    return None


def pdf_rgb_to_color_token(rgb):
    """Encode device RGB with 8-bit/channel precision, retaining exact ACI primaries.

    Black stays background-adaptive ACI 7 for normal CAD drawing readability;
    white is explicit RGB white rather than adaptive ACI 7 (e.g. white fills).
    """
    if not rgb or len(rgb) < 3:
        return 7
    try:
        vals = tuple(float(v) for v in rgb[:3])
        if not all(math.isfinite(v) for v in vals):
            return 7
        r, g, b = (round(255 * max(0.0, min(1.0, v))) for v in vals)
    except (TypeError, ValueError, OverflowError):
        return 7
    primaries = {(0, 0, 0): 7, (255, 0, 0): 1, (255, 255, 0): 2,
                 (0, 255, 0): 3, (0, 255, 255): 4, (0, 0, 255): 5, (255, 0, 255): 6}
    if (r, g, b) in primaries:
        return primaries[r, g, b]
    return _TRUE_COLOR_MARKER | (r << 16) | (g << 8) | b


def color_token_aci(color):
    """Legacy R12/R2000 fallback, preserving the former approximate ACI policy."""
    truecolor = color_token_truecolor(color)
    if truecolor is not None:
        return rgb_to_aci(((truecolor >> 16) / 255.0, ((truecolor >> 8) & 255) / 255.0,
                           (truecolor & 255) / 255.0))
    return color


def color_tokens_compatible(a, b):
    """Legacy overkill may prefer non-default ACI, but never discard distinct RGB."""
    return a == b or (color_token_truecolor(a) is None and color_token_truecolor(b) is None)


def auto_fix_pdf_mojibake(s):
    """
    自动检测并恢复 PDF 内嵌未绑定 ToUnicode CMap 的 GBK 字节流（被当作 Latin-1 / CP1252 读取产生的乱码）。
    无需用户指定任何编码。
    """
    if not s:
        return ""
    has_cjk = any(0x4E00 <= ord(c) <= 0x9FFF for c in s)
    high_latin = sum(1 for c in s if 0x80 <= ord(c) <= 0xFF and c not in "°±Ø∅×÷")
    if not has_cjk and high_latin >= 2:
        for enc in ("latin1", "cp1252"):
            try:
                raw_bytes = s.encode(enc)
                decoded = raw_bytes.decode("gb18030")
                if any(0x4E00 <= ord(c) <= 0x9FFF for c in decoded):
                    return decoded
            except Exception:
                pass
    return s


ENG_CAD_VOCAB = {
    "this", "document", "is", "property", "of", "and", "shall", "neither", "be",
    "reproduced", "nor", "communicated", "to", "third", "parties", "in", "any",
    "way", "utilized", "for", "own", "purposes", "particularly", "the", "execution",
    "what", "represented", "on", "it", "without", "our", "written", "authorization",
    "customer", "star", "metalworks", "metal", "works", "pvt", "ltd", "co", "inc",
    "corp", "group", "engineering", "equipment", "machinery", "steel", "iron",
    "approved", "reviewed", "designed", "made", "checked", "drawn", "prepared", "by",
    "certificate", "contract", "drawing", "archiving", "sheet", "page", "part",
    "serial", "project", "model", "no", "design", "stage", "scale", "material",
    "weight", "specialty", "category", "date", "rev", "revision", "contact", "tel",
    "dwg", "size", "title", "name", "unit", "mm", "kg", "ton", "note", "notes",
    "technical", "requirements", "general", "tolerances", "surface", "finish",
    # 通用英文常用词（长文本说明空格恢复；PDF 未内嵌空格字符时靠词典 DP 分词）
    "a", "an", "are", "as", "at", "available", "be", "been", "between", "but",
    "can", "conditions", "constitute", "contractor", "copy", "creators", "damages",
    "details", "disclaim", "do", "does", "drawings", "duplicate", "each", "floor",
    "for", "free", "from", "have", "if", "information", "is", "it", "its",
    "legal", "liability", "license", "long", "major", "makes", "may", "modify",
    "mostly", "no", "not", "of", "on", "or", "organization", "person", "plan",
    "provided", "represent", "result", "resulting", "rights", "same", "see",
    "services", "share", "short", "so", "terms", "that", "the", "these", "this",
    "to", "under", "use", "warranty", "work", "you", "your", "all", "also",
    "and", "any", "apply", "architectural", "attribution", "cite", "commons",
    "contributors", "creative", "freely", "improve", "names", "only", "other",
    "permitted", "prior", "reserved", "some", "such", "than", "their", "them",
    "then", "there", "they", "through", "unless", "upon", "used", "using",
    "when", "where", "which", "while", "will", "with", "within", "without",
    "above", "below", "before", "after", "during", "per", "via", "into",
    "over", "under", "more", "most", "much", "many", "each", "both", "either",
    "neither", "one", "two", "first", "second", "third", "new", "old", "high",
    "low", "large", "small", "full", "open", "close", "left", "right", "front",
    "back", "side", "top", "bottom", "center", "centre", "line", "lines",
    "view", "views", "section", "detail", "details", "elevation", "roof",
    "wall", "walls", "door", "doors", "window", "windows", "room", "rooms",
    "kitchen", "living", "bath", "bed", "porch", "utility", "storage",
    "foundation", "concrete", "wood", "beam", "column", "plate", "angle",
    "channel", "pipe", "valve", "flange", "bolt", "nut", "washer", "hole",
    "diameter", "radius", "length", "width", "height", "depth", "thickness",
    "dimension", "dimensions", "tolerance", "angle", "degree", "degrees",
    "assembly", "component", "components", "machine", "manufacturing",
    "additive", "printing", "mounting", "doesnt", "dont", "cant", "wont", "parameters", "profile", "speed", "nozzle",
    "layer", "support", "infill", "pattern", "temperature", "material",
}


def segment_concatenated_english_token(token):
    """通用动态规划 (DP) 英文分词器：无需硬编码特定图纸长句即可自动切分任意粘连英文词串。"""
    low = token.lower()
    n = len(low)
    if n < 6 or low in ENG_CAD_VOCAB:
        return token
    dp = [None] * (n + 1)
    dp[0] = (0, [])
    for i in range(n):
        if dp[i] is None:
            continue
        cost_i, words_i = dp[i]
        for j in range(i + 1, min(n, i + 16) + 1):
            if low[i:j] in ENG_CAD_VOCAB:
                new_cost = cost_i + 1
                if dp[j] is None or new_cost < dp[j][0]:
                    dp[j] = (new_cost, words_i + [token[i:j]])
        for j in range(i + 3, min(n, i + 12) + 1):
            if dp[i][1] or j < n:
                new_cost = cost_i + (j - i) * 3
                if dp[j] is None or new_cost < dp[j][0]:
                    dp[j] = (new_cost, words_i + [token[i:j]])
    if dp[n] is not None and len(dp[n][1]) >= 2:
        known_cnt = sum(1 for w in dp[n][1] if w.lower() in ENG_CAD_VOCAB)
        if known_cnt >= max(2, len(dp[n][1]) // 2):
            return " ".join(dp[n][1])
    return token


@lru_cache(maxsize=2048)
def restore_english_spacing(s):
    """
    通用零硬编码英文空格恢复器：基于通用工程词典 DP 分词与标点/驼峰规则自动恢复 PDF 粘连英文，
    不影响型号代码（如 Q235A、M10x1-6H、ADX052501）。
    """
    if not s or len(s) < 5:
        return s
    _had_space = any(ch.isspace() for ch in s)
    s = _RE_RESTORE_1.sub(r'\1 ', s)
    # Decimal tolerance placeholders (X.XX / 0.XXX) are engineering
    # tokens, not sentence punctuation. Keep their original spelling.
    decimal_dots = {match.start() + match.group().index('.')
                    for match in _RE_DECIMAL_PLACEHOLDER.finditer(s)}
    s = _RE_RESTORE_2.sub(lambda m: '.' if m.start() in decimal_dots else '. ', s)
    s = _RE_RESTORE_3.sub(', ', s)
    s = _RE_RESTORE_4.sub(r'\1 \2', s)
    s = re.sub(r'(\d(?:ST|ND|RD|TH))(?=[A-Z]{3,})', r'\1 ', s)
    # 词典 DP 分词仅对无空格长串生效：已有空格的正常文本（如
    # "fabricator requirements"）再切分会误拆 fabricator/application 等
    # 不在词典中的正常单词。无空格时也要求足够长（全大写粘连串 >=8，
    # 大小写混合 >=16），避免把单个正常长单词误拆。
    if not _had_space:
        def _seg(m):
            tok = m.group(1)
            if tok.isupper() and len(tok) >= 8:
                return segment_concatenated_english_token(tok)
            if len(tok) >= 16:
                return segment_concatenated_english_token(tok)
            return tok
        s = _RE_RESTORE_5.sub(_seg, s)
    return s


def _ensure_gb2312_symbol_chars(s):
    """确保符号表名称（LAYER/BLOCK/STYLE）中所有字符均可由 GB2312/GBK 无损编码，且不含反斜杠转义。"""
    out_chars = []
    for ch in s:
        code = ord(ch)
        if code == 0xFFFD:
            continue
        if 32 <= code <= 126:
            out_chars.append(ch)
        elif code > 127:
            try:
                ch.encode("gb2312")
                out_chars.append(ch)
            except UnicodeEncodeError:
                out_chars.append(f"U{code:04X}")
        else:
            out_chars.append("_")
    return "".join(out_chars)


@lru_cache(maxsize=512)
def sanitize_layer_name(name):
    """PDF 图层名 → DXF 合法表项目名（LAYER/STYLE 及非匿名 BLOCK 共用规则）。

    AutoCAD 拒绝的符号名非法字符：<>/?":;*|,=`\\ 与一切括号（半角 () [] {} 及对应全角 （）【】｛｝），
    同时确保不含 \\U+XXXX 转义（反斜杠在符号名中非法），且总长受控。
    """
    s = auto_fix_pdf_mojibake(str(name).strip())
    cleaned = _RE_SYMBOL_ILLEGAL.sub('_', s)
    cleaned = _ensure_gb2312_symbol_chars(cleaned)
    cleaned = _RE_MULTI_UNDERSCORE.sub('_', cleaned).strip('_')
    if len(cleaned) > 120:
        cleaned = cleaned[:120].rstrip('_')
    return cleaned if cleaned else "0"


@lru_cache(maxsize=512)
def sanitize_block_name(name, allow_anonymous=False):
    """块名合法化：
    - 当 allow_anonymous=True 且名称以 '*' 开头（如标注匿名块 '*D1'、'*Model_Space'）时，
      严格保留首字符 '*'，仅对后续部分执行合法化，避免触发 AutoCAD 匿名块标志 70=1 与块名不匹配的致命错误；
    - 非匿名块名按标准符号名规则清洗，绝不以 '*' 开头。
    """
    raw = str(name).strip()
    if allow_anonymous and raw.startswith("*"):
        suffix = sanitize_layer_name(raw[1:])
        return f"*{suffix}" if suffix else "*D0"
    cleaned = sanitize_layer_name(raw)
    if cleaned == "0":
        return "BLK_0"
    return cleaned


@lru_cache(maxsize=2048)
def _format_cad_text_cached(raw_str: str) -> str:
    s = auto_fix_pdf_mojibake(raw_str)
    # U+FFFD（ToUnicode 缺失/损坏的替代符）无字形信息：直接剔除，
    # 避免写成 \U+FFFD 在 CAD 中显示为 �� 乱码（如「��顶格栅」）
    if "\ufffd" in s:
        s = s.replace("\ufffd", "")
    # 剥离单行 TEXT 中非法的回车/换行符，防止破坏 DXF 组码行对结构
    s = s.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    # 仅对真正的多字符重影串（如“制制图图”或长英文重影“DDAATTEE”）去重，
    # 绝不误伤工程尺寸数字（如 88 / 66 / 55 / 11 / 2200）或短字母代码（如 mm / AA）
    if len(s) >= 4 and len(s) % 2 == 0 and all(s[k] == s[k + 1] for k in range(0, len(s), 2)):
        n_uniq = len(set(s))
        has_non_ascii = any(ord(ch) > 127 for ch in s)
        if (has_non_ascii and n_uniq >= 2) or (not s.isdigit() and len(s) >= 6 and n_uniq >= 3):
            s = s[::2]
    s = s.replace("↧", "深").replace("⌴", "锪平").replace("↗", "↑")
    s = s.replace("（", "(").replace("）", ")").replace("：", ":").replace("～", "~")
    s = restore_english_spacing(s)
    # 工程符号统一转为 GB2312 原生真实字形（Φ 直径 / ± 正负 / ° 度），
    # 不再输出 %%c/%%d/%%p 控制码，避免部分 CAD/查看器把控制码显示成字面量“%%”
    s = _RE_PHI_SPACE.sub('Φ', s)
    s = (s.replace('∅', 'Φ').replace('⌀', 'Φ').replace('Ø', 'Φ')
          .replace('ϕ', 'Φ').replace('φ', 'Φ'))

    out_chars = []
    for ch in s:
        code = ord(ch)
        if 32 <= code <= 126:
            out_chars.append(ch)
        elif code < 32 or code == 127:
            out_chars.append(" ")
        else:
            try:
                ch.encode("gb2312")
                out_chars.append(ch)
            except UnicodeEncodeError:
                out_chars.append(f"\\U+{code:04X}")
    return "".join(out_chars)


def format_cad_text(text, for_layer_or_block=False):
    """
    全自动处理 CAD 工程符号与中文字符：
    1. 若用于图层或块名（for_layer_or_block=True），直接委托 sanitize_layer_name 保证符号名合法；
    2. 将工程符号统一转换为 CAD 标准控制码或 GB2312 (gbcbig.shx) 原生支持的国标字符；
    3. 规范化全角括号/冒号等标点并恢复粘连英文空格，剥离会破坏 DXF 行结构的换行符；
    4. 对任何不在 GB2312 字库内的生僻字符自动转为 AutoCAD 标准 Unicode 转义 `\\U+XXXX`，
       彻底杜绝 4 字节 GB18030 序列在 ANSI_936 (GBK) 下产生错位乱码或 `?` 问号。
    """
    if for_layer_or_block:
        return sanitize_layer_name(text)
    if not text:
        return ""
    return _format_cad_text_cached(str(text))


def parse_dimension_numeric_value(txt):
    """从尺寸文本（如 '107.5', '120±0.2', 'Φ180F7', '(15)'）提取用于比例标定的主数值。"""
    if not txt:
        return None
    s = str(txt).strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1].strip()
    # A leading diameter symbol is legitimate measurement syntax. A
    # symbol between digits means separate quantities/callouts, e.g.
    # 2Φ30, 3Φ42 2Φ35; removing it would manufacture 230 or 342235.
    diameter = r"(?:%%[cC]|[ΦØ∅⌀])"
    s = re.sub(r"^" + diameter + r"\s*", "", s, count=1)
    if re.search(diameter, s):
        return None
    if any(k in s for k in ("X", "x", "°", "%%d", "/", "↧", "深", "均布")):
        return None
    # Several metric CAD exporters preserve a decimal comma (e.g. 117,53).
    # A single 3-digit suffix can be a thousands group: do not guess unless
    # the integer part is zero or has at least four digits.
    comma = _RE_DECIMAL_COMMA.match(s)
    if comma:
        whole, fractional, suffix = comma.groups()
        if len(fractional) == 3 and whole != '0' and len(whole) <= 3:
            return None
        s = whole + '.' + fractional + suffix
    m = _RE_DIM_NUM.match(s)
    if not m:
        return None
    val = float(m.group(1))
    suffix = m.group(2).strip()
    if val <= 0:
        return None
    if not suffix or suffix.startswith(("%%p", "±", "+", "-", "(", "F", "H", "f", "g", "h", "j", "k", "m", "n", "p", "r", "s")):
        return val
    return None
