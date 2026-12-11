# Premiere 时间线清单

测量素材后写入 UTF-8 JSON。下例的路径和时间是示例值。

```json
{
  "name": "双机位采访粗剪",
  "fps": "30000/1001",
  "width": 1920,
  "height": 1080,
  "audio_source": "A",
  "sources": {
    "A": {"path": "素材/医生.mp4", "fps": "30000/1001", "width": 3840, "height": 2160, "duration": 120, "channels": 2},
    "B": {"path": "素材/主持.mp4", "fps": "60000/1001", "width": 1920, "height": 1080, "duration": 120, "channels": 2}
  },
  "segments": [
    {"camera": "B", "start": 10, "end": 16, "video_start": 11.63},
    {"camera": "A", "start": 16, "end": 39, "video_start": 16}
  ]
}
```

运行 `python3 scripts/premiere_xml.py 清单.json 粗剪.xml`。要求 Python 3.9+，不依赖联网。路径可为绝对路径，或相对于清单的路径。将真实帧率写成分数，例如 29.97 fps 对应 `30000/1001`。仅限实测恒定帧率、正常横竖像素方向的素材，手机可变帧率素材先做恒定帧率副本并重新对齐。

`start/end` 均是主音轨原片秒数，`video_start` 为所选机位的原片秒数。每段持续时间相同，按序拼成一条无空洞的粗剪时间线。各机位的视频轨只放该机位被选中的镜头。声音走主音轨文件的第一个音频轨。同步原片时间线另行制作。多轨音频、独立的音频源、原生多机位容器、复杂效果、其他 NLE 的导入均需另行实测。

Premiere 导入后检查 29.97/59.94 素材的入点、画面大小、声道路由和切点，并另存为 `.prproj`。XML 中的剪辑入点按序列帧率写，源文件仍声明自身帧率。素材路径在其他电脑上可能需要重新链接。
