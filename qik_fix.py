import os
import sys
import struct
import argparse
import shutil
import datetime

def get_metadata_ts(base_path):
    des_file = base_path + ".des"
    if os.path.exists(des_file):
        with open(des_file, 'rb') as f:
            data = f.read()
            for i in range(0, len(data) - 4, 4):
                val = struct.unpack('<I', data[i:i+4])[0]
                if (val >> 24) == 0x48:
                    dt = datetime.datetime.fromtimestamp(val)
                    if 2007 <= dt.year <= 2012:
                        return val
    return None

def patch_mov_timestamps(filepath, timestamp):
    """Update creation/modification times in mvhd and tkhd atoms."""
    qt_ts = timestamp + 2082844800
    patched_count = 0
    
    with open(filepath, 'r+b') as f:
        while True:
            pos = f.tell()
            header = f.read(8)
            if len(header) < 8: break
            size, kind = struct.unpack('>I4s', header)
            
            if kind in (b'moov', b'trak', b'mdia'):
                # Dig deeper into these containers
                continue
            
            if kind in (b'mvhd', b'tkhd', b'mdhd'):
                # Version 0: [ver:1][flags:3][create:4][mod:4]
                f.seek(pos + 8 + 4)
                f.write(struct.pack('>II', qt_ts, qt_ts))
                patched_count += 1
                f.seek(pos + size)
            else:
                if size < 8: break
                f.seek(pos + size)
                
    return patched_count

def fix_video(base_path, in_place=False, output_dir=None):
    input_mov = base_path + ".mov"
    if not os.path.exists(input_mov):
        return

    ts = get_metadata_ts(base_path)
    if not ts:
        print(f"No valid timestamp found in .des for {base_path}")
        return

    if in_place:
        output_mov = input_mov
    elif output_dir:
        os.makedirs(output_dir, exist_ok=True)
        output_mov = os.path.join(output_dir, os.path.basename(input_mov))
    else:
        output_mov = base_path + "_fixed.mov"

    # If not in-place and not outputting to same file, copy first
    if not in_place and output_mov != input_mov:
        shutil.copy2(input_mov, output_mov)

    print(f"Patching {output_mov}...")
    try:
        count = patch_mov_timestamps(output_mov, ts)
        print(f"Patched {count} header atoms in {output_mov}")
    except Exception as e:
        print(f"Error patching {base_path}: {e}")

def main():
    parser = argparse.ArgumentParser(description="Fix Qik video metadata (Pure Python version)")
    parser.add_argument('path', nargs='?', default='.', help="Directory to scan or specific file to process.")
    parser.add_argument('--in-place', action='store_true', help="Modify original files")
    parser.add_argument('-o', '--output-dir', help="Directory to save fixed files (retains original filenames)")
    args = parser.parse_args()

    path = args.path
    if os.path.isdir(path):
        targets = set()
        for f in os.listdir(path):
            if f.endswith('.mov') and "_fixed" not in f:
                targets.add(os.path.join(path, f[:-4]))
        targets = sorted(list(targets))
    else:
        base = path.rsplit('.', 1)[0] if '.' in path else path
        targets = [base]

    for target in targets:
        fix_video(target, in_place=args.in_place, output_dir=args.output_dir)

if __name__ == "__main__":
    main()