# PDF Compressor with Ghostscript and PySimpleGUI

## Features

- **PDF Compression**: Uses Ghostscript to reduce PDF file size while preserving quality according to your selected level.
- **Graphical Interface**: Easy to use, with file selection and compression options.
- **Quality Presets**: Supports different quality levels such as `screen`, `ebook`, `printer`, `prepress`, and `default`.
- **Automatic Ghostscript Detection**: Automatically locates the Ghostscript executable on your system.

## Requirements

- Python 3.10+
- [Ghostscript](https://www.ghostscript.com/) installed and available on your system
- [uv](https://docs.astral.sh/uv/) installed

## Installation

Clone the repository and install dependencies with uv:

```bash
git clone https://github.com/luizelias8/comprimir-pdf.git
cd comprimir-pdf
uv sync
```

## Usage

Run the main script with uv:

```bash
uv run comprimir_pdf.py
```

## Contributing

Contributions are welcome.

## Author

- [Luis Felipe Araujo](https://github.com/lfaoliveira)
