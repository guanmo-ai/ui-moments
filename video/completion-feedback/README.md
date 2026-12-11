# 完成反馈 · 12 个 UI（推特短片）

`render.py` 用 Pillow 逐帧绘制 12 个"完成"时刻（暗底发光风格，对齐站点的颜色令牌），再用 ffmpeg 编码为 1080×1350、30fps、12 秒的 MP4。

```sh
python3 video/completion-feedback/render.py out.mp4        # 整片
python3 video/completion-feedback/render.py f.png --png 1.9 # 单帧预览
```

依赖：Python 3 + Pillow、ffmpeg、文泉驿正黑字体（`FONT` 常量可改）。
