# Qik Video Metadata Reverse Engineering Notes

## Overview
This document summarizes the investigation into the proprietary metadata format used by the legacy Qik iOS application (circa 2008-2010). The metadata is stored in several files accompanying the standard QuickTime `.mov` container.

## File Extension Summary
| Extension | Type | Observations |
| :--- | :--- | :--- |
| `.mov` | Video/Audio | Standard MPEG-4/QuickTime container. Headers (like `mvhd`) often have missing or placeholder timestamps (e.g., 1970). |
| `.mds` | Stream Metadata | Fixed size (2574 bytes). Contains global identifiers and original file metrics. |
| `.des` | Frame Metadata | Variable size. Number of 16-byte records typically correlates to the number of video frames. |
| `.mdl` | Link Metadata | Small auxiliary file (12-72 bytes), likely containing session status flags. |
| `.inf` | Info File | Small binary file (56 bytes). Contains a Stream ID at offset `0x18`. Seen in cases where the video file itself is missing. |
| `.png` | Thumbnail | Small image (approx. 99x74) used for gallery previews. |

## Detailed File Structures (Draft)

### 1. `.mds` (Stream Metadata)
...
- **Offset 0x7C (uint32_le):** Reported File Size. Usually slightly smaller than the final `.mov`, possibly representing the raw stream size before final atom encapsulation.

### 2. `.inf` (Info Metadata)
- **Offset 0x18 (uint32_le):** Stream ID. Matches the ID found in `.mds` or follows a sequential pattern.

### 3. `.des` (Descriptor/Frame Metadata)
The file header starts with `10 00 00 ca`.
- **Timestamp Extraction:** Searching for 4-byte little-endian integers starting with `0x48` (e.g., `0x480D4960`) reveals Unix timestamps from 2008. These values increment throughout the file, providing a timeline of the recording.
- **Coordinate Hypotheses:** The files contain repeating 4-byte patterns. Given the `CoreLocation` symbols found in the `Qik` binary, these are likely fixed-point GPS coordinates or accelerometer data. 
    - *Common prefixes:* `0x72` (corresponds to ~114 in decimal) and `0x30` (corresponds to ~48 in decimal).
- **Record Size:** Data appears structured in 16-byte chunks.

### 3. `.mdl` (Metadata Link)
Shares the same `c6 b8 a5 80` magic number as `.mds`. Appears to contain internal state flags.

## Binary Analysis (Qik Binary)
The `Qik` binary is a **Mach-O armv6** executable.
- **Key Strings found:**
    - `.des`, `.mds`, `.mdl` extensions.
    - `Bad init parameter: desFilePath is NULL`
    - `m_StartTimeStamp`, `m_streamId`
    - `locationManager:didUpdateToLocation:fromLocation:`
- **Notable Logic:** The binary uses `QTBuf` and `QBaseDes` classes for data buffering and description handling.

## Archival Recommendations
When archiving Qik videos, the standard `.mov` file is insufficient as it lacks accurate temporal and spatial metadata. The `.des` and `.mds` files must be preserved to reconstruct:
1. Exact recording date/time (from `.des` headers/records).
2. Geographic location (embedded in `.des` records).
3. Original Stream ID (from `.mds` at `0x70`).

## Tools Developed
- `qik_info.py`: A discovery tool to scan a directory and print a summary of hidden metadata (Stream ID, original stream size, and estimated recording date).
- `qik_fix.py`: A utility to embed discovered metadata (Creation Time, Stream ID) directly into the `.mov` files using `ffmpeg`.
    - **Non-destructive (default):** Creates a `*_fixed.mov` file.
    - **In-place:** Use `--in-place` to update original files safely.
- `tmp/parse_des.py`: (Research tool) Used to inspect raw coordinate bytes and record structures within `.des` files.
