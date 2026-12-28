# Image2Live for Live2D · 라이선스와 출처

[English](NOTICE.md) · **한국어**

Copyright © 2026 KUMAVINI · [Image2Live 소스 저장소](https://github.com/KUMAVINI/Image2Live-for-live2d)

위 표기는 KUMAVINI가 기여한 Image2Live 자체 코드에 적용됩니다. 외부 프로젝트의 저작권, 모델 가중치, 상표 및 사용자가 불러온 그림은 각 권리자에게 귀속됩니다.

Image2Live for Live2D의 자체 소스와 예제 코드는 GNU General Public License version 3 only (SPDX-License-Identifier: GPL-3.0-only)로 배포합니다. 사용, 수정, 재배포 조건과 보증 부인 조항은 [LICENSE](LICENSE)를 참조하세요. 외부 프로그램과 모델은 각자의 이용 조건을 따릅니다. 사용자가 가져온 그림과 프로젝트에 이 소스의 라이선스를 일괄 부여하지 않습니다.

## 파츠 모션 모델 내보내기

[JPype1 1.8.1](https://pypi.org/project/jpype1/1.8.1/)은 Apache-2.0으로 제공되는 Python과 JVM 연결 라이브러리입니다. 파츠 모션은 별도 작업 프로세스에서 사용자가 설치한 [PSD2Live 3.15.0](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0)의 모델 자료 구조와 Cubism 내보내기 코드를 호출합니다. Image2Live가 계산한 메시 좌표, 키폼, 동작 곡선과 이미지로 런타임 모델을 구성합니다. 라이브러리와 외부 도구는 소스 ZIP에 포함하지 않습니다.

## 사용과 재배포

- 자체 코드는 GPL 제3판에 따라 실행, 수정 및 재배포할 수 있으며, 법이 허용하는 범위에서 보증 없이 제공됩니다. 원본과 수정본을 배포할 때는 저작권·라이선스·무보증 고지와 GPL 전문을 유지하세요. 변경한 경우 변경 사실과 날짜를 명시하고 GPL 적용 저작물 전체에 같은 조건을 적용하세요. 실행 파일을 배포할 경우 [GPL 제6조](LICENSE)에 따라 대응 소스도 제공해야 합니다.
- 로컬에서 작업했다는 이유만으로 개인 프로젝트나 결과물을 공개할 필요는 없습니다. 출력물에 포함된 원본 이미지, 캐릭터, 코드, 모델별 조건은 별도로 확인하세요.
- 설치 도구는 실행 시 외부 서버에서 구성 요소를 직접 내려받습니다. 이 저장소의 소스 ZIP과 별도로 설치 폴더나 모델을 재배포할 때는 해당 버전의 원문과 고지를 확인하세요.

## 기본 실행 환경

설치 프로그램은 다음 패키지를 독립 가상환경에 설치합니다. 소스 ZIP에는 Python, 패키지 바이너리, 외부 프로젝트 코드, 폰트, 모델 가중치 또는 사용자 작업물을 포함하지 않습니다. 실행 파일로 묶어 재배포할 때는 포함되는 버전별 라이선스와 고지문을 별도로 확인하세요.

- [Astral uv 0.14.0](https://pypi.org/project/uv/0.14.0/) · [라이선스](https://github.com/astral-sh/uv/tree/0.14.0). 호환 Python이 없으면 Windows x64용 휠에서 uv를 설치하고 [python-build-standalone](https://github.com/astral-sh/python-build-standalone) 배포판으로 별도 Python 환경을 준비합니다. Python과 포함 라이브러리의 조건은 해당 배포판의 고지를 따릅니다.
- [Python](https://docs.python.org/3/license.html)
- [Qt for Python · PySide6 Essentials 6.12.1](https://pypi.org/project/PySide6-Essentials/6.12.1/)와 Shiboken6 · 화면 구성에 사용합니다. LGPL-3.0, GPL-2.0, GPL-3.0 또는 상용 라이선스 중 선택할 수 있으며 포함된 Qt 모듈과 제3자 구성 요소의 조건은 [Qt 라이선스 안내](https://doc.qt.io/qtforpython-6/licenses.html)를 확인하세요.
- [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) / MIT-CMU
- [psd-tools](https://github.com/psd-tools/psd-tools/blob/main/LICENSE) / MIT
- [NumPy](https://numpy.org/doc/stable/license.html) · 파츠 경계와 불투명도 계산에 사용합니다. 기본 코드는 BSD-3-Clause이며 배포 패키지에 포함된 구성 요소에는 개별 조건이 적용됩니다.
- 간접 의존성은 설치 버전에 따라 달라지므로 배포 시 실제 환경도 확인하세요.

## 배경 제거 및 영역 선택

- [SkyTNT Anime Segmentation 가중치](https://huggingface.co/skytnt/anime-seg/tree/493cb60893f47441b26ec4fb9a306bce9e342982) · Apache-2.0. [ISNet 구현](https://github.com/SkyTNT/anime-segmentation/blob/55d874013a2811cdf59c365059174c7823acf5b4/model/isnet.py)과 함께 AI를 설치할 때 내려받습니다.
- [ZhengPeng7 BiRefNet HR-Matting](https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/tree/235c7cfcaf922db398d9ef61365f7709dea159f0) · MIT. 가중치, 모델 구현과 설정 파일, [timm](https://github.com/huggingface/pytorch-image-models/tree/v1.0.22)을 선택 설치합니다. 두 배경 모델의 외부 코드 및 가중치는 소스 ZIP에 포함하지 않습니다.
- [LaMa](https://github.com/advimman/lama) · [원본 코드 Apache-2.0](https://github.com/advimman/lama/blob/main/LICENSE). 캐릭터로 가려진 배경을 추정하기 위해 [Sanster가 배포한 Big-LaMa TorchScript 파일](https://github.com/Sanster/models/releases/tag/add_big_lama)을 선택 설치합니다. 모델 파일은 소스 ZIP에 포함하지 않습니다.
- [OpenCV 4.13.0](https://opencv.org/license/) · Apache-2.0. 기본 이미지 엔진의 OpenCV를 사용해 GrabCut으로 전경을 분리하고, 캐릭터에 가려진 배경은 주변 픽셀로 채웁니다. Python 배포 패키지와 포함된 구성 요소의 조건은 [opencv-python 고지](https://github.com/opencv/opencv-python#licensing)를 참조하세요.
- [Meta SAM 2.1 Hiera Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny/tree/de431c4043854a71d8101e17995dfe596bf101a5) · 체크포인트에 [Apache-2.0](https://github.com/facebookresearch/sam2/blob/main/LICENSE)이 적용됩니다. [Meta의 라이선스 안내](https://github.com/facebookresearch/sam2#license)와 [모델 카드](https://huggingface.co/facebook/sam2.1-hiera-tiny)를 확인하세요. AI를 설치할 때 설정 파일과 model.safetensors를 내려받습니다. Meta 데모 UI나 데모 자산은 포함하지 않습니다.
- [Hugging Face Transformers 5.0.0](https://github.com/huggingface/transformers/blob/v5.0.0/LICENSE) · Apache-2.0. SAM의 점과 사각형 입력을 처리하고 선택 마스크를 생성합니다. 모델을 설치한 뒤에는 이미지를 로컬 프로세스에서 처리합니다.
- [lbpcascade_animeface](https://github.com/nagadomi/lbpcascade_animeface/blob/4433ab1ae1166ea75acfe99eb0f18709dac329a0/lbpcascade_animeface.xml) · MIT, Copyright (C) 2011 nagadomi. OpenCV로 애니 얼굴을 찾아 그림 속 캐릭터 수를 셀 때 사용합니다. 내용을 바꾸지 않고 [src/animeface.xml](src/animeface.xml)로 포함했으며, 라이선스 전문은 파일 안에 있습니다.
- animeface.xml을 제외한 위 구성 요소와 가중치는 앱의 소스 ZIP에 포함되지 않습니다. 별도로 묶어 배포할 경우 각 구성 요소의 라이선스, 저작권 표시, 변경 내역 및 해당하는 NOTICE를 확인하세요.

## 기본 NF4 모델의 이용 조건

Copyright 2026 The See-through Authors

기본 모델은 설치 시 아래 고정 버전의 LICENSE 및 NOTICE를 함께 내려받습니다. 연구팀이 기여한 부분은 Apache-2.0이며 기반 모델의 사용 제한도 함께 적용됩니다. 로컬 사용을 포함해 각 원문의 Attachment A를 확인하세요. 모델 또는 파생 모델을 재배포하거나 제3자가 원격으로 이용하도록 제공할 경우 모델 고지와 이용 제한을 이용자에게 알리고 적용 계약에 집행 가능한 조건으로 포함해야 합니다.

| 모델 | 주요 조건 | 설치 버전의 원문 |
|---|---|---|
| LayerDiff 3D NF4 | Apache-2.0, CreativeML Open RAIL++-M, CreativeML Open RAIL-M, MIT | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/NOTICE) |
| Marigold Depth NF4 | Apache-2.0, Open RAIL++-M, CreativeML Open RAIL++-M | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) |

## 외부 도구

- [FFmpeg](https://ffmpeg.org/legal.html) · 설치된 실행 파일을 우선 사용합니다. 없으면 [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/0.8.2/) Windows x64 휠에서 [Gyan](https://www.gyan.dev/ffmpeg/builds/)의 FFmpeg 9.0.2 essentials 빌드를 별도로 내려받습니다. 이 빌드의 실행 파일이 표시하는 라이선스는 GPL-3.0-or-later입니다. 다른 빌드는 구성에 따라 조건이 다릅니다. [FFmpeg 소스](https://ffmpeg.org/releases/) 및 선택한 배포처의 고지를 참조하세요. Image2Live 소스 ZIP에는 실행 파일과 코덱을 포함하지 않습니다.
- [PSD2Live v3.15.0](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0)의 공식 Windows x64 포터블판을 설치 시 별도 다운로드해 자동 리깅과 Cubism 출력에 사용합니다. 프로그램 전체는 [GPL-3.0](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/LICENSE)이며 개별 모듈, 제3자 구성 요소와 관련된 고지는 [원본 소스](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0) 및 [THIRD_PARTY_NOTICES](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/THIRD_PARTY_NOTICES.md)를 확인하세요. 본 소스 ZIP에 해당 바이너리를 재배포하지 않습니다.
- [See-through](https://github.com/qingkong151/see-through-live2d)는 사용자가 설치를 선택하면 원본 저장소를 내려받아 별도 Python 프로세스로 실행합니다. 코드는 [Apache 2.0](https://github.com/qingkong151/see-through-live2d/blob/e4cb250dc69defe6f982168dab684aa461552b5b/LICENSE)입니다. 모자 착용 모드에서는 머리 분석 범위를 계산하는 호출을 실행 중에 교체합니다. 설치된 원본 파일은 수정하지 않습니다. 소스 ZIP에는 포함하지 않습니다.
- 추론에는 [별도 스케줄러 설정](https://huggingface.co/frankjoshua/juggernautXL_version6Rundiffusion/tree/main/scheduler)도 사용합니다. 엔진과 캐시 폴더는 공개 소스 패키지와 분리하세요.

## 상표와 샘플 이미지

Live2D® 및 Live2D 로고는 Live2D Inc.의 등록상표입니다. 이 프로젝트는 Live2D Cubism 형식의 출력 기능을 설명하기 위해 상표를 사용합니다. Live2D Inc.의 공식 제품이 아니며 제휴나 후원을 받지 않습니다. [Live2D 공식 상표 사용 지침](https://www.live2d.jp/en/brand/)을 참고하세요.

[쿠마 샘플](src/kuma.png)은 OpenAI 이미지 생성 도구를 사용해 제작했습니다. 앱 아이콘, 실행 화면 및 [인사 GIF](docs/kuma-greeting.gif)와 [끄덕임 GIF](docs/fresh-nod.gif)에 이 샘플을 사용했습니다. SAM 선택 화면은 같은 쿠마 원본에서 브로치를 선택한 예시입니다. 이 문서의 소스 코드 라이선스 표기만으로 쿠마 그림이나 상표에 관한 별도의 사용 권한을 부여하지 않습니다. 사용자 입력 이미지, 모델과 출력물의 권리 및 공개 가능 여부는 배포자가 별도로 확인해야 합니다.
