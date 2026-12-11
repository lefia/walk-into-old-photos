# Third-party notices

Our own code is under the [GNU AGPL-3.0](LICENSE). This file lists what we use from others. No model
weights, datasets or generated videos are stored in this repository; they are downloaded at run time
and keep their own licences. Check each licence yourself before any commercial use.

## Models (downloaded at run time, not redistributed)

| Component | Used in | Licence | Notes |
| --- | --- | --- | --- |
| [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) (`yolov8x-seg.pt`) and its SAM wrapper | M3 | AGPL-3.0 | Imported as a library; this is why the repository is AGPL-3.0 |
| [SAM 2](https://github.com/facebookresearch/sam2) (`sam2_b.pt` via Ultralytics) | M3 | Apache-2.0 | |
| [Depth Pro](https://github.com/apple/ml-depth-pro) (`depth_pro.pt`) | M2, Exp 2 | Apple sample code licence (see the repo's LICENSE) | Default depth model |
| [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) | M2 fallback, Exp 2 | Apache-2.0 | Only the Small model is Apache-2.0; Base/Large are CC BY-NC 4.0 and not used |
| [LaMa](https://github.com/advimman/lama) big-lama, TorchScript export from [simple-lama-inpainting](https://github.com/enesmsahin/simple-lama-inpainting) | M4 | Apache-2.0 | The only generative model in the product pipeline; background only |
| [Stable Video Diffusion img2vid-xt](https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt) | `eval/` only (Exp 1(a) baseline) | Stability AI Community License | Not part of the product; used on public-domain photos for the course experiment |
| [InsightFace](https://github.com/deepinsight/insightface) `buffalo_l` | `eval/` only (face metric) | Code MIT; model weights non-commercial research only | |
| RAFT optical flow ([torchvision](https://github.com/pytorch/vision)) | `eval/` only | BSD-3-Clause | |

## Dataset

- [NYU Depth V2](https://cs.nyu.edu/~fergus/datasets/nyu_depth_v2.html) (Exp 2), downloaded by
  `eval/exp2_aging.py --download`, not redistributed. N. Silberman, D. Hoiem, P. Kohli, R. Fergus,
  "Indoor Segmentation and Support Inference from RGBD Images", ECCV 2012.

## Bundled files

- **Sample photos** in `samples/`: public domain, from Wikimedia Commons. Author, date and source URL for
  each photo are in `samples/<id>/source.json`. Motion masks were drawn by the team.
- **Fonts** in `src/album3d_assets/fonts/`: subsets of [Iansui](https://github.com/ButTaiwan/iansui) and
  Noto Serif TC, both under the SIL Open Font License 1.1 (full texts next to the fonts).

## Main Python libraries

PyTorch (BSD-3-Clause), OpenCV (Apache-2.0), NumPy (BSD-3-Clause), Numba (BSD-2-Clause), Pillow
(MIT-CMU), Hugging Face Transformers and Diffusers (Apache-2.0), imageio-ffmpeg (BSD-2-Clause; FFmpeg
binaries are LGPL/GPL). Exact versions are pinned in `uv.lock`.
