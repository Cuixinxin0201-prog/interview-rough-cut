#!/usr/bin/env python3
"""Export a confirmed interview cut as a Premiere-compatible xmeml sequence."""
import argparse
import json
import math
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path


def fields(parent, **values):
    for tag, value in values.items():
        ET.SubElement(parent, tag).text = str(value)


def add_rate(node, rate):
    base = round(rate)
    if base not in (24, 25, 30, 50, 60) or rate not in (base, Fraction(base * 1000, 1001)):
        raise ValueError(f"不支持的帧率 {rate}，先生成恒定帧率素材。")
    fields(ET.SubElement(node, "rate"), timebase=base, ntsc="FALSE" if rate == base else "TRUE")


def video_format(parent, rate, width, height):
    sample = ET.SubElement(parent, "samplecharacteristics")
    add_rate(sample, rate)
    fields(sample, width=width, height=height, anamorphic="FALSE",
           pixelaspectratio="square", fielddominance="none")


def audio_format(parent):
    fields(ET.SubElement(parent, "samplecharacteristics"), depth=16, samplerate=48000)


def make_clip(track, index, source, source_frame, position, length, rate, audio):
    clip = ET.SubElement(track, "clipitem", id=f"clip-{'a' if audio else 'v'}-{index}")
    fields(clip, name=source["path"].name, enabled="TRUE", duration=round(source["duration"] * rate))
    add_rate(clip, rate)
    fields(clip, start=position, end=position + length,
           **{"in": source_frame, "out": source_frame + length})
    ET.SubElement(clip, "file", id=source["id"])
    if audio:
        fields(ET.SubElement(clip, "sourcetrack"), mediatype="audio", trackindex=1)
        return clip
    return clip


def define_file(file, source):
    fields(file, name=source["path"].name, pathurl=source["path"].as_uri(),
           duration=round(source["duration"] * source["rate"]))
    add_rate(file, source["rate"])
    timecode = ET.SubElement(file, "timecode")
    add_rate(timecode, source["rate"])
    fields(timecode, frame=0, string="00:00:00:00", displayformat="NDF")
    media = ET.SubElement(file, "media")
    video_format(ET.SubElement(media, "video"), source["rate"], source["width"], source["height"])
    channels = source.get("channels", 0)
    if channels:
        audio = ET.SubElement(media, "audio")
        audio_format(audio)
        fields(audio, channelcount=channels)


def load_sources(config, parent):
    sources = {}
    for index, (key, details) in enumerate(config.items()):
        source = dict(details, id=f"source-{index}", rate=Fraction(str(details["fps"])))
        source["path"] = (parent / source["path"]).resolve(strict=True)
        if not source["path"].is_file():
            raise ValueError(f"素材路径必须是文件：{source['path']}")
        if not math.isfinite(source["duration"]) or source["duration"] <= 0:
            raise ValueError(f"素材时长无效：{key}")
        if min(source["width"], source["height"]) <= 0:
            raise ValueError(f"素材尺寸无效：{key}")
        sources[key] = source
    return sources


def export(data, base):
    rate = Fraction(str(data["fps"]))
    sources = load_sources(data["sources"], base)
    by_id = {source["id"]: source for source in sources.values()}
    primary = sources[data["audio_source"]]
    if primary.get("channels", 0) < 1:
        raise ValueError("主音轨源必须有音频。")
    segments = data["segments"]
    if not segments:
        raise ValueError("剪辑清单为空。")
    width, height = data["width"], data["height"]
    if min(width, height) <= 0:
        raise ValueError("序列尺寸必须大于零。")

    root = ET.Element("xmeml", version="4")
    sequence = ET.SubElement(root, "sequence", id="interview")
    fields(sequence, name=data["name"])
    duration = ET.SubElement(sequence, "duration")
    add_rate(sequence, rate)
    tc = ET.SubElement(sequence, "timecode")
    add_rate(tc, rate)
    fields(tc, frame=0, string="00:00:00:00", displayformat="NDF")
    media = ET.SubElement(sequence, "media")
    video = ET.SubElement(media, "video")
    video_format(ET.SubElement(video, "format"), rate, width, height)
    tracks = {cam: ET.SubElement(video, "track") for cam in sources}
    audio = ET.SubElement(media, "audio")
    fields(audio, numOutputChannels=2)
    audio_format(ET.SubElement(audio, "format"))
    audio_track = ET.SubElement(audio, "track")

    position = 0
    for index, segment in enumerate(segments):
        camera = segment["camera"]
        source = sources[camera]
        start, end, picture = (segment[key] for key in ("start", "end", "video_start"))
        if not all(math.isfinite(value) for value in (start, end, picture)):
            raise ValueError(f"第 {index + 1} 段含无效时间。")
        source_frame, audio_frame = round(picture * rate), round(start * rate)
        length = round(end * rate) - audio_frame
        if length < 1 or min(picture, start) < 0:
            raise ValueError(f"第 {index + 1} 段起止时间无效。")
        if audio_frame + length > round(primary["duration"] * rate) or source_frame + length > round(source["duration"] * rate):
            raise ValueError(f"第 {index + 1} 段超出原片时长。")
        clip = make_clip(tracks[camera], index, source, source_frame, position, length, rate, False)
        scale = min(width / source["width"], height / source["height"]) * 100
        if scale != 100:
            effect = ET.SubElement(ET.SubElement(clip, "filter"), "effect")
            fields(effect, name="Basic Motion", effectid="basic", effectcategory="motion",
                   effecttype="motion", mediatype="video")
            fields(ET.SubElement(effect, "parameter"), parameterid="scale", name="Scale",
                   valuemin=0, valuemax=1000, value=f"{scale:.6f}")
        make_clip(audio_track, index, primary, audio_frame, position, length, rate, True)
        position += length

    duration.text = str(position)
    for track in (*tracks.values(), audio_track):
        fields(track, enabled="TRUE", locked="FALSE")
    defined = set()
    for file in root.iter("file"):
        key = file.attrib["id"]
        if key not in defined:
            define_file(file, by_id[key])
            defined.add(key)
    return root, position, rate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    try:
        root, duration, rate = export(data, args.manifest.resolve().parent)
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.error(str(exc))
    ET.indent(root)
    with args.output.open("xb") as stream:
        stream.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n')
        stream.write(ET.tostring(root, encoding="utf-8"))
    print(f"{len(data['segments'])} 段，{float(duration / rate):.3f} 秒：{args.output}")


if __name__ == "__main__":
    main()
