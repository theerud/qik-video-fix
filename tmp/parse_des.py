import sys
import struct

def parse_des(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    # Header 4 bytes? 1000 00ca
    print(f"File: {filename}, size: {len(data)}")
    
    # Try 16-byte records
    for i in range(0, len(data), 16):
        chunk = data[i:i+16]
        if len(chunk) < 16:
            break
        
        # Unpack as 4 little-endian integers
        vals = struct.unpack('<IIII', chunk)
        
        # Check if they look like coordinates
        # Assume 0x48xxxxxx is a fixed-point coordinate
        coords = []
        for v in vals:
            if (v >> 24) == 0x48:
                # 72.xxxx
                coords.append(f"72.{(v & 0xFFFFFF):06d}")
            elif (v >> 24) == 0x30:
                # 48.xxxx
                coords.append(f"48.{(v & 0xFFFFFF):06d}")
            else:
                coords.append(f"{v:08x}")
        
        print(f"{i:04x}: {' '.join(coords)}")

if __name__ == "__main__":
    parse_des(sys.argv[1])
