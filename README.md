# RAW to JPEG/PNG Converter

A lightweight, stand-alone graphical user interface (GUI) tool to batch convert RAW image files to JPEG or PNG formats. Built with Python, Tkinter, and `rawpy`.

## Features
* **Batch Conversion:** Select individual files or entire folders for processing.
* **Format & Quality Control:** Export to JPEG (with adjustable quality) or PNG.
* **Auto-Adjustments:** Options to apply camera white balance and automatic brightness adjustments.
* **Resolution Scaling:** Optionally resize the longest edge of the images while maintaining the aspect ratio.
* **Cross-Platform Interface:** Clean, dark-themed UI built with Tkinter.
* *(Experimental)* **Drag & Drop:** Support for drag and drop (depends on system Tcl/Tk version compatibility).

## Supported RAW Formats
`.cr2`, `.cr3` (Canon), `.nef`, `.nrw` (Nikon), `.arw` (Sony), `.dng` (Adobe), `.orf` (Olympus), `.rw2` (Panasonic), `.raf` (Fujifilm), `.pef` (Pentax), `.srw` (Samsung), `.x3f` (Sigma), `.3fr` (Hasselblad), `.mrw` (Minolta), `.mef` (Mamiya), `.rwl` (Leica).

## Installation & Usage

### Option A: Running from Source
If you want to run the script directly via Python, ensure you have Python 3 installed.

1. Clone this repository:
   ```bash
   git clone https://github.com/RuefKevin/raw-converter.git
   cd raw-converter

2. Install the required dependencies:
   pip install -r requirements.txt

3. Run the application
   python main.py

### Option B: Building a Stand-alone Executable
You can compile the application into a single executable file using PyInstaller, 
so it runs without requiring a Python installation on the target machine.

   pip install pyinstaller
   pyinstaller --noconsole --onefile main.py

The compiled executable will be located in the dist/ directory.