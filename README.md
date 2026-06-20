<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://img.shields.io/badge/English-blue?style=for-the-badge">
    <img alt="English" src="https://img.shields.io/badge/English-blue?style=for-the-badge">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://img.shields.io/badge/%E4%B8%AD%E6%96%87-teal?style=for-the-badge">
    <img alt="中文" src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87-teal?style=for-the-badge">
  </picture>
</p>

# NAS Media Dedupe

<details open>
<summary><b>🇺🇸 English</b></summary>

Safe duplicate detection for large photo and video directories.

> [!NOTE]
> This tool only handles **exact duplicates** (identical content). It does **not** try to remove visually similar images or videos. It **never** deletes files directly.

### Workflow

| Step | Command | Description |
|------|---------|-------------|
| 1️⃣ scan | `dedupe.py scan` | Record files into SQLite |
| 2️⃣ hash | `dedupe.py hash` | Compute content hashes for same-size candidates |
| 3️⃣ plan | `dedupe.py plan` | Write a JSON review plan |
| 4️⃣ summary | `dedupe.py summary` | Show plan summary |
| 5️⃣ execute | `dedupe.py execute` | Move duplicate candidates into quarantine |
| 6️⃣ restore | `dedupe.py restore` | Move quarantined files back |

### Quick Start

**Portable menu mode:**
```bash
cd nas-media-dedupe
python3 dedupe.py
```

**Init config without menu:**
```bash
python3 dedupe.py init --output dedupe.config.json --root /vol3/1000/Photos
python3 dedupe.py doctor --config dedupe.config.json
```

**Full dedupe workflow:**
```bash
python3 dedupe.py scan --config dedupe.config.json
python3 dedupe.py hash --config dedupe.config.json
python3 dedupe.py plan --config dedupe.config.json
python3 dedupe.py summary --config dedupe.config.json
python3 dedupe.py execute --plan /path/to/plan.json --dry-run
```

> [!TIP]
> Use `--dry-run` with `execute` to preview moves before actually moving files.

### Portable Install

This project is intentionally a **pure Python directory** with **no required third-party dependencies**. To move it to another NAS or Linux machine:

```bash
rsync -av nas-media-dedupe/ user@host:/some/path/nas-media-dedupe/
ssh user@host
cd /some/path/nas-media-dedupe
python3 dedupe.py doctor --config dedupe.config.json
```

> Python 3.11+ is recommended.

### Interactive Menu

Run `python3 dedupe.py` to enter the interactive menu:

```
 1. Init config
 2. Doctor checks
 3. Scan media library
 4. Hash duplicate candidates
 5. Build exact duplicate plan
 6. Show latest plan summary
 7. Execute dry-run
 8. Execute quarantine move
 9. Restore from manifest
 0. Exit
```

### Local Development

Create your own config from `config.example.json`:

```bash
cp config.example.json local.config.json
```

For local testing, set `root` and `workdir` to paths on this Mac. For NAS use later, set them to `/vol3/1000/Photos` and `/vol3/1000/.media_dedupe`.

```bash
python3 dedupe.py scan --config local.config.json
python3 dedupe.py hash --config local.config.json
python3 dedupe.py plan --config local.config.json
```

Review the generated plan before moving anything:

```bash
python3 -m json.tool /path/to/plan.json | less
```

Preview execution:

```bash
python3 dedupe.py execute --plan /path/to/plan.json --dry-run
```

Move duplicates into quarantine:

```bash
python3 dedupe.py execute --plan /path/to/plan.json
```

Restore files from the manifest:

```bash
python3 dedupe.py restore --manifest /path/to/manifest.json
```

### Safety Rules

- **Exact duplicate groups** require the same file size **and** the same full-file hash.
- Execution rechecks size and hash before moving each candidate.
- Files are moved into `workdir/quarantine/<plan_id>/`, **not deleted**.
- `restore` uses the manifest to move files back to their original paths.
- Similar image and video matching are intentionally **not** part of this MVP.

### Keeper Selection

When files have identical content, the retained file is selected by:

1. **Preferred directory** configured in `keep_priority_dirs`.
2. **Avoiding directory names** configured in `low_priority_dir_names`.
3. **Favoring canonical directory names** such as `2021`.
4. **Earlier `mtime`** as a weak tie-breaker.
5. **Shorter path** and stable path ordering.

> [!NOTE]
> Creation time and `ctime` are not used as primary signals.

### Verification

```bash
python3 -m unittest discover -s tests
python3 -m compileall media_dedupe tests
python3 dedupe.py --help
```

### License

MIT

</details>

<details>
<summary><b>🇨🇳 中文</b></summary>

安全检测照片和视频目录中的精确重复文件。

> [!NOTE]
> 本工具仅处理**精确重复文件**（内容完全相同），不处理视觉相似图片或视频，且**绝不直接删除文件**。

### 工作流程

| 步骤 | 命令 | 说明 |
|------|------|------|
| 1️⃣ scan | `dedupe.py scan` | 扫描媒体库，记录文件信息到 SQLite |
| 2️⃣ hash | `dedupe.py hash` | 对同大小候选文件计算内容哈希 |
| 3️⃣ plan | `dedupe.py plan` | 生成 JSON 审查计划 |
| 4️⃣ summary | `dedupe.py summary` | 查看计划摘要 |
| 5️⃣ execute | `dedupe.py execute` | 将重复候选文件移入隔离区 |
| 6️⃣ restore | `dedupe.py restore` | 从隔离区恢复文件 |

### 快速开始

**便携菜单模式：**
```bash
cd nas-media-dedupe
python3 dedupe.py
```

**不使用菜单创建配置：**
```bash
python3 dedupe.py init --output dedupe.config.json --root /vol3/1000/Photos
python3 dedupe.py doctor --config dedupe.config.json
```

**完整去重流程：**
```bash
python3 dedupe.py scan --config dedupe.config.json
python3 dedupe.py hash --config dedupe.config.json
python3 dedupe.py plan --config dedupe.config.json
python3 dedupe.py summary --config dedupe.config.json
python3 dedupe.py execute --plan /path/to/plan.json --dry-run
```

> [!TIP]
> 在执行移动前使用 `--dry-run` 试运行预览操作。

### 便携安装

本项目设计为**纯 Python 目录**，**无第三方依赖**。迁移到其他 NAS 或 Linux 机器：

```bash
rsync -av nas-media-dedupe/ user@host:/some/path/nas-media-dedupe/
ssh user@host
cd /some/path/nas-media-dedupe
python3 dedupe.py doctor --config dedupe.config.json
```

> 建议使用 Python 3.11 及以上版本。

### 交互菜单

运行 `python3 dedupe.py` 进入交互菜单：

```
 1. Init config          — 初始化配置
 2. Doctor checks        — 环境检查
 3. Scan media library   — 扫描媒体库
 4. Hash duplicate candidates — 哈希计算
 5. Build exact duplicate plan — 生成去重计划
 6. Show latest plan summary   — 查看计划摘要
 7. Execute dry-run      — 试运行
 8. Execute quarantine move    — 执行隔离移动
 9. Restore from manifest      — 从清单恢复
 0. Exit                 — 退出
```

### 本地开发

从 `config.example.json` 创建本地配置：

```bash
cp config.example.json local.config.json
```

本地测试时将 `root` 和 `workdir` 设为 Mac 上的路径；后续用于 NAS 时设为 `/vol3/1000/Photos` 和 `/vol3/1000/.media_dedupe`。

```bash
python3 dedupe.py scan --config local.config.json
python3 dedupe.py hash --config local.config.json
python3 dedupe.py plan --config local.config.json
```

移动前审查生成的计划：

```bash
python3 -m json.tool /path/to/plan.json | less
```

试运行预览：

```bash
python3 dedupe.py execute --plan /path/to/plan.json --dry-run
```

将重复文件移入隔离区：

```bash
python3 dedupe.py execute --plan /path/to/plan.json
```

从清单恢复文件：

```bash
python3 dedupe.py restore --manifest /path/to/manifest.json
```

### 安全规则

- **精确重复分组**要求文件大小 **和** 全文哈希均相同。
- 执行阶段在移动每个候选文件前会重新检查大小和哈希。
- 文件被移入 `workdir/quarantine/<plan_id>/`，**而非删除**。
- `restore` 命令使用清单将文件移回原始路径。
- 相似的图片和视频匹配**不在**当前 MVP 范围内。

### 保留文件选择策略

当多个文件内容完全相同时，保留文件按以下规则选择：

1. 根据 `keep_priority_dirs` 配置的**首选目录**
2. 避免 `low_priority_dir_names` 中配置的**低优先级目录名**
3. 优先选择规范目录名（如 `2021`）
4. 较早的 `mtime` 作为弱排序依据
5. 较短路径及稳定路径排序

> [!NOTE]
> 创建时间和 `ctime` 不作为主要信号使用。

### 验证

```bash
python3 -m unittest discover -s tests
python3 -m compileall media_dedupe tests
python3 dedupe.py --help
```

### 许可

MIT

</details>
