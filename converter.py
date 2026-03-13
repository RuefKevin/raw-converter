"""
converter.py - Core logic for RAW image conversion.
Handles the decoding of RAW files and exporting them to JPEG or PNG.

External dependencies: rawpy, Pillow, numpy
"""

from pathlib import Path
from typing import Optional
import rawpy
from PIL import Image

# All supported RAW formats (lowercase extensions)
SUPPORTED_EXTENSIONS = {
    ".cr2", ".cr3",   # Canon
    ".nef", ".nrw",   # Nikon
    ".arw",           # Sony
    ".dng",           # Adobe (Universal)
    ".orf",           # Olympus
    ".rw2",           # Panasonic
    ".raf",           # Fujifilm
    ".pef",           # Pentax
    ".srw",           # Samsung
    ".x3f",           # Sigma
    ".3fr",           # Hasselblad
    ".mrw",           # Minolta
    ".mef",           # Mamiya
    ".rwl",           # Leica
}

def convert_file(
    input_path: Path,
    output_dir: Optional[Path] = None,
    output_format: str = "jpeg",    # "jpeg" or "png"
    quality: int = 90,              # JPEG quality (1-100)
    resize: Optional[int] = None,   # Resize longest edge to N pixels
    overwrite: bool = False,        # Overwrite existing files
    use_camera_wb: bool = True,     # Use camera white balance
    auto_bright: bool = True,       # Auto brightness adjustment
    half_size: bool = False,        # Output at half resolution (faster)
    color_space: str = "srgb",
) -> dict:
    """
    Converts a single RAW file.

    Returns a dictionary containing:
      - success (bool): True if successful.
      - output (Path): The path to the saved file.
      - error (str): Error message if success is False.
    """
    # --- Determine output path ---
    ext = ".jpg" if output_format == "jpeg" else ".png"
    out_dir = output_dir if output_dir else input_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = out_dir / (input_path.stem + ext)

    # --- Check if file already exists ---
    if output_path.exists() and not overwrite:
        print(f"  SKIP  {input_path.name} -> File already exists")
        return {"success": False, "output": output_path, "error": "already exists"}

    # --- Read and decode RAW ---
    try:
        print(f"  ->  {input_path.name} ... ", end="", flush=True)

        with rawpy.imread(str(input_path)) as raw:
            color_map = {
                "srgb":     rawpy.ColorSpace.sRGB,        # type: ignore
                "adobe":    rawpy.ColorSpace.Adobe,       # type: ignore
                "wide":     rawpy.ColorSpace.Wide,        # type: ignore
                "prophoto": rawpy.ColorSpace.ProPhoto,    # type: ignore
            }
            rgb_array = raw.postprocess(
                use_camera_wb=use_camera_wb,
                no_auto_bright=not auto_bright,
                output_bps=8,
                half_size=half_size,
                output_color=color_map.get(color_space, rawpy.ColorSpace.sRGB),  # type: ignore
            )

        img = Image.fromarray(rgb_array)

        # --- Optional resizing ---
        if resize:
            img = _resize_longest_edge(img, resize)

        # --- Save image ---
        save_kwargs = {}
        if output_format == "jpeg":
            img = img.convert("RGB") # Ensure no alpha channel for JPEG
            save_kwargs["quality"] = quality
            save_kwargs["optimize"] = True

        img.save(str(output_path), format=output_format.upper(), **save_kwargs)

        size_kb = output_path.stat().st_size / 1024
        print(f"OK  ({img.width}x{img.height}px, {size_kb:.0f} KB)")

        return {"success": True, "output": output_path, "error": None}

    except (OSError, ValueError, RuntimeError, rawpy.LibRawError) as e: # pylint: disable=no-member # type: ignore
        print(f"ERR  {e}")
        return {"success": False, "output": output_path, "error": str(e)}
    except Exception as e: # pylint: disable=broad-exception-caught
        print(f"ERR  Unexpected error: {e}")
        return {"success": False, "output": output_path, "error": f"Unexpected error: {e}"}

def find_raw_files(directory: Path, recursive: bool = False) -> list[Path]:
    """
    Finds all RAW files in a given directory.
    If recursive=True, searches all subdirectories (rglob).
    """
    pattern = "**/*" if recursive else "*"
    all_files = directory.glob(pattern)

    return sorted(
        f for f in all_files
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    )

def _resize_longest_edge(img: Image.Image, max_px: int) -> Image.Image:
    """
    Resizes an image so that its longest edge is max_px pixels.
    Maintains the aspect ratio.
    """
    w, h = img.size

    if max(w, h) <= max_px:
        return img

    if w >= h:
        new_w = max_px
        new_h = round(h * max_px / w)
    else:
        new_h = max_px
        new_w = round(w * max_px / h)

    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)
