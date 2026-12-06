# anyimage 立绘转 3D 卡片 / 浮雕 Demo

<p align="center">
  <img src="screenshots/01-turntable.jpg" width="32%" alt="立绘转 3D 转台帧 1">
  <img src="screenshots/02-turntable.jpg" width="32%" alt="立绘转 3D 转台帧 2">
  <img src="screenshots/03-turntable.jpg" width="32%" alt="立绘转 3D 转台帧 3">
</p>

把一张 2D 立绘转成 Blender 里的 3D 卡片或浮雕效果，配合自动抠图与深度分层。

## 文件

| 文件 | 用途 |
|---|---|
| `ai_cutout.py` | AI 抠图 / 前景分离 |
| `ai_setup.py` / `ai_setup2.py` | Blender 场景初始化 |
| `build_scene.py` | 场景构建 |
| `ai_relief.py` | 浮雕变换 |
| `*.blend` | Blender 工程（未随仓库包含） |
| `*.log` | 运行日志（未包含） |

## 运行环境

- Blender 4.x
- Python 3.10+
- 可选：GPU

## 说明

- 只保留 Python 脚本和少量结果图；`.blend`、日志不随仓库分发。
- 原项目依赖的 ComfyUI / 模型未包含，请按需自行部署。

## 📥 成片下载

成片已发布到 [Release v1.0.0](https://github.com/che1008611/anyimage-demo/releases/tag/v1.0.0)。
## 许可证

脚本采用 MIT License，见 `LICENSE`。立绘与图片素材版权归原作者。