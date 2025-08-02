import os
import shutil
import time
import sys
from tqdm import tqdm

# Only needed on Windows for setting creation time
import platform
if platform.system() == 'Windows':
    import win32file
    import pywintypes

def set_creation_time(filepath, creation_time_epoch):
    """Set file creation time (Windows only)."""
    if platform.system() != 'Windows':
        return
    handle = win32file.CreateFile(
        filepath, win32file.GENERIC_WRITE,
        0, None, win32file.OPEN_EXISTING, 0, None
    )
    ctime = pywintypes.Time(creation_time_epoch)
    win32file.SetFileTime(handle, ctime, None, None)
    handle.close()

def count_files(folder):
    """Count total number of files for the progress bar."""
    total = 0
    for _, _, files in os.walk(folder):
        total += len(files)
    return total

def copy_files_with_timestamps(src_folder, dst_folder):
    if not os.path.exists(dst_folder):
        os.makedirs(dst_folder)

    total_files = count_files(src_folder)
    progress = tqdm(total=total_files, desc="Copying files", unit="file")

    for root, _, files in os.walk(src_folder):
        # Construct destination subfolder
        relative_path = os.path.relpath(root, src_folder)
        dst_root = os.path.join(dst_folder, relative_path)

        if not os.path.exists(dst_root):
            os.makedirs(dst_root)

        for file in files:
            src_file = os.path.join(root, file)
            dst_file = os.path.join(dst_root, file)

            # Copy file content and metadata (mtime, atime)
            shutil.copy2(src_file, dst_file)

            # Set creation time manually (Windows only)
            if platform.system() == 'Windows':
                stat = os.stat(src_file)
                set_creation_time(dst_file, stat.st_ctime)

            progress.update(1)

    progress.close()
    print("\nAll files copied with full timestamps preserved.")

# --- Example usage ---
if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python copy_with_timestamps.py <source_folder> <destination_folder>")
    else:
        src = os.path.abspath(sys.argv[1])
        dst = os.path.abspath(sys.argv[2])
        copy_files_with_timestamps(src, dst)
