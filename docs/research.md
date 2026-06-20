# Research Notes

## ImageContrastTools

Repository reviewed: `html365/ImageContrastTools`.

Decision: do not keep it as a dependency or project component.

Reasons:

- It is an Electron/Vue desktop application, while this project targets a portable
  NAS-friendly Python CLI.
- Its active implementation only scans JPG/JPEG/PNG files.
- Its duplicate grouping is based on a resized 32x32 grayscale image buffer hashed
  with MD5. That is not a full-file duplicate hash and is not a standard perceptual
  hash workflow.
- The commented code mentions pixel-level comparison and worker tasks, but those
  paths are not part of the active implementation.
- It has no SQLite cache, resumable scanning, incremental hashing, quarantine
  manifest, restore workflow, or NAS safety checks.
- It does not support video duplicate detection.

Reusable ideas:

- A user-facing review flow before destructive actions.
- A simple grouped result model.
- The general idea of moving duplicates aside instead of forcing immediate deletion.

Current project direction:

- Keep a pure Python directory that can be copied to a NAS and run with
  `python3 dedupe.py`.
- Only perform exact duplicate detection: same size plus full-file hash.
- Move duplicates into quarantine, never delete directly.
- Keep JSON plans and manifests so every move is auditable and restorable.

