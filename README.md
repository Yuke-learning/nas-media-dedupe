# NAS Media Dedupe

一个面向 NAS 相册目录的安全精确去重工具。它只处理“内容完全相同”的照片和视频，不做相似照片删除，不直接删除文件，而是先生成计划，再把重复副本移动到隔离区，并保留恢复清单。

## 项目背景

这个项目最初是为飞牛系统 NAS 相册整理而写的。

飞牛系统自带相册已经具备相似照片相关能力，但它对精确重复文件的处理并不够适合长期整理媒体库：默认保留最新的那一张图片。对于多年累积的相册、手机备份、微信导出、旧硬盘备份来说，“最新导入”往往只是复制时间，不一定是最应该保留的原始目录。

本工具解决的是另一个问题：在不打乱原目录结构的前提下，找出内容完全一致的媒体文件，并按用户配置的目录优先级保留更合理的一份。

## 它适合做什么

- 扫描 NAS 中大量嵌套的照片和视频目录。
- 识别完全重复文件：同文件大小，并且完整文件哈希相同。
- 在整个根目录范围内全局去重，而不是只在单个子目录内比较。
- 通过 SQLite 缓存扫描和哈希结果，支持增量重复运行。
- 生成 JSON 去重计划，执行前可审阅。
- 将重复副本移动到 quarantine 隔离区，而不是直接删除。
- 通过 manifest 恢复已隔离文件。

## 它不适合做什么

- 不判断相似照片。
- 不判断相似视频片段。
- 不自动永久删除文件。
- 不负责重组你的相册目录。

不做相似照片是有意设计：飞牛相册已经覆盖相似照片场景，而本项目专注于更低风险、更可审计的“精确重复文件”清理。

## 安全模型

本工具的安全边界很朴素：

1. 只有同大小且完整文件哈希相同，才会被视为精确重复。
2. `plan` 只生成计划文件，不移动任何东西。
3. `execute --dry-run` 会做执行前校验，但不移动文件。
4. 正式 `execute` 也不会删除文件，只会移动到 `workdir/quarantine/<plan_id>/`。
5. 执行前会重新校验保留文件和待移动文件的大小及哈希。
6. 每次执行都会生成 `manifest.json`，可用于恢复。

如果你不确定，先只运行到 `summary` 和 `execute --dry-run`。

## 快速开始

项目是纯 Python 目录，无必需第三方依赖。建议 Python 3.11 或更高版本。

```bash
cd nas-media-dedupe
python3 dedupe.py
```

这会进入交互菜单：

```text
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

第一次使用建议按菜单从 1 到 7 走完，确认计划没有问题后，再执行第 8 步。

## 命令行用法

也可以不使用菜单，直接运行命令。

### 1. 创建配置

```bash
python3 dedupe.py init --output dedupe.config.json --root /vol3/1000/Photos
```

生成后建议打开 `dedupe.config.json`，重点检查：

- `root`：要扫描的媒体根目录。
- `workdir`：数据库、计划、隔离区所在目录。
- `keep_priority_dirs`：优先保留的目录。
- `low_priority_dir_names`：低优先级目录名，比如备份、导出、临时目录。

推荐让 `workdir` 和 `root` 在同一个卷上，例如：

```json
{
  "root": "/vol3/1000/Photos",
  "workdir": "/vol3/1000/.media_dedupe"
}
```

这样隔离移动通常是同卷 rename，速度更快，也更少出意外。

### 2. 环境检查

```bash
python3 dedupe.py doctor --config dedupe.config.json
```

`doctor` 会检查：

- Python 版本。
- `root` 是否存在。
- `workdir` 是否可写。
- `root` 和 `workdir` 是否在同一文件系统。
- `workdir` 是否会被扫描排除。
- 媒体扩展名和哈希算法配置。

### 3. 扫描媒体库

```bash
python3 dedupe.py scan --config dedupe.config.json
```

扫描会递归读取目录信息，并写入 SQLite。它不会读取完整文件内容。

### 4. 计算候选哈希

```bash
python3 dedupe.py hash --config dedupe.config.json
```

只有“文件大小相同且数量超过 1”的候选文件会被读取并计算完整哈希。文件大小唯一的文件会被跳过，以减少 NAS IO 压力。

### 5. 生成去重计划

```bash
python3 dedupe.py plan --config dedupe.config.json
```

计划会写入：

```text
workdir/plans/exact_<timestamp>.json
```

### 6. 查看计划摘要

```bash
python3 dedupe.py summary --config dedupe.config.json
```

摘要会显示：

- 重复组数量。
- 可隔离文件数量。
- 可隔离总大小。
- 图片/视频分布。
- 保留文件主要来自哪些顶层目录。
- 待隔离文件主要来自哪些顶层目录。
- 是否存在根目录外路径。

如果摘要不符合预期，不要执行移动，先调整配置后重新生成计划。

### 7. 执行 dry-run

```bash
python3 dedupe.py execute --plan /path/to/exact_plan.json --dry-run
```

dry-run 会做执行前校验，并生成 dry-run manifest，但不会移动文件。

### 8. 移动到隔离区

```bash
python3 dedupe.py execute --plan /path/to/exact_plan.json
```

重复副本会被移动到：

```text
workdir/quarantine/<plan_id>/
```

原相对路径会尽量保留，方便人工检查和恢复。

### 9. 恢复文件

每次正式执行都会生成：

```text
workdir/quarantine/<plan_id>/manifest.json
```

先 dry-run 恢复：

```bash
python3 dedupe.py restore --manifest /path/to/manifest.json --dry-run
```

确认后真实恢复：

```bash
python3 dedupe.py restore --manifest /path/to/manifest.json
```

`restore` 不会覆盖原路径上已经存在的文件。

## 保留规则

当多个文件内容完全相同时，工具会选择一个 `keep`，其余作为 `delete_candidates` 写入计划。

保留规则按以下顺序评分：

1. 优先保留 `keep_priority_dirs` 中的目录。
2. 避开 `low_priority_dir_names` 中的目录名。
3. 优先保留路径中包含规范目录名的文件，例如 `2021`。
4. 用较早的 `mtime` 做弱排序依据。
5. 用较短路径和稳定路径排序兜底。

为什么不优先使用“创建时间”？

NAS、SMB、Windows 复制、同步和备份过程经常会改变文件系统创建时间。对媒体库来说，创建时间常常只是“复制到 NAS 的时间”，不一定代表原始文件。因此本项目默认不把创建时间或 `ctime` 作为主要依据。

## 推荐配置思路

如果你的目录大致是：

```text
/photos/2020
/photos/2021
/photos/phone_backup
/photos/wechat_export
/photos/old_disk_backup
```

可以把年份目录放进 `keep_priority_dirs`，把备份和导出目录名放进 `low_priority_dir_names`。

对于飞牛 NAS，如果你的相册目录里既有正式整理目录，也有手机备份、微信导出、旧硬盘备份，建议先用小范围目录试跑，确认 `summary` 里的 keep/delete 分布符合你的习惯，再扩大到全量目录。

## 支持的媒体类型

默认扩展名包括：

```text
.jpg .jpeg .png .heic .webp .gif
.mp4 .mov .mkv .avi .m4v .3gp
```

可以在配置文件中修改 `media_extensions`。

## 便携安装

复制整个目录即可：

```bash
rsync -av nas-media-dedupe/ user@host:/some/path/nas-media-dedupe/
ssh user@host
cd /some/path/nas-media-dedupe
python3 dedupe.py doctor --config dedupe.config.json
```

项目没有必需第三方依赖。可选的 `blake3` 支持暂不作为默认路径，默认使用 Python 标准库中的 `sha256`。

## 开发和测试

```bash
python3 -m unittest discover -s tests
python3 -m compileall media_dedupe tests dedupe.py
python3 dedupe.py --help
```

## License

MIT

## English Summary

NAS Media Dedupe is a safe exact-duplicate cleaner for NAS photo and video libraries. It is designed for cases where the built-in album app can handle similar photos, but exact duplicate cleanup needs a safer and more configurable keeper policy.

It scans a root directory recursively, hashes same-size candidates, writes a JSON plan, and moves duplicate candidates into quarantine instead of deleting them. Every move is recorded in a manifest so files can be restored.

Quick start:

```bash
python3 dedupe.py init --output dedupe.config.json --root /vol3/1000/Photos
python3 dedupe.py doctor --config dedupe.config.json
python3 dedupe.py scan --config dedupe.config.json
python3 dedupe.py hash --config dedupe.config.json
python3 dedupe.py plan --config dedupe.config.json
python3 dedupe.py summary --config dedupe.config.json
python3 dedupe.py execute --plan /path/to/plan.json --dry-run
```
