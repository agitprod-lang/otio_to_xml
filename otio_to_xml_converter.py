#!/usr/bin/env python3
"""
OTIO to XML Converter
Converts OpenTimelineIO (.otio) files to Final Cut Pro XML format for Premiere Pro
"""

import sys
import os
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
from xml.dom import minidom
import opentimelineio as otio
from urllib.parse import quote


def rational_time_to_frames(rational_time, target_fps=24):
    """Convert OTIO RationalTime to frames at target fps"""
    if rational_time is None:
        return 0

    # Convert to seconds first
    seconds = rational_time.value / rational_time.rate
    # Convert to frames at target fps
    return int(seconds * target_fps)


def seconds_to_timecode(seconds, fps=24):
    """Convert seconds to timecode string (HH:MM:SS:FF)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    frames = int((seconds % 1) * fps)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}:{frames:02d}"


def timecode_to_frames(timecode_str, fps=25):
    """Convert timecode string (HH:MM:SS:FF) to frame count"""
    parts = timecode_str.split(':')
    if len(parts) != 4:
        return 0

    hours, minutes, seconds, frames = map(int, parts)
    total_frames = (hours * 3600 + minutes * 60 + seconds) * fps + frames
    return total_frames


def create_xml_root():
    """Create the root XML structure"""
    root = ET.Element('xmeml', version='5')
    return root


def create_format_element(target_fps=24, resolution="hd"):
    """Create format element with sequence characteristics"""
    format_elem = ET.Element('format')

    samplechar_elem = ET.SubElement(format_elem, 'samplecharacteristics')

    # Set resolution based on parameter
    if resolution == "4k":
        width, height = 3840, 2160
    elif resolution == "hd":
        width, height = 1920, 1080
    else:
        width, height = 1920, 1080  # Default to HD

    width_elem = ET.SubElement(samplechar_elem, 'width')
    width_elem.text = str(width)
    height_elem = ET.SubElement(samplechar_elem, 'height')
    height_elem.text = str(height)

    # Pixel aspect ratio
    pixelaspect_elem = ET.SubElement(samplechar_elem, 'pixelaspectratio')
    pixelaspect_elem.text = 'square'

    # Frame rate
    rate_elem = ET.SubElement(samplechar_elem, 'rate')
    timebase_elem = ET.SubElement(rate_elem, 'timebase')
    timebase_elem.text = str(target_fps)
    ntsc_elem = ET.SubElement(rate_elem, 'ntsc')
    ntsc_elem.text = 'FALSE'

    # Codec information
    codec_elem = ET.SubElement(samplechar_elem, 'codec')
    appdata_elem = ET.SubElement(codec_elem, 'appspecificdata')
    appname_elem = ET.SubElement(appdata_elem, 'appname')
    appname_elem.text = 'Final Cut Pro'
    appmanuf_elem = ET.SubElement(appdata_elem, 'appmanufacturer')
    appmanuf_elem.text = 'Apple Inc.'
    data_elem = ET.SubElement(appdata_elem, 'data')
    qtcodec_elem = ET.SubElement(data_elem, 'qtcodec')

    return format_elem


def create_sequence_element(timeline, target_fps=24):
    """Create the main sequence element from OTIO timeline"""
    sequence = ET.Element('sequence')

    # Sequence name
    name_elem = ET.SubElement(sequence, 'name')
    name_elem.text = timeline.name or "Converted Timeline"

    # Calculate total duration
    total_duration = 0
    if timeline.tracks and len(timeline.tracks) > 0:
        for track in timeline.tracks:
            if hasattr(track, 'duration') and track.duration():
                duration_frames = rational_time_to_frames(track.duration(), target_fps)
                total_duration = max(total_duration, duration_frames)

    duration_elem = ET.SubElement(sequence, 'duration')
    duration_elem.text = str(total_duration)

    # Frame rate
    rate_elem = ET.SubElement(sequence, 'rate')
    timebase_elem = ET.SubElement(rate_elem, 'timebase')
    timebase_elem.text = str(target_fps)
    ntsc_elem = ET.SubElement(rate_elem, 'ntsc')
    ntsc_elem.text = 'FALSE'

    # In/Out points
    in_elem = ET.SubElement(sequence, 'in')
    in_elem.text = '-1'
    out_elem = ET.SubElement(sequence, 'out')
    out_elem.text = '-1'

    # Timecode
    timecode_elem = ET.SubElement(sequence, 'timecode')
    string_elem = ET.SubElement(timecode_elem, 'string')
    string_elem.text = '01:00:00:00'
    frame_elem = ET.SubElement(timecode_elem, 'frame')
    frame_elem.text = str(target_fps * 3600)  # 1 hour offset
    displayformat_elem = ET.SubElement(timecode_elem, 'displayformat')
    displayformat_elem.text = 'NDF'

    # Timecode rate
    tc_rate_elem = ET.SubElement(timecode_elem, 'rate')
    tc_timebase_elem = ET.SubElement(tc_rate_elem, 'timebase')
    tc_timebase_elem.text = str(target_fps)
    tc_ntsc_elem = ET.SubElement(tc_rate_elem, 'ntsc')
    tc_ntsc_elem.text = 'FALSE'

    return sequence


def create_media_element(timeline, target_fps=24, resolution="hd"):
    """Create media element with video and audio tracks"""
    media_elem = ET.Element('media')

    # Video tracks
    video_tracks = [track for track in timeline.tracks if track.kind == otio.schema.TrackKind.Video]
    if video_tracks:
        video_elem = ET.SubElement(media_elem, 'video')

        for track_index, track in enumerate(video_tracks):
            track_elem = ET.SubElement(video_elem, 'track')

            current_time = 0
            clip_id_counter = 0

            for item in track:
                if isinstance(item, otio.schema.Clip):
                    clip_elem = create_clip_element(item, current_time, target_fps, clip_id_counter, False, "00:00:00:00")
                    track_elem.append(clip_elem)

                    # Update timing
                    if item.source_range:
                        duration_frames = rational_time_to_frames(item.source_range.duration, target_fps)
                        current_time += duration_frames

                    clip_id_counter += 1
                elif isinstance(item, otio.schema.Gap):
                    # Handle gaps if needed
                    if item.source_range:
                        gap_duration = rational_time_to_frames(item.source_range.duration, target_fps)
                        current_time += gap_duration

        # Add format section for video tracks
        format_elem = create_format_element(target_fps, resolution)
        video_elem.append(format_elem)

    # Audio tracks
    audio_tracks = [track for track in timeline.tracks if track.kind == otio.schema.TrackKind.Audio]
    if audio_tracks:
        audio_elem = ET.SubElement(media_elem, 'audio')

        for track_index, track in enumerate(audio_tracks):
            track_elem = ET.SubElement(audio_elem, 'track')

            current_time = 0
            clip_id_counter = 0

            for item in track:
                if isinstance(item, otio.schema.Clip):
                    clip_elem = create_clip_element(item, current_time, target_fps, clip_id_counter, True, "00:00:00:00")
                    track_elem.append(clip_elem)

                    if item.source_range:
                        duration_frames = rational_time_to_frames(item.source_range.duration, target_fps)
                        current_time += duration_frames

                    clip_id_counter += 1
                elif isinstance(item, otio.schema.Gap):
                    if item.source_range:
                        gap_duration = rational_time_to_frames(item.source_range.duration, target_fps)
                        current_time += gap_duration

    return media_elem


def create_clip_element(clip, start_time, target_fps=24, clip_id=0, is_audio=False, media_start_tc="00:00:00:00"):
    """Create a clipitem element from OTIO clip"""
    # Get media reference
    media_ref = clip.media_reference
    if not media_ref or not hasattr(media_ref, 'target_url'):
        media_ref = None

    # Use the source file name, not the clip name
    if media_ref and hasattr(media_ref, 'target_url') and media_ref.target_url:
        source_filename = os.path.basename(media_ref.target_url)
    else:
        source_filename = f"Clip_{clip_id}"

    clipitem = ET.Element('clipitem', id=f"{source_filename} {clip_id}")

    # Clip name should be the source file name, not the OTIO clip name
    name_elem = ET.SubElement(clipitem, 'name')
    name_elem.text = source_filename

    # Duration
    if clip.source_range:
        duration_frames = rational_time_to_frames(clip.source_range.duration, target_fps)
    else:
        duration_frames = 100  # Default duration

    duration_elem = ET.SubElement(clipitem, 'duration')
    duration_elem.text = str(duration_frames)

    # Rate
    rate_elem = ET.SubElement(clipitem, 'rate')
    timebase_elem = ET.SubElement(rate_elem, 'timebase')
    timebase_elem.text = str(target_fps)
    ntsc_elem = ET.SubElement(rate_elem, 'ntsc')
    ntsc_elem.text = 'FALSE'

    # Start and end times
    start_elem = ET.SubElement(clipitem, 'start')
    start_elem.text = str(start_time)
    end_elem = ET.SubElement(clipitem, 'end')
    end_elem.text = str(start_time + duration_frames)

    # Enabled
    enabled_elem = ET.SubElement(clipitem, 'enabled')
    enabled_elem.text = 'TRUE'

    # Calculate correct in/out points based on media's starting timecode
    if clip.source_range:
        # Get source frame rate from the clip
        source_fps = clip.source_range.start_time.rate

        # Convert media starting timecode to frames at source rate
        media_start_frames = timecode_to_frames(media_start_tc, source_fps)

        # OTIO start time in source frames
        otio_start_frames = clip.source_range.start_time.value

        # Calculate offset from media start
        offset_frames_source = otio_start_frames - media_start_frames

        # Convert offset to target frame rate
        offset_frames_target = int(offset_frames_source * target_fps / source_fps)

        in_frames = offset_frames_target
        out_frames = in_frames + duration_frames
    else:
        in_frames = 0
        out_frames = duration_frames

    in_elem = ET.SubElement(clipitem, 'in')
    in_elem.text = str(in_frames)
    out_elem = ET.SubElement(clipitem, 'out')
    out_elem.text = str(out_frames)

    # File reference
    if media_ref and hasattr(media_ref, 'target_url'):
        file_elem = create_file_element(media_ref, target_fps, clip_id, is_audio)
        clipitem.append(file_elem)

    # Composite mode (for video)
    if not is_audio:
        compositemode_elem = ET.SubElement(clipitem, 'compositemode')
        compositemode_elem.text = 'normal'

        # Add basic motion filter
        add_basic_motion_filter(clipitem, duration_frames)

    return clipitem


def create_file_element(media_ref, target_fps=24, file_id=0, is_audio=False):
    """Create file element from media reference"""
    file_name = os.path.basename(media_ref.target_url) if media_ref.target_url else "unknown"
    # Use a consistent file ID based on the actual filename, not clip sequence
    file_elem = ET.Element('file', id=f"{file_name} 2")

    # Duration (use available range if present)
    if hasattr(media_ref, 'available_range') and media_ref.available_range:
        file_duration = rational_time_to_frames(media_ref.available_range.duration, target_fps)
    else:
        file_duration = 25000  # Default large duration

    duration_elem = ET.SubElement(file_elem, 'duration')
    duration_elem.text = str(file_duration)

    # Rate
    rate_elem = ET.SubElement(file_elem, 'rate')
    timebase_elem = ET.SubElement(rate_elem, 'timebase')
    # Try to get original rate, fallback to target
    original_fps = target_fps
    if hasattr(media_ref, 'available_range') and media_ref.available_range:
        original_fps = media_ref.available_range.duration.rate
    timebase_elem.text = str(int(original_fps))
    ntsc_elem = ET.SubElement(rate_elem, 'ntsc')
    ntsc_elem.text = 'FALSE'

    # Name
    name_elem = ET.SubElement(file_elem, 'name')
    name_elem.text = file_name

    # Path URL
    pathurl_elem = ET.SubElement(file_elem, 'pathurl')
    if media_ref.target_url:
        # Convert file path to URL format
        if media_ref.target_url.startswith('/'):
            # Absolute path
            pathurl_elem.text = f"file://{quote(media_ref.target_url)}"
        else:
            # Relative path, make it absolute
            abs_path = os.path.abspath(media_ref.target_url)
            pathurl_elem.text = f"file://{quote(abs_path)}"
    else:
        pathurl_elem.text = f"file:///unknown/{file_name}"

    # Timecode (default starting timecode)
    timecode_elem = ET.SubElement(file_elem, 'timecode')
    string_elem = ET.SubElement(timecode_elem, 'string')
    string_elem.text = '00:00:00:00'  # Default starting timecode
    displayformat_elem = ET.SubElement(timecode_elem, 'displayformat')
    displayformat_elem.text = 'NDF'
    tc_rate_elem = ET.SubElement(timecode_elem, 'rate')
    tc_timebase_elem = ET.SubElement(tc_rate_elem, 'timebase')
    tc_timebase_elem.text = str(int(original_fps))
    tc_ntsc_elem = ET.SubElement(tc_rate_elem, 'ntsc')
    tc_ntsc_elem.text = 'FALSE'

    # Media characteristics
    media_elem = ET.SubElement(file_elem, 'media')

    if not is_audio:
        # Video characteristics
        video_elem = ET.SubElement(media_elem, 'video')
        video_duration_elem = ET.SubElement(video_elem, 'duration')
        video_duration_elem.text = str(file_duration)

        samplechar_elem = ET.SubElement(video_elem, 'samplecharacteristics')
        width_elem = ET.SubElement(samplechar_elem, 'width')
        width_elem.text = '1920'
        height_elem = ET.SubElement(samplechar_elem, 'height')
        height_elem.text = '1080'

    # Audio characteristics (always include audio)
    audio_elem = ET.SubElement(media_elem, 'audio')
    channelcount_elem = ET.SubElement(audio_elem, 'channelcount')
    channelcount_elem.text = '2'

    return file_elem


def add_basic_motion_filter(clipitem, duration):
    """Add basic motion filter to video clip"""
    filter_elem = ET.SubElement(clipitem, 'filter')
    enabled_elem = ET.SubElement(filter_elem, 'enabled')
    enabled_elem.text = 'TRUE'
    start_elem = ET.SubElement(filter_elem, 'start')
    start_elem.text = '0'
    end_elem = ET.SubElement(filter_elem, 'end')
    end_elem.text = str(duration)

    effect_elem = ET.SubElement(filter_elem, 'effect')
    name_elem = ET.SubElement(effect_elem, 'name')
    name_elem.text = 'Basic Motion'
    effectid_elem = ET.SubElement(effect_elem, 'effectid')
    effectid_elem.text = 'basic'
    effecttype_elem = ET.SubElement(effect_elem, 'effecttype')
    effecttype_elem.text = 'motion'
    mediatype_elem = ET.SubElement(effect_elem, 'mediatype')
    mediatype_elem.text = 'video'
    effectcat_elem = ET.SubElement(effect_elem, 'effectcategory')
    effectcat_elem.text = 'motion'

    # Scale parameter
    param_elem = ET.SubElement(effect_elem, 'parameter')
    name_elem = ET.SubElement(param_elem, 'name')
    name_elem.text = 'Scale'
    paramid_elem = ET.SubElement(param_elem, 'parameterid')
    paramid_elem.text = 'scale'
    value_elem = ET.SubElement(param_elem, 'value')
    value_elem.text = '100'


def convert_otio_to_xml(otio_path, xml_path, target_fps=24, resolution="hd"):
    """Main conversion function"""
    try:
        # Load OTIO file
        timeline = otio.adapters.read_from_file(otio_path)

        if not isinstance(timeline, otio.schema.Timeline):
            raise ValueError("Input file is not a valid OTIO Timeline")

        # Create XML structure
        root = create_xml_root()
        sequence = create_sequence_element(timeline, target_fps)
        media = create_media_element(timeline, target_fps, resolution)

        sequence.append(media)
        root.append(sequence)

        # Create XML declaration and DOCTYPE
        xml_str = ET.tostring(root, encoding='unicode')

        # Parse with minidom for pretty printing
        dom = minidom.parseString(xml_str)

        # Create the final XML with proper DOCTYPE
        xml_declaration = '<?xml version="1.0" encoding="UTF-8"?>\n'
        doctype = '<!DOCTYPE xmeml>\n'

        # Get pretty printed XML without the default declaration
        pretty_xml = dom.documentElement.toprettyxml(indent='    ')

        # Combine everything
        final_xml = xml_declaration + doctype + pretty_xml

        # Write to file
        with open(xml_path, 'w', encoding='utf-8') as f:
            f.write(final_xml)

        print(f"Successfully converted {otio_path} to {xml_path}")
        return True

    except Exception as e:
        print(f"Error converting file: {str(e)}")
        return False


def find_otio_files(directory=None):
    """Find all OTIO files in the specified directory (or current directory if None)"""
    if directory is None:
        directory = Path.cwd()
    else:
        directory = Path(directory)

    otio_files = list(directory.glob("*.otio"))
    return otio_files


def main():
    parser = argparse.ArgumentParser(description='Convert OTIO files to Final Cut Pro XML format - generates both HD and 4K versions')
    parser.add_argument('input', nargs='?', help='Input OTIO file path (if not specified, searches current directory)')
    parser.add_argument('--fps', type=int, default=24, help='Target frame rate (default: 24)')
    parser.add_argument('--single-resolution', choices=['hd', '4k'],
                        help='Generate only single resolution instead of both (hd=1920x1080, 4k=3840x2160)')

    args = parser.parse_args()

    # Handle input file or auto-detection
    if args.input:
        # Specific input file provided
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"Error: Input file '{args.input}' does not exist")
            sys.exit(1)

        if not input_path.suffix.lower() == '.otio':
            print(f"Warning: Input file does not have .otio extension")

        otio_files = [input_path]
    else:
        # Auto-detect OTIO files in current directory
        otio_files = find_otio_files()

        if not otio_files:
            print("Error: No OTIO files found in current directory")
            print("Usage: python3 otio_to_xml_converter.py [input.otio]")
            sys.exit(1)
        elif len(otio_files) == 1:
            print(f"Found OTIO file: {otio_files[0]}")
        else:
            print(f"Found {len(otio_files)} OTIO files:")
            for f in otio_files:
                print(f"  - {f}")

    # Process each OTIO file
    all_success = True
    for input_path in otio_files:
        print(f"\nProcessing: {input_path}")

        # Generate output file paths in the same directory as input
        input_dir = input_path.parent
        base_name = input_path.stem  # filename without extension

        if args.single_resolution:
            # Single resolution output
            output_path = input_dir / f"{base_name}_{args.single_resolution}.xml"
            success = convert_otio_to_xml(str(input_path), str(output_path), args.fps, args.single_resolution)
            if not success:
                all_success = False
        else:
            # Generate both HD and 4K versions
            hd_output = input_dir / f"{base_name}_hd.xml"
            k4_output = input_dir / f"{base_name}_4k.xml"

            print(f"Generating both HD and 4K versions:")
            print(f"  HD: {hd_output}")
            print(f"  4K: {k4_output}")

            # Convert to HD
            hd_success = convert_otio_to_xml(str(input_path), str(hd_output), args.fps, "hd")

            # Convert to 4K
            k4_success = convert_otio_to_xml(str(input_path), str(k4_output), args.fps, "4k")

            if hd_success and k4_success:
                print("Both conversions completed successfully!")
            else:
                print("One or more conversions failed")
                all_success = False

    sys.exit(0 if all_success else 1)


if __name__ == '__main__':
    main()