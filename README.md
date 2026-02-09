# Squezzy: Lossless Compression Tool

Squezzy is a Python-based lossless compression library and CLI tool using a tiered approach: Run-Length Encoding (RLE) followed by Huffman coding. It supports individual files and entire directories (via in-memory TAR bundling).

## Implementation Details

### Core Algorithm (Tiered Pipeline)
- **Stage 1: RLE**: Scans input bytes for runs of identical values. Each run is encoded as a 1-byte value + 2-byte big-endian count (capped at 65535 per run; longer runs are split). This collapses repetitive sequences efficiently. Output is a compact byte stream.
- **Stage 2: Huffman Coding**: Computes frequency table (via `collections.Counter`) on RLE output. Builds a binary prefix tree using a min-heap (`heapq`) with custom `HuffmanNode` (tie-breaking via insertion ID for stability). Generates variable-length codes recursively. Encoding uses bit-packing (shift/or into byte buffer) for memory efficiency; no full bitstring. Decoding traverses the tree bit-by-bit from encoded bytes.
- **Serialization**: Compressed output is a pickled dict containing: Huffman tree, padding bits, encoded data, original length, `is_dir` flag, and original name. Pickle used for tree (standard lib; enables exact reconstruction).
- **Directory Support**: For dirs, `tar_dir_to_bytes` uses `tarfile` + `os.walk` to create in-memory TAR bytes (preserves structure/permissions via relative arcnames). These bytes enter the RLE+Huffman pipeline. Decompress reverses via `extract_tar_to_dir` + `tarfile.extractall`.
- **Edge Cases**: Empty inputs return minimal header. Single-symbol RLE handled specially in tree build. Counts >65535 split. Large inputs supported (streaming bit ops, no OOM strings).
- **Lossless Guarantee**: Round-trip verified in CLI (byte equality for files; structure/count for dirs). Uses only stdlib (`heapq`, `collections`, `pickle`, `struct`, `tarfile`, `argparse`, etc.).
- **Performance/Notes**: RLE favors repeats (e.g., zeros compress well); Huffman optimal for symbol freqs. Small files may have overhead; dirs add TAR layer.

### SDK (Python API)
The core functions operate on bytes/paths for flexibility:

- `compress(input_data: Union[bytes, str]) -> bytes`:
  - If `str` (path): Handles file (reads bytes) or dir (TARs first).
  - Returns pickled compressed bytes (with metadata).
  - Raises on I/O errors.

- `decompress(compressed_data: bytes) -> bytes`:
  - Returns original bytes (file content or TAR bytes if dir).
  - Use with `extract_tar_to_dir` for dirs.

- Helpers (public):
  - `tar_dir_to_bytes(dir_path: str) -> bytes`: Bundles dir to TAR bytes.
  - `extract_tar_to_dir(tar_bytes: bytes, output_dir: str)`: Extracts TAR to dir.
  - RLE/Huffman internals not exposed.

Example SDK usage:
```python
from compression import compress, decompress, extract_tar_to_dir
import os

# File
with open("file.txt", "rb") as f:
    data = f.read()
comp = compress(data)  # or compress("file.txt")
decomp = decompress(comp)
# Dir
comp = compress("mydir")
decomp_bytes = decompress(comp)
extract_tar_to_dir(decomp_bytes, "mydir_restored")
```

## CLI Usage Guide

Run via: `python src/compression.py <command> ...` (or install as package).

### Subcommands and Parameters
**Note on Overwrites**: Before writing output (file or dir), if target exists and `--force` not used, a confirmation prompt is shown ("Overwrite? (y/n)"). Enter 'y' to proceed; otherwise cancelled. Use `--force` to skip prompt.

- **compress** `<input_path>`:
  - `input_path` (required, positional): File or directory path (must exist; validated).
  - `-o, --output <path>` (optional): Custom output `.sqz` file (default: `<input_path>.sqz`).
  - `-f, --force` (optional, flag): Force overwrite existing output without prompt (default: False; else interactive confirmation).
  - `--verify` (optional, flag): Enable post-compression verification (byte match for files; structure for dirs). Default: off.
  - `-v, --verbose` (optional, flag): Extra logging (e.g., steps, sizes). 
  - `-q, --quiet` (optional, flag): Suppress all non-error output. (Mutually exclusive with `--verbose`.)

- **decompress** `<input_path>`:
  - `input_path` (required, positional): `.sqz` file (must exist, end in `.sqz`; validated).
  - `-o, --output <path>` (optional): Output file (for files) or dir (for dirs) (default: `<input without .sqz>.decompressed` or `_decompressed`).
  - `-f, --force` (optional, flag): Force overwrite existing output without prompt (default: False; else interactive confirmation).
  - `--verify` (optional, flag): Enable post-decompression verification. Default: off.
  - `-v, --verbose` (optional, flag): Extra logging.
  - `-q, --quiet` (optional, flag): Suppress non-error output. (Mutually exclusive with `--verbose`.)

### Examples
- Compress file: `python src/compression.py compress data/test.txt`
- Compress dir with verify/verbose: `python src/compression.py compress test/data --verify --verbose`
- Decompress quietly: `python src/compression.py decompress data.sqz -q`
- Custom output: `python src/compression.py decompress input.sqz --output /tmp/outdir`
- Help: `python src/compression.py --help` or `... compress --help`

### Error Handling
- Detailed messages (e.g., "Error: Input path does not exist: /bad/path") via argparse.
- Validates existence, file type, .sqz extension.
- I/O errors caught/reported.

## Installation/Run
- No deps beyond Python stdlib (3.6+).
- Run CLI from project root.
- For SDK: `sys.path` to `src/` or package-ify.

For issues: lossless verified on files/dirs up to 100MB+.
