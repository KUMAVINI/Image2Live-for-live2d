# Image2Live for Live2D

**Make Live2D easy**

[English](README.md) · [日本語](README.ja.md) · **한국어**

Copyright © 2026 [KUMAVINI](https://github.com/KUMAVINI) · [GPL-3.0-only](LICENSE) · [외부 구성 요소 및 모델 고지](NOTICE.ko.md)

한 장의 일러스트를 움직이는 캐릭터로 만드는 Windows용 편집기입니다. See-through가 로컬에서 파츠를 분리하고 PSD2Live가 자동 리깅과 모션 생성을 담당합니다.

앱 화면은 한국어, 영어, 일본어로 볼 수 있습니다. 처음에는 Windows 표시 언어로 열리며 **환경 설정** → **일반** → **언어**에서 바꿀 수 있습니다.

> 아직 다듬어야 할 부분이 많습니다. 누구나 한 장의 그림으로 더 쉽게 캐릭터를 움직일 수 있도록 사용 편의성과 자동 리깅 품질을 꾸준히 개선해 나가겠습니다.

## 쿠마 원본과 완성 GIF

| 원본 일러스트 · PNG | 끄덕임 모션 · GIF |
|:---:|:---:|
| <img src="src/kuma.png" alt="곰 후드를 쓴 쿠마 원본 일러스트" width="410"> | <img src="docs/fresh-nod.gif" alt="쿠마의 PSD2Live 기본 끄덕임 모션" width="410"> |

[원본 PNG](src/kuma.png) · [끄덕임 GIF](docs/fresh-nod.gif) · [설치 방법](#시작하기) · [설정 화면](#설정) · [제작 과정](#쿠마-예제-따라-하기) · [SAM 편집](#sam으로-브로치만-분리하기) · [라이선스](#라이선스와-저작권)

## 쿠마 예제 따라 하기

아래는 현재 소스 버전을 실행한 화면입니다. 처음 두 장은 **미드나잇 오션**, 나머지는 기본 테마인 **모노크롬 누아르**입니다. 기본 쿠마 PNG 한 장을 See-through로 새로 분리하고, 후드와 옷깃 경계를 보정한 뒤 PSD2Live로 리깅했습니다. 기존 v0.1 배포본과는 메뉴가 다릅니다.

### 1. 그림 열기

기본 캐릭터 쿠마는 1254 × 1254 크기의 투명 PNG입니다. 왼쪽 **파일 열기**로 다른 캐릭터를 선택해도 됩니다. 이번에는 머리 분석 범위를 조절하기 위해 상단 **배경 제거 / 모자**를 누릅니다.

![파츠가 하나인 쿠마 일러스트와 자동 제작 및 직접 선택 버튼](docs/start.png)

### 2. 배경과 모자 설정하기

쿠마는 이미 배경이 투명하므로 지울 필요가 없습니다. **모자 착용 · 머리 분석 범위 확대**, **모자 · 머리 장식 원본 색 유지**, **파츠 분리만 · 자동 리깅 끄기**를 켜고 아래 제작 버튼을 누릅니다. 모자 착용 옵션은 머리 위쪽과 양옆의 분석 범위를 넓힙니다.

![투명 영역과 머리 분석 범위 확대 옵션이 보이는 배경 및 소품 설정](docs/cutout.png)

### 3. AI 분리와 파츠 확인

See-through가 몸과 얼굴을 나눠 분석하고 파츠의 깊이와 순서를 계산합니다. 기존 분리 원본이 남아 있다면 **최근 작업 → 다시 보정**으로 AI 분리 단계를 건너뛸 수 있습니다.

| 얼굴 파츠 분리 | 깊이와 순서 계산 |
|:---:|:---:|
| ![쿠마 얼굴 파츠 분리 진행 화면](docs/fresh-separating.png) | ![쿠마 파츠 깊이 추정 진행 화면](docs/fresh-depth.png) |

이번 예제에서는 **파츠 13개**가 만들어졌습니다. 왼쪽 목록의 눈 아이콘으로 후드와 상의를 번갈아 숨겨 보세요. 후드 아랫단이 상의에 붙어 있거나 목과 뒷머리가 가려지지 않는지 확인합니다.

![분리된 쿠마의 파츠 목록과 합성 결과](docs/fresh-parts.png)

### 4. 리깅과 모션 선택

**모델 만들기**를 누르면 PSD2Live가 모델을 만들고 대기 모션을 불러옵니다. 목과 뒷머리가 옷에 가려지는지, 입과 눈이 자연스럽게 보이는지 확인합니다.

| 자동 리깅 | 대기 모션 |
|:---:|:---:|
| ![PSD2Live에서 모델을 만드는 과정](docs/fresh-rigging.png) | ![대기 모션을 불러온 모습](docs/fresh-idle.png) |

이번 예제에서는 **끄덕임**을 고르고 길이 **1.58초**, 반복 **5회**로 설정했습니다. 모델에서 지원하는 기본 모션이 오른쪽에 모두 표시됩니다.

![끄덕임 모션과 총 재생 시간 7.9초](docs/fresh-nod.png)

### 5. GIF 내보내기

상단 **GIF 저장**을 누르거나 **내보내기 → GIF**를 선택합니다. 파츠는 **저장**으로 LMS에 보관합니다. 직접 만든 모션을 다시 편집하려면 **키 파일 저장**을 사용하거나 결과 폴더를 함께 보관하세요.

| 현재 작업 저장 | PSD2Live 출력 형식 선택 |
|:---:|:---:|
| ![GIF, PNG, PSD와 모델 내보내기 메뉴](docs/export.png) | ![Live2D, 이미지, 동영상, 게임과 웹 출력 형식](docs/formats.png) |

[완성 GIF 다시 보기](docs/fresh-nod.gif) · 512 × 512 · 총 7.9초

> 이번 자동 리깅에서 입 모양과 텍스처 배치 관련 경고 10건이 발생했습니다. GIF는 PSD2Live의 PNG 시퀀스로 만든 미리보기입니다. Live2D Cubism에서 사용할 때는 모델을 열어 입 모양과 파츠 순서를 확인하세요.

## SAM으로 브로치만 분리하기

아래는 같은 쿠마 원본으로 진행한 **별도 편집 예제**입니다. 위 GIF 제작에 필요한 단계는 아닙니다. 원하는 소품이 옷 파츠에 붙어 있을 때도 같은 방식으로 분리할 수 있습니다.

1. 왼쪽에서 파츠를 선택하고 **파츠 영역 편집**을 엽니다.
2. **SAM 클릭**으로 리본 중앙의 곰 브로치를 클릭합니다. 후보 3개 중 원하는 범위를 고릅니다. 제외할 위치는 오른쪽 클릭으로 지정합니다.

![브로치를 한 번 클릭해 받은 SAM 후보 세 개와 선택 영역](docs/sam-select.png)

3. **선택 영역만 SAM 재분리**로 윤곽을 다듬습니다. 결과는 처음 선택한 범위 안으로 제한됩니다.
4. 대상 목록에서 **＋ 새 파츠**를 고르고 이름을 **brooch**로 입력한 뒤 **선택한 픽셀 이동**을 누릅니다. 브로치가 새 파츠로 추가되며, 기존 그림에서 같은 픽셀은 빠집니다.

| 선택 범위 안에서 재분리 | 이동 후 왼쪽 파츠 목록 |
|:---:|:---:|
| ![브로치 선택 영역만 다시 분석한 모습](docs/sam-refine.png) | ![분리된 브로치가 독립 파츠로 추가된 모습](docs/sam-move.png) |

## 라이선스와 저작권

- **환경 설정 → 라이선스**에서 GPL 전문과 외부 구성 요소 고지, 설치한 기본 NF4 모델의 이용 조건을 확인할 수 있습니다.
- **Image2Live 자체 코드**는 [GPL-3.0-only](LICENSE)로 배포합니다. [외부 구성 요소별 고지](NOTICE.ko.md)와 [원본 출처 및 사용 방식](#credits)을 함께 확인하세요.
- **쿠마 예제**는 OpenAI 이미지 생성 도구로 만든 일러스트입니다. 이 그림을 앱 아이콘과 실행 화면, GIF에 사용했습니다. 다른 그림으로 제작한 결과를 배포할 때는 원본 그림과 사용한 모델의 이용 조건을 확인하세요.
- **SAM 2.1 Tiny**는 [Meta의 Apache-2.0 체크포인트](https://github.com/facebookresearch/sam2#license)를 사용합니다. [모델 파일](https://huggingface.co/facebook/sam2.1-hiera-tiny)은 선택 설치하며 소스 ZIP에 포함하지 않습니다. See-through 가중치에는 별도의 [기반 모델 이용 조건](#see-through-코드와-모델)이 적용됩니다.
- **Live2D®**는 Live2D Inc.의 등록상표입니다. Image2Live는 독립 프로젝트이며 Live2D Inc.와 제휴 관계가 없습니다. [상표 사용 지침](https://www.live2d.jp/en/brand/)

## 시작하기

1. Windows 10/11 x64에서 [최신 소스 ZIP](https://github.com/KUMAVINI/Image2Live-for-live2d/archive/refs/heads/main.zip)을 내려받아 쓰기 가능한 폴더에 **압축을 모두 풉니다**. 첫 설치에는 인터넷과 Windows의 PowerShell, curl.exe가 필요합니다.
2. **start.cmd**를 실행합니다. 호환되는 Python 3.14가 없으면 uv가 사용자 전용 Python을 내려받습니다. GUI 패키지는 프로젝트의 .venv에 설치하며 시스템 Python과 PATH를 변경하지 않습니다. 바탕화면에 바로가기를 만듭니다.
3. 처음 열린 **AI 설치** 화면에서 모델 이용 조건을 확인하고 **AI + 기본 도구 한 번에 설치**를 누릅니다. 설치 상태는 **환경 설정 → AI 설치**에서 다시 볼 수 있습니다.

   ![설치 위치, 필요한 항목과 GPU 상태가 보이는 첫 AI 설치 화면](docs/install-before.png)

   | 설치 중 · 단계와 경과 시간 표시 | 설치 완료 |
   |:---:|:---:|
   | ![PyTorch 설치 단계를 보여 주는 진행 화면](docs/install-progress.png) | ![모든 항목이 설치됨으로 표시된 화면](docs/install-after.png) |

   - 시스템 드라이브 공간이 부족하면 설치 전에 맨 위 **설치 위치 → 폴더 변경**으로 다른 드라이브를 고르세요. AI 엔진, 모델, PSD2Live, FFmpeg, SAM, Big-LaMa와 제작 결과가 그 폴더에 저장됩니다. 앱이 다시 시작된 뒤 설치를 누르세요. 영문 경로만 선택할 수 있습니다.
   - 설치 후에도 **폴더 변경**으로 위치를 전환할 수 있습니다. 기존 설치와 작업 파일은 원래 폴더에 남습니다. 새 위치에 없는 도구는 다시 설치하세요. 원래 폴더를 선택하면 기존 설치를 다시 사용할 수 있습니다. 테마, 경로 설정, GUI용 Python은 `%LOCALAPPDATA%\LayerMotionStudio`에 남습니다.
   - **파츠 분리 AI만 설치**는 PSD2Live와 FFmpeg 설치를 건너뜁니다. 그림 한 장을 열고 **파츠 분리만**을 누른 뒤 배경을 확인하고 **파츠 분리만 실행**을 누르세요. 자동 리깅 없이 파츠 편집 화면에서 멈춥니다. **내보내기 → PSD**로 레이어를 저장하거나 나중에 **모델 만들기**로 진행하세요.
   - 배경 처리, AI 파츠 분리, 리깅, 모션 제작 중에는 **작업 중단**을 누르면 다음 단계로 넘어가지 않습니다. 완료된 파일은 유지되며 중단한 단계의 임시 파일이 남을 수 있습니다.
   - NVIDIA GPU가 있는 경우 CUDA 드라이버를 먼저 확인하고 PyTorch 연산을 검사합니다. 드라이버는 자동 변경하지 않습니다. 필요한 경우 설정의 NVIDIA 링크에서 업데이트하세요. 처음에는 설치 위치의 드라이브에 여유 공간 25 GB 이상을 권장합니다. 공간이 크게 부족하면 내려받기 전에 멈춥니다. Windows에 Visual C++ 런타임이 없으면 앱에 포함된 파일을 사용합니다. GPU 메모리는 8 GB 이상을 권장하며, RTX 5070 12 GB에서 확인했습니다.
   - **기본 도구만 설치**는 PSD2Live와 FFmpeg를 준비합니다. NVIDIA GPU가 없어도 레이어 PSD를 열어 리깅과 내보내기를 사용할 수 있습니다.
   - Anime, BiRefNet, Big-LaMa, SAM은 선택 기능을 처음 사용할 때 별도로 설치합니다.
4. 설치가 끊겼다면 **다시 시도**를 선택하세요. 정상 파일은 재사용합니다. 문제가 계속되면 **설치 복구**로 AI 패키지와 리깅 도구를 다시 설치하고 모델 파일을 검사하세요. GUI가 열리지 않으면 **install.cmd**를 실행하고 오류 메시지를 확인하세요.

## 설정

왼쪽 아래 **환경 설정**을 누르거나 **Ctrl + ,** 키를 누르고 왼쪽에서 항목을 선택합니다. 여러 항목을 바꾼 뒤 오른쪽 아래 **저장**을 한 번 누르세요. **닫기**나 Esc는 입력한 변경 사항을 버립니다. 설치와 폴더 열기 버튼은 즉시 실행됩니다.

![테마 카드 여섯 개와 미리보기 배경 설정이 있는 일반 페이지](docs/settings.png)

밝은 화면이 필요하면 **모노크롬 페이퍼**를 고르고 **저장**을 누르세요.

![모노크롬 페이퍼 테마를 적용한 작업실](docs/theme-paper.png)

| 메뉴 | 할 수 있는 일 |
|---|---|
| 일반 | 모노크롬 누아르, 모노크롬 페이퍼, 딥 에메랄드, 미드나잇 오션, 옵시디언 앰버, 네뷸라 오로라 테마를 카드로 선택, 표시 언어와 미리보기 배경 선택, 결과 폴더 열기 |
| AI 설치 | GPU·드라이버와 여유 공간 확인, 일괄 설치, 기본 도구만 설치, 설치 복구 |
| 외부 도구 | 기존 설치 경로와 사용자 설치 모델의 NF4 또는 BF16 선택 |
| 모션 검색 | 선택 사항인 로컬 AI 서버 포트 설정 |
| 라이선스 | 저작권, GPL 전문, 외부 도구 및 기본 모델별 이용 조건 확인 |

## 이미지 한 장으로 제작

1. **환경 설정 → AI 설치**에서 필요한 항목을 확인합니다. AI 일괄 설치는 Python 3.12, CUDA 12.8용 PyTorch, 추론 패키지, PSD2Live 3.15.0, See-through와 NF4 모델 두 개 및 스케줄러 설정을 준비합니다. 모델만 약 5.7 GB이며 설치 캐시를 고려해 시스템 드라이브 여유 공간 25 GB 이상을 권장합니다. NVIDIA GPU와 호환 드라이버, Windows의 curl.exe, 인터넷 연결이 필요합니다. 설치 전 각 모델의 이용 조건을 확인하세요.
2. **파일 열기**를 누르고 단일 캐릭터의 PNG, JPG 또는 WEBP를 고릅니다. 이미 연 파일은 **자동 배경 제거 후 제작** 또는 **배경 직접 보정**을 선택합니다. 설치가 끝난 기본 엔진은 인터넷 없이 실행하도록 구성했습니다. 배경과 가림이 적은 정면 일러스트를 권장합니다. AI가 몸, 얼굴과 깊이를 추정해 PSD를 생성합니다. 프로그램이 분리 결과를 보정하고 PSD2Live로 자동 리깅한 뒤 대기 모션을 재생합니다. 배경과 그림의 복잡도에 따라 누락이나 색상 변화가 생길 수 있습니다.
3. **세부 조정**
   왼쪽 목록이나 그림에서 파츠를 선택하고 드래그합니다. 눈 아이콘은 표시 전환, 화살표는 순서 변경입니다. 이름을 두 번 클릭해 변경하세요. 리깅 미리보기에서 파츠를 옮기려면 **파츠 편집으로 돌아가기**를 누릅니다. 편집 후 모션을 고르면 새 결과 폴더에 자동으로 다시 리깅한 뒤 해당 모션을 재생합니다. **결과 폴더**에서 새 파일을 확인하세요. Ctrl+Z와 Ctrl+Y로 최근 편집을 취소하거나 다시 실행합니다.
4. **저장 및 공유**
   Ctrl+S는 다시 편집할 수 있는 LMS 프로젝트를 저장합니다. LMS에는 원본 픽셀이 들어 있으므로 공개할 때 주의하세요. Ctrl+E로 Live2D 자동 리깅, GIF, PNG, PSD 중 하나를 고릅니다. GIF는 저장 시작 시의 설정으로 만들어지며 저장 중에도 편집할 수 있습니다.

## 한 창에서 편집하기

파츠 편집과 설정은 작업실 안에서 열립니다. 배경 보정과 파츠 모션은 원래 미리보기 자리에 표시하고 조작 버튼은 오른쪽 패널에 놓습니다. 위쪽 메뉴를 누르면 열린 화면을 정리한 뒤 해당 기능으로 이동합니다. 완성한 파츠 모션은 작업실로 이어져 재생 길이와 반복, 저장, 파츠 편집에 그대로 사용할 수 있습니다. 작업 중에는 미리보기 위에 현재 단계와 경과 시간을 표시합니다. 퍼센트는 현재 단계의 진행률이며, 측정할 수 없는 단계에서는 **처리 중**으로 표시합니다. 왼쪽 위 뒤로 가기 버튼으로 직전 화면에 돌아갈 수 있습니다. **Esc**는 현재 선택이나 미리보기를 먼저 종료합니다. 내보내기와 최근 결과는 오른쪽 패널에 표시됩니다. 불투명도, 이름 입력, 종료·삭제·설치 확인, 경고와 오류 안내, 파일·폴더 선택과 직접 실행하는 외부 편집기는 별도 창을 사용합니다.

### 복원·지우기 단축키

브러시 한 획을 Ctrl+Z로 되돌리고 Ctrl+Y 또는 Ctrl+Shift+Z로 다시 실행합니다. 그리는 중에는 Esc로 현재 획이나 올가미를 취소할 수 있습니다. 이름이나 숫자를 입력할 때는 입력칸의 단축키를 사용합니다.

| 키 | 배경 보정 | 파츠 영역 편집 |
|---|---|---|
| B / E | 복원 / 지우기 | 추가 / 빼기 |
| L | 올가미 | 올가미 |
| [ / ] | 브러시 축소 / 확대 | 브러시 축소 / 확대 |
| H | 모자 보호 | — |
| + / − / 0 | 확대 / 축소 / 화면 맞춤 | — |

## 파츠를 골라 모션 만들기

상단 **파츠 모션**에서 고정할 파츠와 움직일 파츠를 고릅니다. 그림 속 인원수나 종류를 분석하지 않으며 추가 AI 모델이 필요 없습니다. 파츠가 두 개 이상이면 리깅하지 않아도 사용할 수 있습니다. 그림 한 장이면 **AI로 자동 분리** 또는 **직접 영역 나누기**를 먼저 안내합니다.

1. 오른쪽에서 움직임 1~4 중 하나를 고릅니다.
2. 왼쪽 목록이나 그림에서 파츠를 누르면 그 움직임에 들어갑니다. 다시 누르면 고정됩니다. 처음에는 모두 고정입니다. **추천 배치**는 파츠 이름을 보고 머리, 머리카락, 몸을 나눕니다.
3. 움직임마다 동작과 세기, 횟수를 정합니다. 바꾼 내용은 미리보기에서 바로 반복 재생됩니다.
4. **모션 완성하기**를 누르면 작업실에서 재생합니다. **GIF 저장** 또는 **내보내기 → 파츠 모션 모델**로 저장하세요.

![쿠마의 파츠를 추천 배치로 나눠 미리보는 파츠 모션 화면](docs/part-motion.png)

| 설정 | 설명 |
|---|---|
| 동작 | 살랑살랑, 회전, 위아래 이동, 좌우 이동, 숨쉬기, 떨림 |
| 함께 따라가기 | 다른 움직임에 얹습니다. 예를 들어 머리카락이 머리를 따라가면서 따로 흔들립니다. |
| 시작 시점 늦추기 | 여러 움직임이 동시에 시작하지 않게 합니다. |
| 이어진 곳 부드럽게 | 중심 가까이는 고정하고 멀어질수록 움직입니다. 0%면 전체가 같은 폭으로 움직입니다. |
| 중심 | 붙어 있을 자리입니다. 미리보기의 동그라미를 끌거나 **중심 찍기**로 정합니다. |

- 파츠 옆 **편집**이나 마우스 오른쪽 버튼으로 영역 나누기·다듬기(SAM, 올가미, 브러시), 합치기, 이름 변경, 숨기기, 삭제를 할 수 있습니다. 끝나면 움직임 설정을 유지한 채 돌아오며, 잘라낸 새 파츠는 원래 파츠의 움직임을 이어받습니다.
- 설정은 같은 그림을 여는 동안 유지됩니다. 나중에 다시 쓰려면 **설정 저장**을 누르세요. 다른 그림에는 이름이 같은 파츠에만 적용됩니다.
- 가려져 있던 부분은 가까운 색으로 조금만 이어 그립니다. 파츠를 크게 움직이면 뒤쪽 빈 곳이 보일 수 있습니다.
- **Live2D ZIP**에는 런타임 모델, 텍스처와 반복 모션이 들어갑니다. 압축을 풀고 Scene.model3.json을 여세요. 자동 재생하지 않는 뷰어에서는 Idle 그룹의 모션을 선택하세요. 편집용 CMO3는 포함되지 않습니다. 모델 저장에는 PSD2Live 3.15.0과 JPype1을 사용합니다.
- 결과는 설치 위치의 part-motions 폴더에 원본 파츠, 설정과 함께 저장됩니다.

## 원하는 모션 만들기

리깅을 마친 뒤 오른쪽 **모션 만들기**를 누릅니다. 첫 실행에는 PSD2Live가 모델의 파라미터와 범위를 읽는 시간이 필요합니다.

### 예제 모션 불러오기

1. [쿠마의 인사 키 파일](docs/kuma-greeting.json)을 내려받거나 소스 폴더의 `docs/kuma-greeting.json`을 사용합니다.
2. **모션 만들기 → 키 파일 열기**에서 JSON을 선택합니다. 20 FPS, 3초 길이의 키 여섯 개가 표시됩니다.
3. **모션 생성 후 재생**을 누릅니다. 나중에 **모션 보관함**에서 다시 재생할 수 있습니다.

![1.9초에 고개 좌우 값을 15로 설정한 쿠마의 인사 키프레임 편집기](docs/fresh-keys.png)

| 시간 | 0초 | 0.6초 | 1.2초 | 1.9초 | 2.3초 | 3초 |
|---|---:|---:|---:|---:|---:|---:|
| 고개 좌우 | 0 | −15 | 0 | 15 | 12 | 0 |
| 고개 위아래 | 0 | 3 | −10 | 4 | 2 | 0 |
| 고개 기울기 | 0 | −7 | 0 | 7 | 5 | 0 |

### 처음부터 직접 만들기

1. 새 모델의 기본 자세가 0초에 있습니다. 시간을 0.5초로 바꾸고 **고개 좌우**를 12로 조절한 뒤 **키 추가 / 수정**을 누릅니다.
2. 1초를 입력하고 **자세 초기화 → 키 추가 / 수정**을 누르면 처음 자세로 돌아옵니다. 마지막 키가 전체 길이를 정합니다.
3. 직선, 부드럽게, 유지 후 전환 중 하나를 고르고 **모션 생성 후 재생**을 누릅니다. 그래프의 점이나 목록에서 키를 선택해 수정할 수 있습니다. 생성한 모션 재생 중 **모션 만들기**를 다시 누르면 해당 키가 열립니다.
4. **키 파일 저장**은 편집용 JSON을 만듭니다. **모션 보관함**에서는 PSD2Live 프로젝트를 열거나, 선택한 클립을 다른 모델에 적용할 템플릿으로 저장하거나, 물리 효과와 잔동작을 새 클립에 기록할 수 있습니다. 템플릿과 키 파일은 서로 다른 형식입니다. 모델마다 지원하는 파라미터가 다릅니다.
5. **결과 폴더**에서 생성된 프로젝트를 확인합니다. **내보내기 → 모델 / 동영상 / 이미지 변환**은 PSD2Live 원본을 사용합니다. 화면의 합성 배경, 길이와 반복을 유지하려면 **GIF 저장**을 사용하세요. MP4, MOV, WebM, APNG, WebP는 FFmpeg를 사용합니다. 설치된 실행 파일을 찾지 못하면 자동 설치 또는 직접 선택을 안내합니다.

![생성한 쿠마의 인사와 기본 클립이 함께 표시된 모션 보관함](docs/fresh-library.png)

## 배경과 모자 분리

후드와 옷깃이 함께 분리된 기존 작업은 **최근 작업 → 다시 보정**으로 원본 분리 PSD를 다시 처리한 뒤 **모델 만들기**를 누르세요. AI 원본과 메타데이터가 남은 작업에서만 표시됩니다. 수동 편집은 새 보정본에 이전되지 않으며 기존 폴더는 유지됩니다.


**배경 제거 / 모자 → Anime / BiRefNet / 기본 → 자동 분리 미리보기** 순서로 사용하세요. 모델을 바꾼 뒤 다시 미리보기를 누르면 같은 원본으로 비교할 수 있습니다. 브러시 표시를 지우려면 **원본으로**를 누르세요.

- **Anime** · 애니 캐릭터 전용, 1024 입력, 약 204 MB
- **BiRefNet** · 고해상도 경계와 반투명 영역, 2048 입력, 약 444 MB
- **기본** · 모델 다운로드 없이 OpenCV GrabCut 사용

↓ 표시가 있는 모델은 기본 AI 환경 설치 후 버튼을 눌러 설치합니다. 설치한 뒤에는 오프라인으로 실행하며 CUDA를 사용할 수 있으면 GPU를 사용합니다. 마지막 선택은 다음 자동 제거에도 적용됩니다. 이미 투명한 이미지는 바로 제작 시 자동 제거를 건너뜁니다.

**배경 직접 보정**을 누르면 먼저 분리할 영역을 확인합니다. 현재 그림은 캔버스 위 **배경 제거 / 모자**로 열 수 있습니다. 이 단계에서 **캐릭터만 PNG 저장**을 선택하면 리깅 없이 투명 PNG를 저장합니다.

- **자동 배경 제거 후 제작** · 현재 그림을 마지막에 선택한 방식으로 분리한 다음 바로 AI 제작을 시작합니다. 기존 투명 PNG는 원래 투명도를 유지합니다. 분리 후 남은 영역이 2% 미만이거나 99%를 초과하면 직접 확인할 수 있도록 멈춥니다.
- **배경 직접 보정** · 분리가 끝나면 제작 전에 멈춥니다. 제거된 곳은 기본적으로 투명한 체크무늬로 보입니다. 빠진 부분은 **복원**으로, 남은 배경은 **지우기**로 칠하세요. **제거 영역 표시**를 켜면 원본에서 지워진 부분을 분홍색으로 확인할 수 있습니다. 원본부터 투명한 픽셀은 복원되지 않습니다.
- **경계 기준** · 기본 50%에서 AI가 만든 반투명 경계를 선명하게 자릅니다. 오른쪽으로 옮기면 배경을 더 제거하고 왼쪽으로 옮기면 가는 머리카락을 더 남깁니다. **원래 경계** 또는 0%로 돌아가면 부드러운 AI 결과를 사용합니다. 원본 그림 자체의 투명도는 유지합니다.
- **정밀 보정** · 휠로 최대 16배까지 확대하고 휠 버튼을 누른 채 드래그해 이동합니다. **맞춤**은 전체 보기, Ctrl+Z는 실행 취소, Ctrl+Y는 다시 실행입니다. 아래 제작 버튼 또는 **캐릭터만 PNG 저장**으로 보정을 반영하세요.
- **배경 제거 / 모자** · 자동 분리 없이 원본을 엽니다. **올가미**를 선택하고 마우스로 지울 부분을 둘러 그린 뒤 놓으면 안쪽이 지워집니다. **지우기**는 칠한 부분만 제거합니다. 편집을 마친 뒤 아래 제작 버튼을 누르세요.
- **자동 분리 미리보기** · 자동으로 경계를 찾은 뒤 결과를 확인하고 직접 수정할 수 있습니다. 기존 투명 PNG는 알파 채널을 유지합니다. 빠진 부분에 **복원**, 남은 배경에 **지우기**로 선을 그린 뒤 **자동 분리 미리보기**를 다시 누르면 기본 모드는 표시를 기준으로 다시 계산하고, Anime과 BiRefNet은 새 결과에 브러시 표시를 다시 적용합니다. 마지막 경계는 브러시로 직접 다듬을 수 있습니다. Ctrl+Z로 되돌립니다.
- **원래 배경 유지 · AI로 빈자리 채우기** · 배경이 있는 원본 그림에서 **배경 채우기 미리보기**를 누르세요. 캐릭터를 아직 분리하지 않았다면 자동으로 분리합니다. 이미 보정한 경우에는 현재 경계를 사용합니다. **배경만 보기**로 결과를 확인하고 **배경 PNG 저장**으로 따로 보관할 수 있습니다.
- 여기서 AI 제작을 시작하면 캐릭터만 파츠로 분리하고 배경은 고정합니다. 앱 미리보기와 GIF에는 배경이 합성됩니다. 독립적인 Cubism 모델과 함께 사용할 배경은 PNG로 저장하세요.
- **이미 배경을 제거한 경우** · 같은 구도의 배경이 있는 원본 파일을 다시 선택하세요. 분리된 파츠의 현재 윤곽으로 원본에서 비울 곳을 결정하므로 캐릭터 위치나 크기가 바뀌었다면 잔상이 생길 수 있습니다.
- **Big-LaMa**는 최초 설치 시 약 206 MB를 받고 이후 로컬에서 주변 무늬를 보고 빈 곳을 추정합니다. 가려진 물체나 글자가 원래대로 재현되지는 않습니다. **간편 채우기**는 추가 모델 없이 OpenCV로 채웁니다. 별도로 갖고 있는 배경은 **다른 배경 이미지 선택**으로 불러오세요.
- **모자 H** · 모자 챙이나 머리핀의 보이는 면만 칠합니다. 표시한 부분은 맨 위에 별도 파츠로 추가됩니다. **모자 · 머리 장식 원본 색 유지**를 선택하면 엔진이 찾은 모자 부분에 원본 색을 반영합니다. 이 경우 자동 리깅 전에 멈춥니다. 겹친 파츠의 표시 여부와 순서를 조정한 뒤 **모델 만들기**를 누르세요.
- **기존 파츠에 배경만 적용** · 분리된 프로젝트에서 배경 이미지 교체 또는 제거를 선택합니다. 다시 리깅하지 않아도 됩니다. 변경 뒤 Ctrl+S로 LMS를 저장하세요.

고정 배경은 미리보기, GIF, PNG와 내보낸 PSD에 들어갑니다. LMS에는 배경이 별도로 저장되며 Cubism 모델에는 포함되지 않습니다. [분리 화면](src/cutout.py)과 [로컬 배경 처리](src/matte.py)는 설치된 이미지 엔진의 OpenCV와 NumPy를 사용합니다. 배경 분리용 추가 모델은 필요하지 않습니다.

## 파츠 사이에 틈이 보일 때

상단 **리깅 설정**에서 분리 수준을 고릅니다. 그림 한 장을 열었을 때는 다음 제작에 적용됩니다. 이미 분리한 프로젝트는 **정리하고 다시 리깅**을 누르면 별도 결과 폴더에 저장합니다. 자동 병합 전 파츠는 결과 폴더의 `unmerged.lms`에 보관합니다.

| 모드 | 인접 파츠 처리 | 1024px 기준 겹침 폭 | 움직임 기본값 |
|---|---|---:|---:|
| Simple | 옷, 얼굴 주변, 머리 장식을 각 그룹 안에서 병합 | 10px | 55% |
| Balanced | 옷과 소품을 보수적으로 병합 | 6px | 75% |
| Advanced | 현재 파츠 유지 | 2px · 맞닿은 경계만 | 100% |

모든 모드와 직접 나누거나 옮긴 파츠에 아래 기본 보정이 자동으로 적용됩니다. 편집용 파츠는 바꾸지 않습니다. 이전에 만든 모델은 다시 리깅해야 반영됩니다.

- **맞닿은 경계 틈 메우기** · 위 파츠의 반투명 가장자리 아래에서 아래 파츠를 불투명하게 채웁니다. 두 파츠의 부드러운 가장자리가 만나면 배경이 얇은 선으로 비치는 문제를 막습니다. 캐릭터 바깥 윤곽과 눈·입·코·눈썹 파츠는 바꾸지 않습니다.
- **분리 결과 다듬기** · AI 분리본을 읽을 때 작은 부스러기를 둘러싼 파츠에 합치고, 잘못 나뉜 경계 픽셀을 색이 맞는 파츠로 옮기고, 보이는 경계를 원본 색에 맞춥니다. 입 레이어에 섞여 들어간 손끝은 얼굴 앞의 손 파츠로 되돌립니다. 예전 작업은 **최근 작업 → 다시 보정**으로 적용하세요.
- **투명 영역 색 채우기** · PSD로 저장할 때 완전히 투명한 픽셀에 가장 가까운 가장자리 색을 넣습니다. 보이는 그림은 같고, Cubism과 PSD2Live의 텍스처 보간에서 검은색이 섞여 생기던 어두운 경계선을 줄입니다.

### 내부 경계 보정

**리깅 설정**의 Simple 또는 Balanced에서 설정하세요. 기존 모델을 열고 **정리하고 다시 리깅**을 누르면 새 결과 폴더가 만들어집니다. Advanced는 아래 보정을 건너뛰고 위의 기본 보정만 적용합니다.

- **경계 보정**은 0~100%, **내부 블렌딩**은 0~12px입니다. 기본값은 70%와 4px입니다. 범위는 1024px 캔버스 기준입니다. 둘 중 하나를 0으로 설정하면 색상과 프레임 틈새 보정이 꺼집니다. 자동 병합과 경계 확장은 별도입니다.
- **원본 선 보호**는 원본의 명암 차이가 큰 선을 보정에서 제외합니다. 자동 연결된 원본이 없으면 같은 구도의 **원본 선택**을 사용하세요. 원본이 없을 때는 색 차이가 작은 경계만 완화합니다. 화면에 보이는 파츠 바깥의 투명도는 바꾸지 않습니다.
- **목 · 어깨 연결 고정**은 상의와 목록상 인접하고 영역이 맞닿은 목, 목 장식, 팔 파츠를 한 덩어리로 합칩니다. 목을 따로 움직이고 싶다면 이 설정을 끄세요. Simple 자체의 자동 병합은 여전히 적용됩니다.
- **모션 틈새 보정**은 정지 그림의 안쪽에서 양쪽이 불투명한 좁은 틈만 프레임별로 채웁니다. 파츠 모션, 일반 모션, 직접 만든 모션과 WAV 립싱크의 미리보기 및 GIF에 적용합니다. Cubism 모델에는 파츠의 색상 보정과 결합, 경계 확장이 반영됩니다. 외부 플레이어에는 프레임별 보정이 적용되지 않습니다.
- **숨은 경계 AI 채우기**는 분리한 프로젝트에서 선택할 수 있습니다. 위 파츠에 완전히 가려진 빈 곳에만 Big-LaMa를 적용합니다. 기본은 근처 색을 연장합니다. 이미 편집한 프로젝트에서는 합친 파츠를 다시 나누려면 먼저 병합 전 파일을 여세요.
- **머리와 몸의 움직임**은 10~100%로 조절합니다. Cubism 리깅은 고개와 몸의 변형 범위를, 미리보기와 GIF는 PSD2Live 모션의 해당 곡선과 호흡을 조절합니다. 눈 깜빡임, 입과 WAV 립싱크는 그대로 둡니다.
- **모션에 배경 추가**는 재생된 화면에서 상단 **배경 합성 → 배경 이미지 추가 · 교체**를 선택하세요. 현재 위치에서 일시정지하며 다시 리깅할 필요가 없습니다. 배경은 캔버스 비율에 맞게 가운데를 기준으로 잘립니다. **배경 제거**로 되돌리고 Ctrl+S로 LMS에 저장할 수 있습니다. GIF에는 현재 배경이 포함됩니다.

## 파츠 합치기

1. 왼쪽에서 이름과 순서를 유지할 기준 파츠를 선택하고 **파츠 합치기**를 누르세요.
2. 함께 움직일 파츠를 여러 개 체크하세요. 숨긴 파츠는 먼저 표시해야 합니다. **선택만 보기**를 끄면 전체 그림에서 합성 순서를 확인할 수 있습니다.
3. 분리 당시의 원본과 파츠 구성이 일치하는 프로젝트에서는 **원본 색 복원**으로 겹친 곳의 잘못된 색을 보정할 수 있습니다. 선택한 파츠의 불투명한 영역에 원본 색을 적용하므로 눈과 머리 경계도 확인하세요.
4. **합치기**를 누르면 현재 불투명도를 반영해 한 파츠로 만듭니다. Ctrl+Z로 취소할 수 있습니다. 원래 파츠를 보관하려면 별도 LMS 파일로 저장하세요. 모션은 다시 리깅한 뒤 확인하세요.

## 모자가 상의에 섞였을 때

새 그림은 **배경 제거 / 모자 → 모자 착용 · 머리 분석 범위 확대**를 켜세요. [머리 영역 보정](src/headroom.py)은 추정된 머리 크기를 기준으로 위쪽 80%, 양옆 48%, 아래쪽 23%까지 원본 범위 안에서 확장합니다. 머리 분석에 더 넓은 영역이 들어가므로 작은 얼굴의 세부 표현은 달라질 수 있습니다. 모자 보호로 직접 칠한 경우에도 이 옵션이 적용됩니다. 분리 후 파츠 확인 단계에서 멈춥니다.

이미 분리한 그림은 다시 생성할 필요 없이 다음 순서로 수정합니다.

1. 왼쪽에서 **topwear**를 선택하고 **파츠 영역 편집**을 누릅니다. 선택한 파츠만 확대해서 보여 줍니다.
2. **SAM 클릭**으로 모자 안쪽을 왼쪽 클릭하고, 옷처럼 빼고 싶은 부분을 오른쪽 클릭합니다. 최대 세 가지 후보 중 하나를 고릅니다.
3. 범위를 직접 제한하려면 **올가미**로 둘러 그린 뒤 **선택 영역만 SAM 재분리**를 누르세요. 선택 주위만 다시 분석하며 결과는 처음 선택한 영역 안으로 제한합니다. **추가**와 **빼기**로 경계를 다듬습니다.
4. 대상 목록에서 **headwear**를 고릅니다. 없다면 **새 파츠**를 선택하고 이름을 headwear로 입력합니다. **선택한 픽셀 이동**을 눌러 적용합니다. 기존 파츠에 합치면 겹치는 부분은 이동한 픽셀이 위에 놓입니다. 원래 좌표를 유지하며 전체를 옮기면 빈 파츠는 없어집니다.
5. 잘못 옮겼다면 Ctrl+Z로 되돌립니다. LMS에 저장하고 모션을 선택해 다시 리깅하세요.

[파츠 편집기](src/part_editor.py)의 수동 도구는 모델 없이 쓸 수 있습니다. [SAM 연동](src/segment.py)은 기본 AI 환경의 Transformers와 [Meta SAM 2.1 Hiera Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny/tree/de431c4043854a71d8101e17995dfe596bf101a5)를 사용합니다. 설치 버튼으로 약 156 MB를 한 번 받고 로컬에서 실행합니다. 선택 후보는 현재 파츠의 픽셀만 분리합니다. 가려져 사라진 부분은 새로 그리지 않습니다.

## 모션과 GIF

- **최근 작업**에서 저장된 모델을 열거나 동일한 파츠의 LMS를 다시 엽니다. 필요 없는 작업은 왼쪽 칸을 선택하고 **선택한 작업 삭제**를 누르면 Windows 휴지통으로 이동합니다. 현재 열려 있는 작업은 삭제할 수 없습니다. 프로젝트와 연결할 수 있도록 결과 폴더를 보관하세요.

  ![열기, 다시 보정, 삭제를 할 수 있는 최근 작업 목록](docs/history.png)

- [모션 목록](src/gallery.py)은 [PSD2Live 출력](src/motion.py)에서 확인된 지원 동작만 보여 줍니다. 파츠를 편집해도 목록이 유지됩니다. 모션을 선택하면 수정한 파츠로 다시 리깅합니다.
- **모션 찾기**에 ‘2초 동안 고개를 두 번 끄덕여 줘’처럼 입력합니다. 기본은 키워드 검색입니다. 포트를 지정하면 일치하는 키워드가 없을 때만 로컬 OpenAI 호환 서버에 문장과 후보를 보내 기존 모션을 선택합니다. 새로운 동작을 생성하지 않습니다.
- 후드와 앞머리의 경계가 확인되면 털 안감과 앞머리가 약간 겹치도록 처리합니다. 리깅용 복사본에서는 후드를 머리 장식으로 분류하고 앞머리 투과 효과를 끕니다.
- 눈이 두 개로 분리되는 그림은 리깅용 복사본에서 좌우 눈을 따로 연결합니다. 큰 홍채가 깜빡인 뒤 잘리는 현상을 줄이기 위해 일반 모션 미리보기와 GIF에서만 홍채와 흰자를 함께 움직입니다. 이 경우 눈꺼풀은 움직이지만 동공만 따로 이동하지 않습니다. 편집용 PSD와 Cubism 내보내기에서는 독립적인 홍채를 유지합니다.
- PSD2Live가 기본 입 모양 변형을 경고하면 대기, 깜빡임, 끄덕임, 도리도리 미리보기와 GIF에서 얼굴에 원래 입선을 합성한 별도 PSD를 사용합니다. 얼굴과 입이 한 개씩 있고 중간에 겹치는 파츠가 없는 경우에 적용합니다. 편집 원본과 Cubism 모델, 말하기 및 립싱크는 그대로 유지합니다.
- **WAV 립싱크**는 [PSD2Live의 bake-lip](src/director.py)을 사용합니다. GIF에는 소리가 포함되지 않습니다.
- [미리보기와 GIF](src/playback.py)는 PSD2Live의 PNG 시퀀스를 사용합니다. 길이와 반복 변경은 Cubism 모델을 수정하지 않습니다. [진행 패널](src/activity.py)에서 분리와 렌더링 상태를 확인할 수 있습니다.

- PSD는 기본 픽셀 레이어와 위치, 표시 상태, 불투명도만 보존합니다. 그룹, 마스크, 효과, 혼합 모드, 벡터, 색상 프로필은 달라질 수 있습니다. 원본은 따로 보관하세요.
- PNG는 정지 합성 이미지입니다. GIF에는 선택한 고정 배경과 반복 횟수가 적용됩니다. 고정 배경이 없으면 어두운 바탕으로 저장합니다.

## 결과 및 문제 해결

- PSD2Live가 눈꺼풀 계산 중 FittedEyeMotion 범위 오류로 멈추면, 간격이 있는 양쪽 눈 파츠를 분리해 리깅만 한 번 다시 시도합니다. 성공한 경우 결과 폴더의 rig-source에 리깅용 PSD가 따로 저장되며 원래 편집용 PSD와 LMS는 유지됩니다.

- 결과는 설치 위치의 results 아래 개별 폴더에 저장됩니다. 기본 설치 위치는 %LOCALAPPDATA%\LayerMotionStudio입니다. 환경 설정 → 일반에서 결과 폴더를 열 수 있습니다. 입력 PNG, 중간 결과, 로그, input.psd와 character.lms가 개인 PC에 남습니다. 작업 도중 다른 파일을 열거나 편집하면 작업을 보호하기 위해 자동 적용을 생략합니다. 이 경우 input.psd를 열고 모델 만들기를 누르세요.
- 엔진은 설치 위치의 engine 폴더에 있습니다. 문제가 발생하면 install.log 또는 결과 폴더의 run.log를 확인한 후 설치 복구를 이용하세요. 외부에 로그를 공유하기 전에 개인 경로를 확인하세요.
- CTRL+O로 PSD, PNG, JPG, WEBP, LMS를 열 수 있습니다. 파츠 추가는 기존 캔버스 크기를 유지합니다. 

## PSD2Live 자동 리깅

AI 제작이 끝나면 같은 결과 폴더에 보정된 character.psd와 Cubism 폴더가 생성됩니다. 편집용 character.cmo3, 실행용 character.moc3와 character.model3.json, 텍스처와 모션 파일을 함께 확인하세요. 실행용 파일을 이동할 때는 폴더 구조를 유지하세요. rigging.log에 표시되는 경고를 확인하고 눈과 입, 머리카락을 검토하세요.

기존의 여러 레이어가 있는 그림도 오른쪽 모델 만들기 또는 내보내기 → 모델 만들기에서 변환할 수 있습니다. PSD2Live는 현재 파츠의 기본 자세에서 리깅과 모션을 새로 만듭니다. 미리보기에서 지정한 모션을 그대로 저장하려면 GIF를 사용하세요. 환경 설정 → AI 설치에서 PSD2Live 편집기를 열어 CMO3를 직접 수정할 수 있습니다.

- 환경 설정 → 외부 도구에서 신뢰하는 별도 See-through 저장소와 전용 Python을 모두 지정하면 그 환경을 우선 사용합니다. 이 경우 모델을 추가 다운로드할 수 있습니다. 경로를 지우면 기본 엔진으로 돌아갑니다. 경로는 개인 설정 파일에만 저장합니다.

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
| [uv 관리형 Python](https://docs.astral.sh/uv/guides/install-python/) · [python-build-standalone](https://github.com/astral-sh/python-build-standalone) | 시스템에 호환 Python이 없을 때 GUI용 Python 3.14 준비 |
| [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/0.8.2/) | Windows x64용 FFmpeg 실행 파일을 별도 설치 |
| [CPython 3.14](https://www.python.org/), [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/), [pip](https://pip.pypa.io/) | Windows GUI 실행, 기본 가상환경과 패키지 설치 |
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

[배포 스크립트](tools/package.py)는 지정한 파일만 모아 `dist/LayerMotionStudio-source.zip`을 만듭니다. 배포 시 LICENSE와 NOTICE 문서를 포함하세요.


소스 ZIP에는 설치 및 연동 코드와 문서를 담습니다. 공개용 쿠마 예제를 제외한 개인 그림과 생성 결과, 외부 프로그램, AI 모델, 개인 설정은 포함하지 않습니다. 설치한 엔진이나 모델을 별도로 배포할 경우에는 각 원본의 라이선스와 고지를 확인하세요.
