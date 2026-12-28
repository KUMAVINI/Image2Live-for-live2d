# Image2Live for Live2D · Licenses and Sources

**English** · [한국어](NOTICE.ko.md)

Copyright © 2026 KUMAVINI · [Image2Live source repository](https://github.com/KUMAVINI/Image2Live-for-live2d)

The notice above applies to Image2Live's own code contributed by KUMAVINI. Copyright in external projects, model weights, trademarks and the pictures you load belongs to their respective owners.

Image2Live for Live2D's own source and example code are distributed under the GNU General Public License version 3 only (SPDX-License-Identifier: GPL-3.0-only). See [LICENSE](LICENSE) for the terms of use, modification and redistribution and for the disclaimer of warranty. External programs and models follow their own terms. The license of this source is not applied as a whole to pictures and projects you bring in.

## Part motion model export

[JPype1 1.8.1](https://pypi.org/project/jpype1/1.8.1/) is a library that connects Python and the JVM, provided under Apache-2.0. Part Motion runs in a separate worker process and calls the model data structures and Cubism export code of the [PSD2Live 3.15.0](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0) that the user installed. The runtime model is built from the mesh coordinates, keyforms, motion curves and images calculated by Image2Live. The library and external tools are not included in the source ZIP.

## Use and redistribution

- The app's own code may be run, modified and redistributed under version 3 of the GPL, and is provided without warranty to the extent permitted by law. When you distribute the original or a modified version, keep the copyright, license and no-warranty notices and the full GPL text. If you change it, state that you changed it and the date, and apply the same terms to the whole work covered by the GPL. If you distribute executables, you must also provide the corresponding source under [section 6 of the GPL](LICENSE).
- Working locally does not by itself require you to publish personal projects or results. Check separately the terms of the original images, characters, code and models included in your output.
- The installer downloads components directly from external servers when it runs. If you redistribute an install folder or a model separately from this repository's source ZIP, check the original text and notices of that version.

## Basic runtime environment

The installer places the following packages in a separate virtual environment. The source ZIP does not include Python, package binaries, code of external projects, fonts, model weights or user work. If you bundle them into an executable for redistribution, check the license and notices of each included version separately.

- [Astral uv 0.14.0](https://pypi.org/project/uv/0.14.0/) · [License](https://github.com/astral-sh/uv/tree/0.14.0). If no compatible Python is found, uv is installed from the wheel for Windows x64 and prepares a separate Python environment from the [python-build-standalone](https://github.com/astral-sh/python-build-standalone) distribution. The terms of Python and its bundled libraries follow the notices of that distribution.
- [Python](https://docs.python.org/3/license.html)
- [Qt for Python · PySide6 Essentials 6.12.1](https://pypi.org/project/PySide6-Essentials/6.12.1/) and Shiboken6 · Used for the user interface. You can choose LGPL-3.0, GPL-2.0, GPL-3.0 or a commercial license. See the [Qt licensing information](https://doc.qt.io/qtforpython-6/licenses.html) for the terms of the included Qt modules and third-party components.
- [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) / MIT-CMU
- [psd-tools](https://github.com/psd-tools/psd-tools/blob/main/LICENSE) / MIT
- [NumPy](https://numpy.org/doc/stable/license.html) · Used to calculate part borders and opacity. The core code is BSD-3-Clause, and individual terms apply to components included in the distributed package.
- Indirect dependencies vary with the installed versions, so check the actual environment as well when distributing.

## Background removal and area selection

- [SkyTNT Anime Segmentation weights](https://huggingface.co/skytnt/anime-seg/tree/493cb60893f47441b26ec4fb9a306bce9e342982) · Apache-2.0. Downloaded with the AI install, together with the [ISNet implementation](https://github.com/SkyTNT/anime-segmentation/blob/55d874013a2811cdf59c365059174c7823acf5b4/model/isnet.py).
- [ZhengPeng7 BiRefNet HR-Matting](https://huggingface.co/ZhengPeng7/BiRefNet_HR-matting/tree/235c7cfcaf922db398d9ef61365f7709dea159f0) · MIT. The weights, model implementation, configuration files and [timm](https://github.com/huggingface/pytorch-image-models/tree/v1.0.22) are an optional install. The external code and weights of the two background models are not included in the source ZIP.
- [LaMa](https://github.com/advimman/lama) · [Original code under Apache-2.0](https://github.com/advimman/lama/blob/main/LICENSE). To estimate the background hidden by the character, the [Big-LaMa TorchScript file distributed by Sanster](https://github.com/Sanster/models/releases/tag/add_big_lama) is an optional install. The model file is not included in the source ZIP.
- [OpenCV 4.13.0](https://opencv.org/license/) · Apache-2.0. OpenCV from the basic image engine separates the foreground with GrabCut and fills the background hidden by the character with surrounding pixels. See the [opencv-python notices](https://github.com/opencv/opencv-python#licensing) for the terms of the Python package and its included components.
- [Meta SAM 2.1 Hiera Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny/tree/de431c4043854a71d8101e17995dfe596bf101a5) · [Apache-2.0](https://github.com/facebookresearch/sam2/blob/main/LICENSE) applies to the checkpoint. See [Meta's license information](https://github.com/facebookresearch/sam2#license) and the [model card](https://huggingface.co/facebook/sam2.1-hiera-tiny). The configuration files and model.safetensors are downloaded with the AI install. Meta's demo UI and demo assets are not included.
- [Hugging Face Transformers 5.0.0](https://github.com/huggingface/transformers/blob/v5.0.0/LICENSE) · Apache-2.0. It processes point and box input for SAM and generates the selection mask. Once the model is installed, images are processed in a local process.
- [lbpcascade_animeface](https://github.com/nagadomi/lbpcascade_animeface/blob/4433ab1ae1166ea75acfe99eb0f18709dac329a0/lbpcascade_animeface.xml) · MIT, Copyright (C) 2011 nagadomi. OpenCV finds anime faces with it to count the characters in a picture. It is included unchanged as [src/animeface.xml](src/animeface.xml), which contains the full license text.
- Except for animeface.xml, the components and weights above are not included in the app's source ZIP. If you bundle and distribute them separately, check each component's license, copyright notice, list of changes and any applicable NOTICE.

## Terms of the default NF4 models

Copyright 2026 The See-through Authors

The default models are installed together with the LICENSE and NOTICE of the fixed revisions below. The parts contributed by the research team are under Apache-2.0, and the use restrictions of the base models also apply. Check Attachment A of each original text, including for local use. If you redistribute a model or a derivative model, or let third parties use it remotely, you must pass the model notices and use restrictions on to those users and include them as enforceable terms in the agreement that applies.

| Model | Main terms | Original text of the installed revision |
|---|---|---|
| LayerDiff 3D NF4 | Apache-2.0, CreativeML Open RAIL++-M, CreativeML Open RAIL-M, MIT | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/NOTICE) |
| Marigold Depth NF4 | Apache-2.0, Open RAIL++-M, CreativeML Open RAIL++-M | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) |

## External tools

- [FFmpeg](https://ffmpeg.org/legal.html) · An already installed executable is used first. If there is none, the FFmpeg 9.0.2 essentials build by [Gyan](https://www.gyan.dev/ffmpeg/builds/) is downloaded separately from the [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/0.8.2/) wheel for Windows x64. The license shown by the executable of this build is GPL-3.0-or-later. The terms of other builds depend on their configuration. See the [FFmpeg source](https://ffmpeg.org/releases/) and the notices of the distributor you choose. The Image2Live source ZIP does not include the executable or codecs.
- The official Windows x64 portable edition of [PSD2Live v3.15.0](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0) is downloaded separately during install and used for automatic rigging and Cubism output. The program as a whole is under [GPL-3.0](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/LICENSE). See the [original source](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0) and [THIRD_PARTY_NOTICES](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/THIRD_PARTY_NOTICES.md) for notices about individual modules and third-party components. This source ZIP does not redistribute those binaries.
- [See-through](https://github.com/qingkong151/see-through-live2d) is downloaded from its original repository when the user chooses to install it, and runs as a separate Python process. The code is under [Apache 2.0](https://github.com/qingkong151/see-through-live2d/blob/e4cb250dc69defe6f982168dab684aa461552b5b/LICENSE). In the mode for characters wearing a hat, the call that calculates the head analysis area is replaced at run time. The installed original files are not modified. It is not included in the source ZIP.
- Inference also uses a [separate scheduler configuration](https://huggingface.co/frankjoshua/juggernautXL_version6Rundiffusion/tree/main/scheduler). Keep the engine and cache folders apart from the public source package.

## Trademarks and sample images

Live2D® and the Live2D logo are registered trademarks of Live2D Inc. This project uses the trademark to describe its output in the Live2D Cubism format. It is not an official product of Live2D Inc. and has no affiliation with or sponsorship from the company. See the [official Live2D trademark guidelines](https://www.live2d.jp/en/brand/).

The [Kuma sample](src/kuma.png) was made with an OpenAI image generation tool. The app icon, the app screens, the [greeting GIF](docs/kuma-greeting.gif) and the [nod GIF](docs/fresh-nod.gif) use this sample. The SAM selection screens are an example of selecting the brooch in the same Kuma original. The source code license stated in this document does not by itself grant separate permission to use the Kuma artwork or trademarks. The distributor must check separately the rights in user input images, models and output, and whether they may be published.
