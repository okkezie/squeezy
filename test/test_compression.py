import os
import hashlib
import sys
sys.path.append('/testbed/squezzy/src')
from compression import compress, decompress, extract_tar_to_dir

def get_size(file_path):
    return os.path.getsize(file_path)

def get_hash(file_path):
    hash_md5 = hashlib.md5()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

file_path = '/testbed/squezzy/test/data/test1gb.bin'
print(get_size(file_path))
print(get_hash(file_path))

with open(file_path, 'rb') as f:
    data = f.read()
compressed = compress(data)
comp_path = file_path + '.sqz'
with open(comp_path, 'wb') as f:
    f.write(compressed)
print(get_size(comp_path))
print(get_hash(comp_path))

decompressed = decompress(compressed)
decomp_path = file_path + '.decompressed'
with open(decomp_path, 'wb') as f:
    f.write(decompressed)
print(get_size(decomp_path))
print(get_hash(decomp_path))

orig_hash = get_hash(file_path)
decomp_hash = get_hash(decomp_path)
comp_hash = get_hash(comp_path)
print("Hashes before and after match:" , orig_hash == decomp_hash)
print("Hash after compression same as before:" , orig_hash == comp_hash)
print("Size after compression smaller:" , get_size(comp_path) < get_size(file_path))

def get_dir_size(dir_path):
    total = 0
    for root, _, files in os.walk(dir_path):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    return total

def get_dir_file_count(dir_path):
    count = 0
    for root, _, files in os.walk(dir_path):
        count += len(files)
    return count

import tempfile
import shutil
small_dir = tempfile.mkdtemp()
shutil.copy('/testbed/squezzy/test/data/test.txt', small_dir)
shutil.copy('/testbed/squezzy/test/data/unique.txt', small_dir)
dir_path = small_dir
print(get_dir_size(dir_path))
print(get_dir_file_count(dir_path))

with open(dir_path + '.sqz', 'wb') as f:  # temp name
    compressed = compress(dir_path)
    f.write(compressed)
comp_path = dir_path + '.sqz'
print(get_size(comp_path))
print(get_dir_file_count(dir_path))  # same count

decompressed_bytes = decompress(compressed)
decomp_dir = dir_path + '_decompressed'
os.makedirs(decomp_dir, exist_ok=True)
extract_tar_to_dir(decompressed_bytes, decomp_dir)
print(get_dir_size(decomp_dir))
print(get_dir_file_count(decomp_dir))

print("Dir hashes (file counts) before and after match:" , get_dir_file_count(dir_path) == get_dir_file_count(decomp_dir))
print("Dir size after compression smaller:" , get_size(comp_path) < get_dir_size(dir_path))

Cleanup
os.remove(comp_path)
shutil.rmtree(decomp_dir)
shutil.rmtree(small_dir)
