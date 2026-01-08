import os
import sys
import struct
import argparse
import datetime
import subprocess
import tempfile

def get_metadata(base_path):
    des_file = base_path + ".des"
    mds_file = base_path + ".mds"
    meta = {}
    
    # Extract Start Time from .des
    if os.path.exists(des_file):
        with open(des_file, 'rb') as f:
            data = f.read()
            for i in range(0, len(data) - 4, 4):
                val = struct.unpack('<I', data[i:i+4])[0]
                if (val >> 24) == 0x48:
                    dt = datetime.datetime.fromtimestamp(val)
                    if 2007 <= dt.year <= 2012:
                        # ISO format for FFmpeg
                        meta["ts_iso"] = dt.strftime('%Y-%m-%dT%H:%M:%SZ')
                        # Format for macOS touch (YYYYMMDDhhmm.ss)
                        meta["ts_touch"] = dt.strftime('%Y%m%d%H%M.%S')
                        break
    
    # Extract Stream ID from .mds
    if os.path.exists(mds_file):
        with open(mds_file, 'rb') as f:
            data = f.read()
            if len(data) >= 0x74:
                meta["stream_id"] = struct.unpack('<I', data[0x70:0x74])[0]
                
    return meta

def is_mov_corrupted(filepath):
    try:
        with open(filepath, 'rb') as f:
            while True:
                header = f.read(8)
                if len(header) < 8: break
                size, kind = struct.unpack('>I4s', header)
                if kind == b'moov': return False
                if size < 8: break
                f.seek(size - 8, 1)
    except: pass
    return True

def fix_video(base_path, in_place=False, output_dir=None):
    input_mov = base_path + ".mov"
    if not os.path.exists(input_mov):
        return

    if is_mov_corrupted(input_mov):
        print(f"Skipping {input_mov}: Corrupted (moov atom not found)")
        return

    meta = get_metadata(base_path)
    if not meta:
        print(f"No valid metadata found for {base_path}")
        return

    # Determine output path
    if in_place:
        fd, output_mov = tempfile.mkstemp(suffix=".mov", dir=os.path.dirname(input_mov))
        os.close(fd)
    elif output_dir:
        os.makedirs(output_dir, exist_ok=True)
        output_mov = os.path.join(output_dir, os.path.basename(input_mov))
    else:
        output_mov = base_path + "_fixed.mov"

    # FFmpeg command
    cmd = [
        'ffmpeg', '-y', '-i', input_mov,
        '-c', 'copy',
        '-map_metadata', '0',
    ]
    
    if "ts_iso" in meta:
        cmd.extend([
            '-metadata', f'creation_time={meta["ts_iso"]}',
            '-metadata', f'com.apple.quicktime.creationdate={meta["ts_iso"]}',
        ])
    
    if "stream_id" in meta:
        cmd.extend(['-metadata', f'comment=Qik Stream ID: {meta["stream_id"]}'])
    
    cmd.append(output_mov)
    
    print(f"Processing {input_mov} with FFmpeg...")
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        
        # Apply filesystem timestamp fix for macOS fallback
        if "ts_touch" in meta:
            subprocess.run(['touch', '-t', meta["ts_touch"], output_mov], check=False)

        if in_place:
            os.replace(output_mov, input_mov)
            print(f"Successfully updated {input_mov} in-place")
        else:
            print(f"Successfully created {output_mov}")
            
    except subprocess.CalledProcessError as e:
        print(f"Error processing {base_path}: {e.stderr.decode()}")
        if in_place and os.path.exists(output_mov):
            os.remove(output_mov)
    except FileNotFoundError:
        print("Error: FFmpeg not found. Please ensure it is installed and in your PATH.")

def main():
    parser = argparse.ArgumentParser(description="Fix Qik metadata using FFmpeg (Better macOS support)")
    parser.add_argument('path', nargs='?', default='.', help="Directory to scan or specific file to process.")
    parser.add_argument('--in-place', action='store_true', help="Modify original files")
    parser.add_argument('-o', '--output-dir', help="Directory to save fixed files")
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
