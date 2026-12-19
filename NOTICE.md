# 배포 전 확인 사항

Image2Live for Live2D의 자체 소스와 예제 코드는 GNU General Public License version 3 only (SPDX-License-Identifier: GPL-3.0-only)로 배포합니다. 사용, 수정, 재배포 조건과 보증 부인 조항은 [LICENSE](LICENSE)를 참조하세요. 외부 프로그램과 모델은 각자의 이용 조건을 따릅니다. 사용자가 가져온 그림과 프로젝트에 이 소스의 라이선스를 일괄 부여하지 않습니다.

## 기본 실행 환경

설치 프로그램은 다음 패키지를 독립 가상환경에 설치합니다. 소스 ZIP에는 Python, 패키지 바이너리, 외부 프로젝트 코드, 폰트, 모델 가중치 또는 사용자 작업물을 포함하지 않습니다. 실행 파일로 묶어 재배포할 때는 포함되는 버전별 라이선스와 고지문을 별도로 확인하세요.

- [Python 및 Tkinter](https://docs.python.org/3/license.html)
- [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) / MIT-CMU
- [psd-tools](https://github.com/psd-tools/psd-tools/blob/main/LICENSE) / MIT
- 간접 의존성은 설치 버전에 따라 달라지므로 배포 시 실제 환경도 확인하세요.

## 선택 도구

- [PSD2Live v3.15.0](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0)의 공식 Windows x64 포터블판을 설치 시 별도 다운로드해 자동 리깅과 Cubism 출력에 사용합니다. 프로그램 전체는 [GPL-3.0](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/LICENSE)이며 개별 모듈, 제3자 구성 요소와 관련된 고지는 [원본 소스](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0) 및 [THIRD_PARTY_NOTICES](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/THIRD_PARTY_NOTICES.md)를 확인하세요. 본 소스 ZIP에 해당 바이너리를 재배포하지 않습니다.
- [See-through](https://github.com/qingkong151/see-through-live2d)는 사용자가 설치를 선택하면 원본 저장소를 내려받아 별도 Python 프로세스로 실행합니다. 코드는 [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0)입니다. 소스 ZIP에는 포함하지 않습니다.
- [LayerDiff3D NF4](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4)와 [Marigold NF4](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4)는 각각 기반 모델의 Open RAIL 계열 이용 제한도 적용됩니다. 개별 저장소의 LICENSE, NOTICE 및 모델 카드를 확인하세요. 추론에는 [별도 스케줄러 설정](https://huggingface.co/frankjoshua/juggernautXL_version6Rundiffusion/tree/main/scheduler)도 사용합니다. 엔진과 캐시 폴더는 공개 소스 패키지와 분리하세요.
- [Live2D 상표 안내](https://help.live2d.com/en/other/other_23/)와 [GPLv3 제5조](https://www.gnu.org/licenses/gpl-3.0.html#section5)를 참고하세요. 외부 프로그램과 분리하는 설계만으로 구체적인 법적 판단이 확정되지는 않습니다.

[쿠마 샘플](src/kuma.png)은 OpenAI 이미지 생성 도구를 사용해 제작했습니다. 앱 아이콘, 실행 화면 및 [예제 GIF](docs/kuma-hood-nod.gif)에 이 샘플을 사용했습니다. 사용자 입력 이미지, 모델과 출력물의 권리 및 공개 가능 여부는 배포자가 별도로 확인해야 합니다.
