<!--
统一 Release 模板（自本版本起生效；历史 Release 保持原样，不回溯修改）
产品：PDF2CAD    仓库：https://github.com/zly258/PDF2CAD
  产品特有说明：
  - 新版本 Tag 统一为 v{{VERSION}}（历史无 v 的 tag 保留不动），Release 标题统一为 `PDF2CAD v{{VERSION}}`
  - 资产示例：`PDF2CAD-{{VERSION}}-win64.7z`、`PDF2CAD-{{VERSION}}-source.7z`
  - 兼容性请保留输入限制：仅支持打印版（矢量）PDF，不支持扫描版与图片
强制约定：
  1. Tag 与 Release 标题统一为 v{{VERSION}}（标题为「PDF2CAD v{{VERSION}}」，不加 Official Release / 日期 / 中文后缀）
  2. 语言顺序：简体中文在前，English 在后
  3. 小节顺序固定：摘要 → 新增 → 修复 → 变更 → 质量校验(可选) → 下载与校验 → 安装与升级 → 兼容性
  4. 不适用的小节整段删除，不要保留空标题；小节标题不加 emoji、不加括号后缀
  5. 资产表文件名与 Release 实际附件逐字一致；沿用旧版本、未重新上传的附件要明确注明
  6. SHA-256 放在「下载与校验」代码块，格式：<64位小写hash>␠␠<文件名>
  7. 链接使用完整 GitHub URL；文末保留与上一版本的 Compare 链接
-->

[简体中文](#zh) | [English](#en)

<a id="zh"></a>
## 简体中文

**{{SUMMARY_ZH}}**

### 新增

- **{{FEATURE_TITLE_ZH}}**：{{FEATURE_DESC_ZH}}

### 修复

- {{FIX_ZH}}

### 变更

- {{CHANGE_ZH}}

### 质量校验

- {{QUALITY_ZH}}

### 下载与校验

| 文件 | 平台 / 目标环境 | 说明 |
|---|---|---|
| `{{ASSET_1}}` | {{TARGET_1}} | {{NOTE_1}} |

```text
{{SHA256_1}}  {{ASSET_1}}
```

### 安装与升级

1. {{INSTALL_STEP_1_ZH}}

### 兼容性

- Windows 10/11 x64；打包版无需 Python；源码运行需 Python 3.9+；仅支持打印版（矢量）PDF

**完整变更记录**：https://github.com/zly258/PDF2CAD/compare/{{PREV_TAG}}...{{TAG}}

---

<a id="en"></a>
## English

**{{SUMMARY_EN}}**

### Added

- **{{FEATURE_TITLE_EN}}**: {{FEATURE_DESC_EN}}

### Fixed

- {{FIX_EN}}

### Changed

- {{CHANGE_EN}}

### Quality

- {{QUALITY_EN}}

### Downloads & Verification

| File | Platform / Target | Notes |
|---|---|---|
| `{{ASSET_1}}` | {{TARGET_1}} | {{NOTE_1_EN}} |

```text
{{SHA256_1}}  {{ASSET_1}}
```

### Install / Upgrade

1. {{INSTALL_STEP_1_EN}}

### Compatibility

- Windows 10/11 x64; portable build needs no Python; source requires Python 3.9+; printed/vector PDFs only

**Full changelog**: https://github.com/zly258/PDF2CAD/compare/{{PREV_TAG}}...{{TAG}}
