#!/usr/bin/env python3
"""Validate a proposed camera plan against already checked evidence."""

import argparse
import json
import math
from pathlib import Path


TOLERANCE = 0.002


def seconds(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("时码须为有限数字")
    return value


def camera_issue(shot, camera, known_camera):
    start, end = seconds(shot["start"]), seconds(shot["end"])
    if not 0 <= start < end:
        raise ValueError("主声区间无效")
    if camera is None:
        return "机位不存在"
    if camera.get("wide") is not True and (
        known_camera is None
        or (known_camera != shot["camera"] and shot.get("reaction_checked") is not True)
    ):
        return "说话人未核准且画面非全景" if known_camera is None else "画面与发言人映射不符"
    inpoint = seconds(shot["video_start"])
    duration = seconds(camera["duration"])
    if inpoint < 0 or inpoint + end - start > duration + TOLERANCE:
        return "画面超出源素材"
    window_offsets = [
        seconds(span["offset"])
        for span in camera.get("verified", [])
        if seconds(span["start"]) < end and seconds(span["end"]) > start
    ]
    if not window_offsets or max(window_offsets) - min(window_offsets) > TOLERANCE:
        return "同期无证据或偏移冲突"
    for span in camera["verified"]:
        if (
            seconds(span["start"]) <= start
            and end <= seconds(span["end"])
            and abs(start + seconds(span["offset"]) - inpoint) <= TOLERANCE
        ):
            return None
    return "同期区间不足或画面入点与核准偏移不符"


def inspect(plan):
    issues = []
    shots = iter(plan["shots"])
    shot = next(shots, None)
    for kept in plan["keep"]:
        cursor, end = seconds(kept["start"]), seconds(kept["end"])
        if not 0 <= cursor < end:
            raise ValueError("保留区间无效")
        while cursor < end - TOLERANCE:
            if (
                shot is None
                or abs(seconds(shot["start"]) - cursor) > TOLERANCE
                or not cursor < seconds(shot["end"]) <= end + TOLERANCE
            ):
                return [{"start": cursor, "end": end, "reason": "镜头漏段、重叠或超出保留区间"}]
            cursor = seconds(shot["end"])
            shot = next(shots, None)
    if shot is not None or not plan["keep"]:
        return [{"reason": "存在保留区间之外的镜头，或没有有效保留区间"}]
    for shot in plan["shots"]:
        camera = plan["cameras"].get(shot["camera"])
        speaker = shot.get("speaker")
        known_camera = plan["speaker_cameras"].get(str(speaker)) if speaker is not None else None
        issue = camera_issue(shot, camera, known_camera)
        if issue:
            issues.append({"start": shot["start"], "end": shot["end"], "camera": shot["camera"], "reason": issue})
    return issues


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        pending = inspect(json.loads(args.plan.read_text(encoding="utf-8")))
    except (OSError, KeyError, TypeError, ValueError) as error:
        pending = [{"reason": str(error)}]
    print(json.dumps({"ok": not pending, "pending": pending}, ensure_ascii=False, indent=2))
    return 2 if pending else 0


if __name__ == "__main__":
    raise SystemExit(main())
