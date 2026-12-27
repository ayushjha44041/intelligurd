# Licence register

Updated 2026-12-26. An engineering record, not legal advice: get the licences reviewed before
any commercial release. Code, weights and data are listed separately.

## AI components

| Item | Kind | Licence | Source | Status |
|---|---|---|---|---|
| torch 2.15.0 | code | Apache-2.0 plus BSD, MIT and similar | https://pypi.org/project/torch/2.15.0/ | permissive |
| torchvision 0.29.2 | code | BSD | https://pypi.org/project/torchvision/0.29.2/ | permissive; pretrained weights not used |
| NVIDIA CUDA libraries, installed with torch | binary | NVIDIA CUDA EULA (proprietary) | https://docs.nvidia.com/cuda/pdf/EULA.pdf | **needs owner approval** |
| RF-DETR `rfdetr` package | code | Apache-2.0 | https://roboflow.com/model-licenses/rf-detr | candidate, not installed |
| RF-DETR detection Nano, Small, Medium, Large | weights | Apache-2.0 (vendor statement) | same page | candidate, not downloaded |
| RF-DETR detection Atto, Femto, Pico, XL, 2XL | weights | Platform Model License 1.0 | same page | do not use |
| YOLOX | code | Apache-2.0 | https://github.com/Megvii-BaseDetection/YOLOX/blob/main/LICENSE | candidate |
| YOLOX pretrained weights | weights | no separate licence statement verified | | do not use until verified |
| COCO (training data of common weights) | data | not yet verified | | verify before choosing weights |
| Ultralytics YOLO | code | AGPL-3.0 | https://pypi.org/project/ultralytics/ | excluded |

No model weights or datasets are downloaded. Fall datasets are Milestone 3.2.

## Existing stack items to review before commercial use

| Item | Licence | Note |
|---|---|---|
| Redis 7.4 (`redis:7-alpine`) | RSALv2 or SSPLv1, https://redis.io/legal/licenses/ | not permissive; Valkey (BSD) is a possible replacement |
| psycopg | LGPL-3.0 | weak copyleft |
| FFmpeg from Debian | builds with GPL parts | matters if the image is distributed |

| certifi, lightningcss | MPL-2.0 | file-level copyleft; lightningcss is only a build tool |
| Inter font (`@fontsource-variable/inter`) | OFL-1.1 | free to bundle; keep the licence with the font |

Every Python and npm package is listed in [license-inventory.md](license-inventory.md).
No GPL or AGPL package was declared among them. Docker base images (`python`, `postgres`,
`nginx`, `node`, `redis`) and the system packages inside them have not been audited.

The project itself has no licence file yet: choosing one is the owners' decision.

## Person detection model (Milestone 3.2)

| Item | Licence | Source | State |
|---|---|---|---|
| YOLOX network code, copied into `backend/app/ai/yolox` with changes noted in the file | Apache-2.0 | https://github.com/Megvii-BaseDetection/YOLOX | licence text included |
| `yolox_tiny`, `yolox_s` pretrained weights | **no separate statement found**; published as release files of the Apache-2.0 repository | https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0 | **owner approval needed**; confirm with the authors before commercial use |
| COCO, the data the weights were trained on | mixed: image licences vary; terms not verified here | https://cocodataset.org | **review before commercial use** |

RF-DETR Nano states Apache-2.0 for its weights and is the alternative if that clarity matters
more; it could not be downloaded or tested on the development machine. No dataset is stored in
this repository.
