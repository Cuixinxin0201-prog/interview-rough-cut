# 选镜数据格式

`python scripts/check_camera_plan.py plan.json`

- `cameras` 按机位存 `wide`、`duration` 和 `verified`。`verified` 每条含主声 `start`、`end` 和画面 `offset`，只填已核准的同期区间。
- `speaker_cameras` 只填已核准的人物与单人机位映射。
- `keep` 是按成片顺序排好的主声保留区间，逐条含 `start`、`end`。
- `shots` 每条含主声 `start`、`end`、`camera`、`video_start`、`speaker`。不明说话人填 `null`。反应镜头另填 `reaction_checked: true`，仅用于已看片确认的真实反应。

程序检查计划与证据的一致性。从哪里切、反应是否合适、是否真正同步，仍须对照素材确认。
