# OTIO to XML Converter

Converts OpenTimelineIO (.otio) files to Final Cut Pro XML format for Premiere Pro.

## Setup

1. Create and activate virtual environment:
```bash
python3 -m venv otio_converter_env
source otio_converter_env/bin/activate
```

2. Install requirements:
```bash
pip install -r requirements.txt
```

## Usage

### Easy Method (using wrapper script)
```bash
# Navigate to folder containing OTIO files and run:
/path/to/otio_to_xml/convert.sh
```

### Advanced Method (direct Python)
```bash
cd "path/to/otio_to_xml"
source otio_converter_env/bin/activate

# Auto-detect and convert all OTIO files in current directory (generates both HD and 4K)
python3 otio_to_xml_converter.py

# Convert specific OTIO file (generates both HD and 4K)
python3 otio_to_xml_converter.py input.otio

# With custom frame rate
python3 otio_to_xml_converter.py --fps 25

# Generate only HD version (auto-detect)
python3 otio_to_xml_converter.py --single-resolution hd

# Generate only 4K version for specific file
python3 otio_to_xml_converter.py input.otio --single-resolution 4k
```

## Output Files

By default, the converter creates both versions in the same directory as the input:
- `filename_hd.xml` - 1920x1080 version
- `filename_4k.xml` - 3840x2160 version

## Options

- `--fps`: Target frame rate (default: 24)
- `--single-resolution`: Generate only one resolution instead of both
  - `hd`: 1920x1080 only
  - `4k`: 3840x2160 only

## Features

- Converts OTIO timelines to Final Cut Pro XML format
- Preserves clip timing and media references
- Supports multiple video/audio tracks
- Proper timecode handling with media offset calculation
- Configurable output resolution and frame rate
- Clean project structure (one sequence, one media file per source)