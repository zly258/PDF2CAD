# 发布模板（固定格式，请勿改动章节顺序与命名）

> 用法：复制本文件为 `release/notes_<版本>.md`，替换所有 `{{...}}` 占位符。
> 命名约定（严格保持）：tag/版本一律 `x.y.z`（无前缀 v）；Release 标题与 tag 完全一致，例如 `1.1.1`；
> 产物固定命名 `PDF2CAD-<版本>-win64.7z`、`PDF2CAD-<版本>-source.7z`。

---

[简体中文](#简体中文) | [English](#english)

## 简体中文

PDF2CAD v{{VERSION}} {{ZH_SUMMARY}}

### 核心亮点

- {{ZH_HIGHLIGHT_1}}
- {{ZH_HIGHLIGHT_2}}
- {{ZH_HIGHLIGHT_3}}
- {{ZH_HIGHLIGHT_4}}

### 新增

- {{ZH_ADDED_1}}

### 变更

- {{ZH_CHANGED_1}}

### 修复

- {{ZH_FIXED_1}}

### 发布产物与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `PDF2CAD-{{VERSION}}-win64.7z` | Windows 10/11 x64 | 便携版 Windows 构建：用 7-Zip 解压后运行 `PDF2CAD.exe`，无需 Python。 |
| `PDF2CAD-{{VERSION}}-source.7z` | 源代码 | 完整源代码。 |

```text
{{SHA256_WIN64}}  PDF2CAD-{{VERSION}}-win64.7z
{{SHA256_SOURCE}}  PDF2CAD-{{VERSION}}-source.7z
```

---

## English

PDF2CAD v{{VERSION}} {{EN_SUMMARY}}

### Highlights

- {{EN_HIGHLIGHT_1}}
- {{EN_HIGHLIGHT_2}}
- {{EN_HIGHLIGHT_3}}
- {{EN_HIGHLIGHT_4}}

### Added

- {{EN_ADDED_1}}

### Changed

- {{EN_CHANGED_1}}

### Fixed

- {{EN_FIXED_1}}

### Assets & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `PDF2CAD-{{VERSION}}-win64.7z` | Windows 10/11 x64 | Portable Windows build: unpack with 7-Zip and run `PDF2CAD.exe`; no Python required. |
| `PDF2CAD-{{VERSION}}-source.7z` | Source code | Complete source tree. |

```text
{{SHA256_WIN64}}  PDF2CAD-{{VERSION}}-win64.7z
{{SHA256_SOURCE}}  PDF2CAD-{{VERSION}}-source.7z
```
