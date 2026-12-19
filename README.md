# Image2Live for Live2D®

**Make Live2D easy**

한 장의 일러스트를 움직이는 캐릭터로 만드는 Windows용 편집기입니다. See-through가 로컬에서 파츠를 분리하고 PSD2Live가 자동 리깅과 모션 생성을 담당합니다.

> 아직 다듬어야 할 부분이 많습니다. 누구나 한 장의 그림으로 더 쉽게 캐릭터를 움직일 수 있도록 사용 편의성과 자동 리깅 품질을 꾸준히 개선해 나가겠습니다.

| 입력 · 쿠마 PNG 한 장 | 출력 · 끄덕임 GIF |
|:---:|:---:|
| <img src="src/kuma.png" alt="곰 후드를 쓴 파란 머리 쿠마 원본 일러스트" width="350"> | <img src="docs/kuma-hood-nod.gif" alt="PSD2Live 끄덕임을 선택해 저장한 GIF" width="350"> |

[원본 PNG](src/kuma.png) · [GIF 원본](docs/kuma-hood-nod.gif) · [설치 방법](#시작하기) · [설정 화면](#설정) · [제작 과정](#쿠마-예제-따라-하기) · [SAM 편집](#sam으로-브로치만-분리하기) · [라이선스](#라이선스와-저작권)

## 쿠마 예제 따라 하기

아래는 **오션 블루** 테마의 개발 버전에서 실제로 촬영한 화면입니다. 모자 착용 설정과 SAM 편집 등은 촬영 당시 개발 중인 기능이며 v0.1 배포본에는 포함되지 않습니다. 예제는 기존 분리 결과를 불러오지 않고 쿠마 PNG 한 장부터 시작했습니다.

### 1. 그림 열기

기본 캐릭터 쿠마는 1254 × 1254 크기의 투명 PNG입니다. 왼쪽 **파일 열기**로 다른 캐릭터를 선택해도 됩니다. 이번에는 머리 분석 범위를 조절하기 위해 오른쪽 **직접 선택해서 배경 제거**를 누릅니다.

![파츠가 하나인 쿠마 일러스트와 자동 제작 및 직접 선택 버튼](docs/start.png)

### 2. 배경과 모자 설정하기

쿠마는 이미 배경이 투명하므로 지울 필요가 없습니다. **모자 착용**, **모자 · 머리 장식 원본 색 유지**, **분리 후 파츠 확인하고 리깅**을 켜고 **이대로 AI 제작**을 누릅니다. 모자 착용 옵션은 머리 위쪽과 양옆의 분석 범위를 넓힙니다.

![투명 영역과 머리 분석 범위 확대 옵션이 보이는 배경 및 소품 설정](docs/cutout.png)

### 3. AI 분리와 파츠 확인

See-through가 몸과 얼굴을 나눠 분석하고 파츠의 깊이와 순서를 계산합니다. 진행률은 각 단계가 시작될 때 다시 0%부터 표시됩니다.

| 얼굴 파츠 분리 | 깊이와 순서 계산 |
|:---:|:---:|
| ![얼굴을 분석하는 중](docs/separating.png) | ![깊이 추정 진행 화면](docs/depth.png) |

이번 예제에서는 원본 윤곽을 보완하는 레이어를 포함해 **파츠 15개**가 만들어졌습니다. 왼쪽 목록에서 눈 아이콘을 켰다 껐다 하며 후드와 목, 뒷머리의 위치와 순서를 확인하세요.

![분리된 쿠마의 파츠 목록과 합성 결과](docs/kuma-parts.png)

### 4. 리깅과 모션 선택

**현재 파츠로 Live2D 만들기**를 누르면 PSD2Live가 모델을 만들고 대기 모션을 불러옵니다. 목과 뒷머리가 옷에 가려지는지, 입과 눈이 자연스럽게 보이는지 확인합니다.

| 자동 리깅 | 대기 모션 |
|:---:|:---:|
| ![PSD2Live에서 모델을 만드는 과정](docs/rigging.png) | ![대기 모션을 불러온 모습](docs/idle.png) |

이번 예제에서는 **끄덕임**을 고르고 길이 **1.58초**, 반복 **5회**로 설정했습니다. 모션 카드가 보이지 않으면 **다른 추천**을 누르세요.

![끄덕임 모션과 총 재생 시간 7.9초](docs/kuma-motion.png)

### 5. GIF 내보내기

상단 **GIF 저장**을 누르거나 **내보내기 → GIF**를 선택합니다. 움직임을 다시 편집하려면 **저장**으로 LMS 프로젝트도 보관하세요.

![Live2D, GIF, PNG, PSD 내보내기 메뉴](docs/export.png)

[완성 GIF 다시 보기](docs/kuma-hood-nod.gif) · 512 × 512 · 총 7.9초

> 이번 자동 리깅에서 입 모양, 그리기 순서, 텍스처 배치 관련 경고 17건이 발생했습니다. GIF는 PSD2Live의 PNG 시퀀스로 만든 미리보기입니다. Live2D Cubism에서 사용할 때는 모델을 열어 입 모양과 파츠 순서를 확인하세요.

## SAM으로 브로치만 분리하기

아래는 같은 쿠마 원본으로 진행한 **별도 편집 예제**입니다. 위 GIF 제작에 필요한 단계는 아닙니다. 원하는 소품이 옷 파츠에 붙어 있을 때도 같은 방식으로 분리할 수 있습니다.

1. 왼쪽에서 파츠를 선택하고 **영역 재분리 · 이동**을 엽니다.
2. **SAM 클릭**으로 리본 중앙의 곰 브로치를 클릭합니다. 후보 3개 중 원하는 범위를 고릅니다. 제외할 위치는 오른쪽 클릭으로 지정합니다.

![브로치를 한 번 클릭해 받은 SAM 후보 세 개와 선택 영역](docs/sam-select.png)

3. **선택 영역만 SAM 재분리**로 윤곽을 다듬습니다. 결과는 처음 선택한 범위 안으로 제한됩니다.
4. **새 파츠**에 이름을 **brooch**로 입력하고 **선택한 픽셀 이동**을 누릅니다. 브로치가 새 파츠로 추가되며, 기존 그림에서 같은 픽셀은 빠집니다.

| 선택 범위 안에서 재분리 | 이동 후 왼쪽 파츠 목록 |
|:---:|:---:|
| ![브로치 선택 영역만 다시 분석한 모습](docs/sam-refine.png) | ![분리된 브로치가 독립 파츠로 추가된 모습](docs/sam-move.png) |

## 라이선스와 저작권

- **Image2Live 자체 코드**는 [GPL-3.0-only](LICENSE)로 배포합니다. [외부 구성 요소별 고지](NOTICE.md)와 [원본 출처 및 사용 방식](#credits)을 함께 확인하세요.
- **쿠마 예제**는 OpenAI 이미지 생성 도구로 만든 일러스트입니다. 이 그림을 앱 아이콘과 실행 화면, GIF에 사용했습니다. 다른 그림으로 제작한 결과를 배포할 때는 원본 그림과 사용한 모델의 이용 조건을 확인하세요.
- **SAM 2.1 Tiny**는 [Meta의 Apache-2.0 체크포인트](https://github.com/facebookresearch/sam2#license)를 사용합니다. [모델 파일](https://huggingface.co/facebook/sam2.1-hiera-tiny)은 선택 설치하며 소스 ZIP에 포함하지 않습니다. See-through 가중치에는 별도의 [기반 모델 이용 조건](#see-through-코드와-모델)이 적용됩니다.
- **Live2D®**는 Live2D Inc.의 등록상표입니다. Image2Live는 독립 프로젝트이며 Live2D Inc.와 제휴 관계가 없습니다. [상표 사용 지침](https://www.live2d.jp/en/brand/)

## 시작하기

1. Windows 10/11에 Python 3.14 x64와 Tcl/Tk를 설치합니다. 터미널에서 python 명령을 사용할 수 있어야 합니다.
2. [소스 ZIP](https://github.com/ggk1035/Image2Live-for-live2d/archive/refs/heads/main.zip)을 내려받아 쓰기 가능한 폴더에 풉니다.
3. **start.cmd**를 실행하면 처음에 install.cmd가 필요한 패키지를 설치하고 바탕화면에 바로가기를 만듭니다. 첫 설치에는 인터넷이 필요합니다.

## 설정

왼쪽 아래 **설정**을 누르거나 **Ctrl + ,** 키를 누르고 왼쪽에서 항목을 선택합니다. 여러 항목을 바꾼 뒤 오른쪽 아래 **저장**을 한 번 누르세요. **닫기**나 Esc는 입력한 변경 사항을 버립니다. 설치와 폴더 열기 버튼은 즉시 실행됩니다.

![설정 창의 일반 페이지](docs/settings.png)

| 메뉴 | 할 수 있는 일 |
|---|---|
| 일반 | KUMA, 오션 블루, 라벤더, 벚꽃, 민트 포레스트 테마와 미리보기 배경 선택, 결과 폴더 열기 |
| AI 설치 | 구성 요소별 설치 상태 확인, 엔진 설치 및 복구, PSD2Live만 설치 |
| 외부 도구 | 기존 설치 경로와 사용자 설치 모델의 NF4 또는 BF16 선택 |
| 모션 검색 | 선택 사항인 로컬 AI 서버 포트 설정 |

## 이미지 한 장으로 제작

1. **설정 → AI 설치**에서 필요한 항목을 확인합니다. 기본 설치는 Python 3.12, CUDA 12.8용 PyTorch, 추론 패키지, PSD2Live 3.15.0, See-through와 NF4 모델 두 개 및 스케줄러 설정을 준비합니다. 모델만 약 5.7 GB이며 설치 캐시를 고려해 시스템 드라이브 여유 공간 25 GB 이상을 권장합니다. NVIDIA GPU와 호환 드라이버, Windows의 curl.exe, 인터넷 연결이 필요합니다. 설치 전 각 모델의 이용 조건을 확인하세요.
2. **이미지 한 장으로 AI 제작**을 누르고 단일 캐릭터의 PNG, JPG 또는 WEBP를 고릅니다. 이미 연 파일은 **현재 그림으로 AI 제작**을 누릅니다. 설치가 끝난 기본 엔진은 인터넷 없이 실행하도록 구성했습니다. 배경과 가림이 적은 정면 일러스트를 권장합니다. AI가 몸, 얼굴과 깊이를 추정해 PSD를 생성합니다. 프로그램이 분리 결과를 보정하고 PSD2Live로 자동 리깅한 뒤 대기 모션을 재생합니다. 배경과 그림의 복잡도에 따라 누락이나 색상 변화가 생길 수 있습니다.
3. **세부 조정**
   왼쪽 목록이나 그림에서 파츠를 선택하고 드래그합니다. 눈 아이콘은 표시 전환, 화살표는 순서 변경입니다. 이름을 두 번 클릭해 변경하세요. 리깅 미리보기에서 파츠를 옮기려면 **편집 화면으로 돌아가기**를 누릅니다. 편집 후 모션을 고르면 새 결과 폴더에 자동으로 다시 리깅한 뒤 해당 모션을 재생합니다. **결과 폴더**에서 새 파일을 확인하세요. Ctrl+Z와 Ctrl+Y로 최근 편집을 취소하거나 다시 실행합니다.
4. **저장 및 공유**
   Ctrl+S는 다시 편집할 수 있는 LMS 프로젝트를 저장합니다. LMS에는 원본 픽셀이 들어 있으므로 공개할 때 주의하세요. Ctrl+E로 Live2D 자동 리깅, GIF, PNG, PSD 중 하나를 고릅니다. GIF는 저장 시작 시의 설정으로 만들어지며 저장 중에도 편집할 수 있습니다.

## 배경과 모자 분리

**AI 제작**을 누르면 먼저 분리할 영역을 확인합니다. 현재 그림은 캔버스 위 **배경 · 모자**로 열 수 있습니다. 이 단계에서 **캐릭터만 PNG 저장**을 선택하면 리깅 없이 투명 PNG를 저장합니다.

- **투명하게 제거** · 배경이 있는 한 장의 그림은 로컬 OpenCV GrabCut으로 먼저 분리합니다. 기존 투명 PNG는 알파 채널을 유지합니다. 빠진 부분에 **복원**, 남은 배경에 **지우기**로 선을 그린 뒤 **자동 분리**를 다시 누르면 그 선을 기준으로 재계산합니다. 마지막 경계는 브러시로 직접 다듬을 수 있습니다. Ctrl+Z로 되돌립니다.
- **원래 배경 고정** · 배경 채우기 미리보기를 누르면 캐릭터가 가렸던 영역을 주변 픽셀로 추정합니다. 큰 영역이나 복잡한 무늬는 번질 수 있습니다. 깨끗한 배경 원본이 있다면 **다른 배경 이미지 선택**을 사용하세요.
- **모자 보호** · 모자 챙이나 머리핀의 보이는 면만 칠합니다. 표시한 부분은 맨 위에 별도 파츠로 추가됩니다. **모자 · 머리 장식 원본 색 유지**를 선택하면 엔진이 찾은 모자 부분에 원본 색을 반영합니다. 이 경우 자동 리깅 전에 멈춥니다. 겹친 파츠의 표시 여부와 순서를 조정한 뒤 **현재 파츠로 Live2D 만들기**를 누르세요.
- **기존 파츠에 배경만 적용** · 분리된 프로젝트에서 배경 이미지 교체 또는 제거를 선택합니다. 다시 리깅하지 않아도 됩니다. 변경 뒤 Ctrl+S로 LMS를 저장하세요.

고정 배경은 미리보기, GIF, PNG와 내보낸 PSD에 들어갑니다. LMS에는 배경이 별도로 저장되며 Cubism 모델에는 포함되지 않습니다. [분리 화면](src/cutout.py)과 [로컬 배경 처리](src/matte.py)는 설치된 이미지 엔진의 OpenCV와 NumPy를 사용합니다. 배경 분리용 추가 모델은 필요하지 않습니다.

## 모션과 GIF

- **최근 결과**에서 저장된 모델을 열거나 동일한 파츠의 LMS를 다시 엽니다. 프로젝트와 연결할 수 있도록 결과 폴더를 보관하세요.
- [모션 목록](src/gallery.py)은 [PSD2Live 출력](src/motion.py)에서 확인된 지원 동작만 보여 줍니다. 파츠를 편집해도 목록이 유지됩니다. 모션을 선택하면 수정한 파츠로 다시 리깅합니다.
- **모션 찾기**에 ‘2초 동안 고개를 두 번 끄덕여 줘’처럼 입력합니다. 기본은 키워드 검색입니다. 포트를 지정하면 일치하는 키워드가 없을 때만 로컬 OpenAI 호환 서버에 문장과 후보를 보내 기존 모션을 선택합니다. 새로운 동작을 생성하지 않습니다.
- PSD2Live가 기본 입 모양 변형을 경고하면 대기, 깜빡임, 끄덕임, 도리도리 미리보기와 GIF에서 얼굴에 원래 입선을 합성한 별도 PSD를 사용합니다. 얼굴과 입이 한 개씩 있고 중간에 겹치는 파츠가 없는 경우에 적용합니다. 편집 원본과 Cubism 모델, 말하기 및 립싱크는 그대로 유지합니다.
- **WAV로 입 모양 만들기**는 [PSD2Live의 bake-lip](src/director.py)을 사용합니다. GIF에는 소리가 포함되지 않습니다.
- [미리보기와 GIF](src/playback.py)는 PSD2Live의 PNG 시퀀스를 사용합니다. 길이와 반복 변경은 Cubism 모델을 수정하지 않습니다. [진행 패널](src/activity.py)에서 분리와 렌더링 상태를 확인할 수 있습니다.

- PSD는 기본 픽셀 레이어와 위치, 표시 상태, 불투명도만 보존합니다. 그룹, 마스크, 효과, 혼합 모드, 벡터, 색상 프로필은 달라질 수 있습니다. 원본은 따로 보관하세요.
- PNG는 정지 합성 이미지입니다. GIF에는 선택한 고정 배경과 반복 횟수가 적용됩니다. 고정 배경이 없으면 어두운 바탕으로 저장합니다.

## 결과 및 문제 해결

- 기본 결과 위치는 %LOCALAPPDATA%\LayerMotionStudio\results 아래 개별 폴더입니다. 설정 → 일반에서 결과 폴더를 열 수 있습니다. 입력 PNG, 중간 결과, 로그, input.psd와 character.lms가 개인 PC에 남습니다. 작업 도중 다른 파일을 열거나 편집하면 작업을 보호하기 위해 자동 적용을 생략합니다. 이 경우 input.psd를 열고 현재 파츠로 Live2D 만들기를 누르세요.
- 엔진 위치는 %LOCALAPPDATA%\LayerMotionStudio\engine입니다. 문제가 발생하면 install.log 또는 결과 폴더의 run.log를 확인한 후 AI 설치 복구를 이용하세요. 외부에 로그를 공유하기 전에 개인 경로를 확인하세요.
- CTRL+O로 PSD, PNG, JPG, WEBP, LMS를 열 수 있습니다. 파츠 추가는 기존 캔버스 크기를 유지합니다. 

## PSD2Live 자동 리깅

AI 제작이 끝나면 같은 결과 폴더에 보정된 character.psd와 Cubism 폴더가 생성됩니다. 편집용 character.cmo3, 실행용 character.moc3와 character.model3.json, 텍스처와 모션 파일을 함께 확인하세요. 실행용 파일을 이동할 때는 폴더 구조를 유지하세요. rigging.log에 표시되는 경고를 확인하고 눈과 입, 머리카락을 검토하세요.

기존의 여러 레이어가 있는 그림도 오른쪽 자동 리깅 또는 내보내기 → Live2D에서 변환할 수 있습니다. PSD2Live는 현재 파츠의 기본 자세에서 리깅과 모션을 새로 만듭니다. 미리보기에서 지정한 모션을 그대로 저장하려면 GIF를 사용하세요. 설정 → AI 설치에서 PSD2Live 편집기를 열어 CMO3를 직접 수정할 수 있습니다.

- 설정 → 외부 도구에서 신뢰하는 별도 See-through 저장소와 전용 Python을 모두 지정하면 그 환경을 우선 사용합니다. 이 경우 모델을 추가 다운로드할 수 있습니다. 경로를 지우면 기본 엔진으로 돌아갑니다. 경로는 개인 설정 파일에만 저장합니다.

<a id="credits"></a>
## 원본 출처와 사용 방식

Image2Live for Live2D는 [See-through](https://github.com/qingkong151/see-through-live2d)의 파츠 분리와 [PSD2Live](https://github.com/tsunehimatoi/psd2live)의 자동 리깅을 하나의 작업 흐름으로 연결합니다. 두 프로젝트의 개발자와 모델 제작자에게 감사드립니다.

| 단계 | 원본 프로젝트 및 제작자 | 이 앱에서 사용하는 방식 |
|---|---|---|
| 1. 이미지 준비 | Image2Live for Live2D · [layers.py](src/layers.py), [creation.py](src/creation.py) | 선택한 그림이나 현재 캔버스의 보이는 파츠를 합성해 작업 폴더에 `input.png`로 저장합니다. |
| 2. 파츠 분리 | [See-through 연구팀](https://arxiv.org/abs/2602.03749) · [사용한 소스](https://github.com/qingkong151/see-through-live2d/tree/e4cb250dc69defe6f982168dab684aa461552b5b) | [external.py](src/external.py)가 전용 Python에서 원본 `inference_psd_quantized.py`를 실행합니다. 기본 설치는 NF4, 해상도 1024, 로컬 모델 경로를 사용합니다. |
| 3. 파츠 보정 | Image2Live for Live2D · [creation.py](src/creation.py) | See-through가 생성한 `input.psd`에서 빈 레이어와 투명 여백을 정리합니다. 투명 배경 그림은 원본과 대조해 누락된 윤곽을 별도 레이어로 보완합니다. |
| 4. 편집과 모션 | Image2Live for Live2D · [studio.py](src/studio.py), [motion.py](src/motion.py) | 파츠 편집과 생성된 모션 선택을 지원합니다. 기본 리깅 미리보기는 PSD2Live의 렌더링 결과를 사용합니다. |
| 5. 자동 리깅 | [tsunehimatoi 및 PSD2Live 기여자](https://github.com/tsunehimatoi/psd2live/graphs/contributors) · [v3.15.0](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0) | [rigging.py](src/rigging.py)가 보정한 `character.psd`를 포터블판의 명령행 인터페이스로 전달합니다. PSD2Live가 메시, 변형기, 파라미터, 물리 효과와 자체 모션을 생성합니다. |
| 6. 결과 확인 | Image2Live for Live2D · [rigging.py](src/rigging.py) | `Cubism` 폴더에서 CMO3와 MOC3, 모델 JSON이 참조하는 파일의 존재와 MOC3 헤더를 확인합니다. 리깅 품질은 `rigging.log`와 실제 모델에서 확인하세요. |

이 프로젝트에서 작성한 [GUI](src/workspace.py), [설치 관리](src/engine.py), 프로젝트 저장, 파츠 보정, 미리보기 모션 및 내보내기 연결 코드는 [GPL-3.0-only](LICENSE)로 배포합니다. [쿠마 일러스트](src/kuma.png)는 이 프로젝트를 위해 OpenAI 이미지 생성 도구로 만든 캐릭터입니다. [설정 화면](src/preferences.py)은 KUMA Harness의 메뉴 배치와 조작 방식을 참고했습니다.

### See-through 코드와 모델

원 논문은 Jian Lin, Chengze Li, Haoyun Qin, Kwun Wang Chan, Yanghua Jin, Hanyuan Liu, Stephen Chun Wang Choy, Xueting Liu의 [*See-through: Single-image Layer Decomposition for Anime Characters*](https://arxiv.org/abs/2602.03749)입니다.

- **코드**는 [qingkong151/see-through-live2d의 e4cb250dc6 커밋](https://github.com/qingkong151/see-through-live2d/commit/e4cb250dc69defe6f982168dab684aa461552b5b)을 내려받습니다. [Apache-2.0 원문](https://github.com/qingkong151/see-through-live2d/blob/e4cb250dc69defe6f982168dab684aa461552b5b/LICENSE)과 [모델 고지에 표기된 연구팀 저장소](https://github.com/shitagaki-lab/see-through)를 참고하세요.
- **가중치**는 The See-through Authors가 공개한 두 NF4 모델을 Hugging Face의 `24yearsold` 계정에서 받습니다. 저작권 표기는 **Copyright 2026 The See-through Authors**입니다. 연구팀이 기여한 부분에는 Apache-2.0이 적용되며 기반 모델의 이용 조건도 함께 적용됩니다. 아래 링크는 설치 코드가 지정한 리비전입니다.

| 모델과 배포처 | 역할 | 라이선스와 출처 고지 |
|---|---|---|
| [LayerDiff 3D NF4](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/tree/96f9311ff449dc86cfaba101ce4dfb4fd4958b80) · 96f9311ff4 | 몸과 얼굴의 파츠 및 투명 레이어 생성 | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/NOTICE) |
| [Marigold Depth NF4](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/tree/e53b344b5aa5beec7c141bd5601decaaff0898c9) · e53b344b5a | 각 파츠의 깊이 추정과 레이어 순서 결정에 사용 | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) |

두 모델의 원본 고지에 기재된 기반 모델은 다음과 같습니다. 기본 설치는 위의 NF4 가중치에 포함된 구성 요소를 사용합니다.

| 기반 모델 · 제작자 | 사용된 부분 | 원본 고지상 이용 조건 |
|---|---|---|
| [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) · Cagliostro Labs | LayerDiff 3D의 UNet 학습 기반, 텍스트 인코더와 토크나이저 | CreativeML Open RAIL++-M |
| [Stable Diffusion XL 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) · Stability AI | Animagine XL의 기반 모델 | CreativeML Open RAIL++-M |
| [LayerDiffuse](https://huggingface.co/lllyasviel/LayerDiffuse_Diffusers) · Lvmin Zhang | 투명도 처리용 VAE 및 UNet의 어텐션 가중치 | CreativeML Open RAIL-M |
| [SDXL-VAE-FP16-Fix](https://huggingface.co/madebyollin/sdxl-vae-fp16-fix) · madebyollin | LayerDiff 3D의 이미지 인코딩과 디코딩 | MIT |
| [Marigold Depth v1.1](https://huggingface.co/prs-eth/marigold-depth-v1-1) · PRS, ETH Zürich | 깊이 추정 UNet의 학습 기반, VAE, 텍스트 인코더와 토크나이저 | Open RAIL++-M |
| Stable Diffusion 2 · Stability AI 및 기여자 | Marigold의 기반 모델. [Marigold의 고지 참조](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) | CreativeML Open RAIL++-M, Attachment A의 사용 제한 포함 |

추론에 필요한 [스케줄러 설정 파일](https://huggingface.co/frankjoshua/juggernautXL_version6Rundiffusion/blob/main/scheduler/scheduler_config.json)은 `frankjoshua/juggernautXL_version6Rundiffusion`에서 받습니다. 이 저장소에서는 설정 JSON만 내려받습니다. 설치 시점의 기본 브랜치를 사용하므로 파일 버전은 달라질 수 있습니다.

### PSD2Live와 Cubism 출력

기본 설치는 [공식 Windows x64 포터블 ZIP](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0) 중 `PSD2Live-3.15.0-windows-x64-portable.zip`을 내려받아 SHA-256을 확인합니다. 포터블판에 포함된 Java 런타임으로 `io.github.psd2live.MainKt`를 별도 프로세스에서 실행하며, 텍스처 아틀라스 크기는 2048입니다. 편집기 실행 경로를 바꿔도 자동 리깅은 이 고정 버전을 사용합니다.

PSD2Live 전체 프로그램은 [GPL-3.0](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/LICENSE)입니다. [해당 버전의 소스](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0)와 [제3자 구성 요소 고지](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/THIRD_PARTY_NOTICES.md)에서 모듈별 조건을 확인할 수 있습니다. 이 앱은 PSD2Live의 MIT 모듈을 따로 이식하지 않았습니다. 공개 소스 ZIP에는 Live2D Cubism Editor나 SDK도 포함하지 않습니다.

### 설치 도구와 라이브러리

| 구성 요소 | 용도 |
|---|---|
| [CPython 3.14](https://www.python.org/), [Tcl/Tk 및 Tkinter](https://docs.python.org/3/library/tkinter.html), [pip](https://pip.pypa.io/) | Windows GUI 실행, 기본 가상환경과 패키지 설치 |
| [Pillow 13.0.0](https://pypi.org/project/Pillow/13.0.0/) · MIT-CMU | 레이어 합성, 이미지 변형과 GIF·PNG 저장 |
| [psd-tools 1.28.0](https://pypi.org/project/psd-tools/1.28.0/) · MIT | 편집기에서 PSD 픽셀 레이어 읽기 및 쓰기 |
| [curl](https://curl.se/), [Astral uv 0.14.0](https://pypi.org/project/uv/0.14.0/) | 설치 파일과 모델 다운로드, 추론용 Python 3.12 환경 관리 |
| [PyTorch 2.8.0 및 torchvision 0.23.0](https://download.pytorch.org/whl/cu128) | CUDA 12.8용 GPU 추론 환경 |

<details>
<summary>See-through 전용 환경에 직접 설치하는 패키지와 버전</summary>

[engine.py](src/engine.py)의 `DEPS` 기준입니다. GUI의 [requirements.txt](requirements.txt)와 별도 환경이므로 같은 패키지의 버전이 다를 수 있습니다.

[pycocotools 2.0.11](https://pypi.org/project/pycocotools/2.0.11/) · [numpy 2.2.6](https://pypi.org/project/numpy/2.2.6/) · [pillow 12.1.1](https://pypi.org/project/pillow/12.1.1/) · [opencv-python 4.13.0.92](https://pypi.org/project/opencv-python/4.13.0.92/) · [pillow-jxl-plugin 1.3.7](https://pypi.org/project/pillow-jxl-plugin/1.3.7/) · [scipy 1.15.3](https://pypi.org/project/scipy/1.15.3/) · [scikit-learn 1.7.2](https://pypi.org/project/scikit-learn/1.7.2/) · [scikit-image 0.25.2](https://pypi.org/project/scikit-image/0.25.2/) · [einops 0.8.2](https://pypi.org/project/einops/0.8.2/) · [transformers 5.0.0](https://pypi.org/project/transformers/5.0.0/) · [diffusers 0.37.0](https://pypi.org/project/diffusers/0.37.0/) · [huggingface-hub 1.7.2](https://pypi.org/project/huggingface-hub/1.7.2/) · [tokenizers 0.22.2](https://pypi.org/project/tokenizers/0.22.2/) · [accelerate 1.13.0](https://pypi.org/project/accelerate/1.13.0/) · [safetensors 0.7.0](https://pypi.org/project/safetensors/0.7.0/) · [kornia 0.8.2](https://pypi.org/project/kornia/0.8.2/) · [omegaconf 2.3.0](https://pypi.org/project/omegaconf/2.3.0/) · [natsort 8.4.0](https://pypi.org/project/natsort/8.4.0/) · [termcolor 3.3.0](https://pypi.org/project/termcolor/3.3.0/) · [pyyaml 6.0.3](https://pypi.org/project/pyyaml/6.0.3/) · [psd-tools (composite) 1.14.2](https://pypi.org/project/psd-tools/1.14.2/) · [tqdm 4.67.3](https://pypi.org/project/tqdm/4.67.3/) · [bitsandbytes 0.49.2](https://pypi.org/project/bitsandbytes/0.49.2/) · [matplotlib 3.9.4](https://pypi.org/project/matplotlib/3.9.4/)

</details>

## 점검 및 배포

프로젝트 루트에서 PowerShell로 실행합니다. 외부 프로그램 호출은 테스트에서 모의 실행합니다.

| 경로 | 용도 |
|---|---|
| [src/](src/) | GUI, 모션, AI 추론 및 리깅 연동 |
| [tests/](tests/) | 실행, 편집 및 내보내기 테스트 |
| [tools/](tools/) | 소스 배포 ZIP 생성 |
| `dist/` | 배포 ZIP 출력 위치 |
| `docs/screenshots/`, `logs/` | 로컬 화면 캡처와 개발 로그. 공개 ZIP에서 제외합니다. |

~~~powershell
.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.venv\Scripts\python.exe -X utf8 tools\package.py
~~~

[배포 스크립트](tools/package.py)는 지정한 파일만 모아 `dist/LayerMotionStudio-source.zip`을 만듭니다. 배포 시 LICENSE와 NOTICE.md를 포함하세요.


소스 ZIP에는 설치 및 연동 코드와 문서를 담습니다. 공개용 쿠마 예제를 제외한 개인 그림과 생성 결과, 외부 프로그램, AI 모델, 개인 설정은 포함하지 않습니다. 설치한 엔진이나 모델을 별도로 배포할 경우에는 각 원본의 라이선스와 고지를 확인하세요.
