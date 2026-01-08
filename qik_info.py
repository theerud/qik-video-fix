import os
import sys
import struct
import datetime
import argparse

def get_mov_info(filepath):
    """Pure Python MOV duration and creation time extractor."""
    info = {"duration": None, "creation_time": None, "corrupted": True}
    try:
        with open(filepath, 'rb') as f:
            while True:
                header = f.read(8)
                if len(header) < 8: break
                size, kind = struct.unpack('>I4s', header)
                if kind == b'moov':
                    info["corrupted"] = False
                    continue # Dig inside moov
                if kind == b'mvhd':
                    # mvhd version 0: [size:4][kind:4][ver:1][flags:3][create:4][mod:4][timescale:4][duration:4]
                    data = f.read(size - 8)
                    ver = data[0]
                    if ver == 0:
                        create_time = struct.unpack('>I', data[4:8])[0]
                        timescale = struct.unpack('>I', data[12:16])[0]
                        duration = struct.unpack('>I', data[16:20])[0]
                    else: # version 1
                        create_time = struct.unpack('>Q', data[4:12])[0]
                        timescale = struct.unpack('>I', data[20:24])[0]
                        duration = struct.unpack('>Q', data[24:32])[0]
                    
                    if timescale > 0:
                        info["duration"] = duration / timescale
                    
                    # Mac epoch is 1904-01-01. Unix is 1970-01-01.
                    if create_time > 0:
                        unix_ts = create_time - 2082844800
                        if unix_ts > 0:
                            info["creation_time"] = datetime.datetime.fromtimestamp(unix_ts).strftime('%Y-%m-%d %H:%M:%S')
                    return info
                else:
                    if size < 8: break
                    f.seek(size - 8, 1)
    except Exception:
        pass
    return info

def parse_inf(filepath):
    if not os.path.exists(filepath): return None
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
            if len(data) >= 0x1C:
                stream_id = struct.unpack('<I', data[0x18:0x1C])[0]
                return {"Stream ID (inf)": stream_id}
    except: pass
    return None

def parse_qik_metadata(base_path):
    mov_file = base_path + ".mov"
    des_file = base_path + ".des"
    mds_file = base_path + ".mds"
    inf_file = base_path + ".inf"
    png_file = base_path + ".png"
    
    info = {"Base Name": os.path.basename(base_path)}
    
    if os.path.exists(mov_file):
        mov_info = get_mov_info(mov_file)
        info["File"] = mov_file
        if mov_info.get("corrupted"):
            info["Status"] = "CORRUPTED (Missing moov atom)"
        info["Duration"] = mov_info["duration"]
        info["MOV Creation Time"] = mov_info["creation_time"]
        info["Size"] = os.path.getsize(mov_file)
    elif os.path.exists(png_file):
        info["File"] = png_file
        info["Type"] = "Thumbnail Only"

    inf_data = parse_inf(inf_file)
    if inf_data: info.update(inf_data)

    if os.path.exists(mds_file):
        with open(mds_file, 'rb') as f:
            data = f.read()
            if len(data) >= 0x80:
                info["Stream ID"] = struct.unpack('<I', data[0x70:0x74])[0]
                info["MDS Reported Size"] = struct.unpack('<I', data[0x7C:0x80])[0]

    if os.path.exists(des_file):
        with open(des_file, 'rb') as f:
            data = f.read()
            timestamps = []
            for i in range(0, len(data) - 4, 4):
                val = struct.unpack('<I', data[i:i+4])[0]
                if (val >> 24) == 0x48:
                    dt = datetime.datetime.fromtimestamp(val)
                    if 2007 <= dt.year <= 2012: timestamps.append(val)
            if timestamps:
                info["Start Time (est)"] = datetime.datetime.fromtimestamp(timestamps[0]).strftime('%Y-%m-%d %H:%M:%S')
                info["End Time (est)"] = datetime.datetime.fromtimestamp(timestamps[-1]).strftime('%Y-%m-%d %H:%M:%S')

    print("-" * 45)
    for k, v in info.items():
        if v is not None: print(f"{k:22}: {v}")

def main():
    parser = argparse.ArgumentParser(description="Scan Qik metadata.")
    parser.add_argument('path', nargs='?', default='.', help="Directory to scan or specific file to process.")
    args = parser.parse_args()

    path = args.path
    if os.path.isdir(path):
        bases = set()
        for f in os.listdir(path):
            if f.endswith(('.mov', '.inf', '.png', '.des', '.mds')):
                # Filter out fixed files to reduce noise
                if '_fixed' in f: continue
                bases.add(os.path.join(path, f.rsplit('.', 1)[0]))
        targets = sorted(list(bases))
    else:
        # It's a file or base name
        base = path.rsplit('.', 1)[0] if '.' in path else path
        targets = [base]

    for target in targets:
        parse_qik_metadata(target)

if __name__ == "__main__":
    main()
