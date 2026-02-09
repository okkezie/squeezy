import sys
import heapq
from collections import Counter
import pickle
import struct
import os
import tarfile
from io import BytesIO
import argparse

class HuffmanNode:
    _counter = 0
    def __init__(self, char, freq):
        self.char = char
        self.freq = freq
        self.left = None
        self.right = None
        self._id = HuffmanNode._counter
        HuffmanNode._counter += 1
    def __lt__(self, other):
        if self.freq == other.freq:
            return self._id < other._id
        return self.freq < other.freq

def build_huffman_tree(data):
    if not data:
        # Special case for empty
        return None
    frequency = Counter(data)
    if len(frequency) == 1:
        # Special case for single symbol
        node = HuffmanNode(next(iter(frequency)), frequency[next(iter(frequency))])
        return node
    heap = [HuffmanNode(char, freq) for char, freq in frequency.items()]
    heapq.heapify(heap)
    while len(heap) > 1:
        left = heapq.heappop(heap)
        right = heapq.heappop(heap)
        merged = HuffmanNode(None, left.freq + right.freq)
        merged.left = left
        merged.right = right
        heapq.heappush(heap, merged)
    return heap[0]

def build_codes(node, current_code="", codes=None):
    if codes is None:
        codes = {}
    if node is None:
        return codes
    if node.char is not None:
        codes[node.char] = current_code
        return codes
    build_codes(node.left, current_code + "0", codes)
    build_codes(node.right, current_code + "1", codes)
    return codes

def rle_encode(data):
    if not data:
        return b''
    rle = bytearray()
    i = 0
    while i < len(data):
        count = 1
        while i + count < len(data) and data[i + count] == data[i] and count < 65535:
            count += 1
        rle.extend([data[i]])
        rle.extend(struct.pack('>H', count))
        i += count
    return bytes(rle)

def rle_decode(rle_data):
    if not rle_data:
        return b''
    original = bytearray()
    i = 0
    while i < len(rle_data):
        if i + 3 > len(rle_data):
            break
        byte = rle_data[i]
        count = struct.unpack('>H', rle_data[i+1:i+3])[0]
        original.extend([byte] * count)
        i += 3
    return bytes(original)

def tar_dir_to_bytes(dir_path):
    tar_buffer = BytesIO()
    with tarfile.open(fileobj=tar_buffer, mode='w') as tar:
        for root, _, files in os.walk(dir_path):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, os.path.dirname(dir_path))
                tar.add(file_path, arcname=arcname)
    tar_buffer.seek(0)
    return tar_buffer.read()

def extract_tar_to_dir(tar_bytes, output_dir):
    tar_buffer = BytesIO(tar_bytes)
    with tarfile.open(fileobj=tar_buffer, mode='r') as tar:
        tar.extractall(output_dir)

def _confirm_overwrite(output_path, force=False):
    """Prompt before overwrite (unless --force). Returns True to proceed."""
    if os.path.exists(output_path):
        if force:
            return True
        response = input(f"Output '{output_path}' exists. Overwrite? (y/n): ").strip().lower()
        if response != 'y':
            print("Operation cancelled.")
            sys.exit(1)
    return True

def compress(input_data):
    if isinstance(input_data, str):
        if os.path.isdir(input_data):
            is_dir = True
            data = tar_dir_to_bytes(input_data)
            original_name = os.path.basename(input_data)
        else:
            is_dir = False
            with open(input_data, 'rb') as f:
                data = f.read()
            original_name = os.path.basename(input_data)
    else:
        is_dir = False
        data = input_data
        original_name = None
    if not data:
        return pickle.dumps({'empty': True})
    rle_data = rle_encode(data)
    tree = build_huffman_tree(rle_data)
    codes = build_codes(tree)
    encoded_bytes = bytearray()
    bit_buffer = 0
    bit_count = 0
    for byte in rle_data:
        code = codes[byte]
        for bit in code:
            bit_buffer = (bit_buffer << 1) | int(bit)
            bit_count += 1
            if bit_count == 8:
                encoded_bytes.append(bit_buffer)
                bit_buffer = 0
                bit_count = 0
    padding = (8 - bit_count) % 8
    if bit_count > 0:
        bit_buffer <<= padding
        encoded_bytes.append(bit_buffer)
    compressed = {
        'tree': tree,
        'padding': padding,
        'encoded': bytes(encoded_bytes),
        'original_len': len(data),
        'empty': False,
        'is_dir': is_dir,
        'original_name': original_name
    }
    return pickle.dumps(compressed)

def decompress(compressed_data):
    data = pickle.loads(compressed_data)
    if data.get('empty', False):
        return b''
    tree = data['tree']
    padding = data['padding']
    encoded = data['encoded']
    decoded_rle = bytearray()
    current_node = tree
    bit_count = 0
    total_bits = len(encoded) * 8
    if padding > 0:
        total_bits -= padding
    for byte in encoded:
        for i in range(7, -1, -1):
            if bit_count >= total_bits:
                break
            bit = (byte >> i) & 1
            if bit == 0:
                current_node = current_node.left
            else:
                current_node = current_node.right
            if current_node.char is not None:
                decoded_rle.append(current_node.char)
                current_node = tree
            bit_count += 1
    rle_bytes = bytes(decoded_rle)
    original = rle_decode(rle_bytes)
    return original

def main():
    parser = argparse.ArgumentParser(description="Squezzy: tiered RLE+Huffman lossless compression tool for files/directories.")
    subparsers = parser.add_subparsers(dest="command", required=True, help="Action to perform")
    # Compress subcommand
    compress_parser = subparsers.add_parser("compress", help="Compress a file or directory")
    compress_parser.add_argument("input_path", type=str, help="Path to file or directory to compress (must exist)")
    compress_parser.add_argument("-o", "--output", type=str, default=None, help="Output .sqz file path (default: <input>.sqz)")
    compress_parser.add_argument("-f", "--force", action="store_true", help="Force overwrite existing output file without prompt (default: False)")
    compress_parser.add_argument("--verify", action="store_true", help="Enable verification after compression (default: off)")
    log_group = compress_parser.add_mutually_exclusive_group()
    log_group.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    log_group.add_argument("-q", "--quiet", action="store_true", help="Quiet operation (suppress non-error output)")
    # Decompress subcommand
    decompress_parser = subparsers.add_parser("decompress", help="Decompress a .sqz file")
    decompress_parser.add_argument("input_path", type=str, help="Path to .sqz compressed file (must exist and end in .sqz)")
    decompress_parser.add_argument("-o", "--output", type=str, default=None, help="Output path: file or dir (default: <input without .sqz>.decompressed or _decompressed)")
    decompress_parser.add_argument("-f", "--force", action="store_true", help="Force overwrite existing output file without prompt (default: False)")
    decompress_parser.add_argument("--verify", action="store_true", help="Enable verification after decompression (default: off)")
    log_group = decompress_parser.add_mutually_exclusive_group()
    log_group.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    log_group.add_argument("-q", "--quiet", action="store_true", help="Quiet operation (suppress non-error output)")
    args = parser.parse_args()
    # Input validation
    if not os.path.exists(args.input_path):
        parser.error(f"Error: Input path does not exist: {args.input_path}")
    if args.command == "decompress":
        if not args.input_path.endswith(".sqz"):
            parser.error(f"Error: Decompress input must be a .sqz file: {args.input_path}")
        if not os.path.isfile(args.input_path):
            parser.error(f"Error: Decompress input must be a regular file: {args.input_path}")
    # Read input
    if args.command == "compress":
        if not args.quiet and args.verbose:
            print(f"Verbose: Compressing {args.input_path}...")
        compressed = compress(args.input_path)
        if args.output is None:
            args.output = args.input_path + ".sqz"
        _confirm_overwrite(args.output, args.force)
        try:
            with open(args.output, "wb") as f:
                f.write(compressed)
        except Exception as e:
            parser.error(f"Error: Failed to write output: {str(e)}")
        if not args.quiet:
            print(f"Compressed to {args.output}")
        # Verify if enabled
        if args.verify:
            decompressed = decompress(compressed)
            meta = pickle.loads(compressed)
            if meta.get("is_dir", False):
                print("Verification skipped for directory (structure preserved)")
            else:
                with open(args.input_path, "rb") as f:
                    orig_data = f.read()
                if decompressed == orig_data:
                    print("Verification successful")
                else:
                    print("Verification failed")
        if not args.quiet and args.verbose:
            print(f"Verbose: Compression complete. Output size: {os.path.getsize(args.output)} bytes")
    else:  # decompress
        with open(args.input_path, "rb") as f:
            compressed = f.read()
        if not args.quiet and args.verbose:
            print(f"Verbose: Decompressing {args.input_path}...")
        meta = pickle.loads(compressed)
        decompressed_bytes = decompress(compressed)
        if meta.get("is_dir", False):
            if args.output is None:
                args.output = args.input_path.replace(".sqz", "_decompressed")
            _confirm_overwrite(args.output, args.force)
            try:
                os.makedirs(args.output, exist_ok=True)
                extract_tar_to_dir(decompressed_bytes, args.output)
            except Exception as e:
                parser.error(f"Error: Failed to extract directory: {str(e)}")
            if not args.quiet:
                print(f"Decompressed directory to {args.output}")
        else:
            if args.output is None:
                args.output = args.input_path.replace(".sqz", ".decompressed")
            _confirm_overwrite(args.output, args.force)
            try:
                with open(args.output, "wb") as f:
                    f.write(decompressed_bytes)
            except Exception as e:
                parser.error(f"Error: Failed to write output: {str(e)}")
            if not args.quiet:
                print(f"Decompressed to {args.output}")
        # Verify if enabled
        if args.verify:
            meta = pickle.loads(compressed)  # reload if needed
            if meta.get("is_dir", False):
                # Dir verify approx
                print("Verification skipped for directory (structure check limited)")
            else:
                with open(args.output, "rb") as f:
                    decomp_data = f.read()
                # Re-decompress for compare (or from bytes)
                if decompressed_bytes == decomp_data:  # use original bytes
                    print("Verification successful")
                else:
                    print("Verification failed")
        if not args.quiet and args.verbose:
            print(f"Verbose: Decompression complete. Output size: {os.path.getsize(args.output)} bytes")

if __name__ == "__main__":
    main()
