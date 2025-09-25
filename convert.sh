#!/bin/bash
# Simple wrapper script for the OTIO converter

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Activate virtual environment and run converter
source "$SCRIPT_DIR/otio_converter_env/bin/activate"
python3 "$SCRIPT_DIR/otio_to_xml_converter.py" "$@"