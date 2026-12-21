# Image2Live for Live2D

**Make Live2D easy**

**English** · [日本語](README.ja.md) · [한국어](README.ko.md)

Copyright © 2026 [KUMAVINI](https://github.com/KUMAVINI) · [GPL-3.0-only](LICENSE) · [Third-party components and model notices](NOTICE.md) (Korean)

A Windows editor that turns a single illustration into a moving character. See-through separates the parts on your own PC, and PSD2Live handles automatic rigging and motion generation.

The app interface and the screenshots below are currently in Korean. Button names are written as **English** (Korean) so you can find them on screen.

> There is still plenty to polish. I will keep improving usability and automatic rigging quality so that anyone can bring a character to life from one picture.

## Original Kuma and the finished GIF

| Original illustration · PNG | Nod motion · GIF |
|:---:|:---:|
| <img src="src/kuma.png" alt="Original illustration of Kuma in a bear hood" width="410"> | <img src="docs/fresh-nod.gif" alt="Kuma playing the default PSD2Live nod motion" width="410"> |

[Original PNG](src/kuma.png) · [Nod GIF](docs/fresh-nod.gif) · [Installation](#getting-started) · [Settings](#settings) · [Walkthrough](#kuma-walkthrough) · [SAM editing](#separate-only-the-brooch-with-sam) · [License](#license-and-copyright)

## Kuma walkthrough

These screenshots show the current source version. The first two use the **Midnight Ocean** theme and the rest use the default **Monochrome Noir**. A single Kuma PNG was newly separated with See-through, the hood and collar borders were corrected, and the result was rigged with PSD2Live. The menus differ from the old v0.1 release.

### 1. Open a picture

Kuma, the built-in character, is a 1254 × 1254 transparent PNG. You can choose another character with **Open File** (파일 열기) on the left. For this example, click **Remove Background / Hat** (배경 제거 / 모자) at the top to adjust how much of the head is analyzed.

![Kuma illustration as a single part, with automatic and manual start buttons](docs/start.png)

### 2. Set up the background and hat

Kuma already has a transparent background, so nothing needs to be removed. Turn on **Wearing a Hat · Wider Head Analysis** (모자 착용 · 머리 분석 범위 확대), **Keep Original Hat and Head Accessory Colors** (모자 · 머리 장식 원본 색 유지) and **Separate Parts Only · No Automatic Rigging** (파츠 분리만 · 자동 리깅 끄기), then press the start button at the bottom. The hat option widens the analyzed area above and beside the head.

![Background and accessory settings showing the transparent area and the wider head analysis option](docs/cutout.png)

### 3. Separate with AI and check the parts

See-through analyzes the body and face separately and works out the depth and order of the parts. If the original separation is still available, **Recent Work** (최근 작업) → **Correct Again** (다시 보정) skips the AI step.

| Separating face parts | Estimating depth and order |
|:---:|:---:|
| ![Progress while separating Kuma's face parts](docs/fresh-separating.png) | ![Progress while estimating the depth of Kuma's parts](docs/fresh-depth.png) |

This example produced **13 parts**. Use the eye icons in the list on the left to hide the hood and the top in turn. Check that the lower edge of the hood is not stuck to the top and that the neck and back hair are not covered.

![Kuma's separated part list and the combined picture](docs/fresh-parts.png)

### 4. Rig and choose a motion

Press **Create Model** (모델 만들기) and PSD2Live builds the model and loads the idle motion. Check that the clothes do not cover the neck or back hair and that the mouth and eyes look natural.

| Automatic rigging | Idle motion |
|:---:|:---:|
| ![PSD2Live building the model](docs/fresh-rigging.png) | ![The idle motion loaded](docs/fresh-idle.png) |

This example uses **Nod** (끄덕임) with a length of **1.58 seconds** and **5 repeats**. Every default motion the model supports is listed on the right.

![The nod motion with a total playing time of 7.9 seconds](docs/fresh-nod.png)

### 5. Export a GIF

Click **Save GIF** (GIF 저장) at the top, or choose **Export** (내보내기) → **GIF**. Use **Save** (저장) to keep the parts as an LMS file. To edit a motion you made again later, use **Save Key File** (키 파일 저장) or keep the result folder with it.

| Save the current work | Choose a PSD2Live output format |
|:---:|:---:|
| ![Export menu for GIF, PNG, PSD and models](docs/export.png) | ![Live2D, image, video, game and web output formats](docs/formats.png) |

[View the finished GIF again](docs/fresh-nod.gif) · 512 × 512 · 7.9 seconds in total

> This automatic rig produced 10 warnings about mouth shapes and texture placement. The GIF is a preview made from PSD2Live's PNG sequence. Before using the model in Live2D Cubism, open it and check the mouth shapes and part order.

## Separate only the brooch with SAM

This is a **separate editing example** using the same Kuma picture. It is not needed for the GIF above. The same method works whenever an accessory is stuck to a clothing part.

1. Select a part on the left and open **Edit Part Area** (파츠 영역 편집).
2. With **SAM Click** (SAM 클릭), click the bear brooch in the middle of the ribbon. Choose the range you want from the 3 candidates. Right-click places to exclude.

![Three SAM candidates from a single click on the brooch, and the selected area](docs/sam-select.png)

3. Refine the outline with **Separate Selection Again with SAM** (선택 영역만 SAM 재분리). The result stays inside the area you first selected.
4. Choose **+ New Part** (＋ 새 파츠) in the target list, enter **brooch** as the name and press **Move Selected Pixels** (선택한 픽셀 이동). The brooch is added as a new part, and the same pixels are removed from the original part.

| Separated again inside the selection | Part list after the move |
|:---:|:---:|
| ![Only the selected brooch area analyzed again](docs/sam-refine.png) | ![The separated brooch added as its own part](docs/sam-move.png) |

## License and copyright

- **Settings** (환경 설정) → **License** (라이선스) shows the full GPL text, third-party notices and the terms of the default NF4 models you installed.
- **Image2Live's own code** is distributed under [GPL-3.0-only](LICENSE). Please also read the [third-party notices](NOTICE.md) (Korean) and [sources and how they are used](#credits).
- **The Kuma example** is an illustration made with an OpenAI image generation tool. It is used for the app icon, screenshots and GIF. Before distributing results made from another picture, check the terms of that picture and of the models you used.
- **SAM 2.1 Tiny** uses [Meta's Apache-2.0 checkpoint](https://github.com/facebookresearch/sam2#license). The [model file](https://huggingface.co/facebook/sam2.1-hiera-tiny) is an optional install and is not included in the source ZIP. The See-through weights have separate [base model terms](#see-through-code-and-models).
- **Live2D®** is a registered trademark of Live2D Inc. Image2Live is an independent project and is not affiliated with Live2D Inc. [Trademark guidelines](https://www.live2d.jp/en/brand/)

## Getting started

1. On Windows 10/11 x64, download the [latest source ZIP](https://github.com/KUMAVINI/Image2Live-for-live2d/archive/refs/heads/main.zip) and **extract everything** into a writable folder. The first install needs an internet connection plus PowerShell and curl.exe, which come with Windows.
2. Run **start.cmd**. If a compatible Python 3.14 is not available, uv downloads a private copy for your user account. GUI packages go into the project's .venv, and your system Python and PATH are not changed. A desktop shortcut is created.
3. The **AI Setup** (AI 설치) page opens first. Read the model terms, then press **Install AI and Basic Tools** (AI + 기본 도구 한 번에 설치). You can return to this page through **Settings** (환경 설정) → **AI Setup** (AI 설치).

   ![First AI setup page showing the install location, required items and GPU status](docs/install-before.png)

   | Installing · step and elapsed time | Installed |
   |:---:|:---:|
   | ![Progress page during the PyTorch step](docs/install-progress.png) | ![Page with every item marked as installed](docs/install-after.png) |

   - If your system drive is short on space, choose another drive before installing with **Install Location** (설치 위치) → **Change Folder** (폴더 변경) at the top. The AI engine, models, PSD2Live, FFmpeg, SAM, Big-LaMa and your results are stored in that folder. The app restarts, and then you can start the install. The path may contain only English (ASCII) characters.
   - You can also switch locations later with **Change Folder** (폴더 변경). The existing install and work files stay in the old folder. Install again any tools missing from the new location. Choosing the old folder again brings back the earlier install. Theme, path settings and the GUI's Python stay in `%LOCALAPPDATA%\LayerMotionStudio`.
   - **Install Part Separation AI Only** (파츠 분리 AI만 설치) skips PSD2Live and FFmpeg. Open one picture, press **Separate Parts Only** (파츠 분리만), check the background and press **Run Part Separation Only** (파츠 분리만 실행). It stops at part editing without automatic rigging. Save the layers with **Export** (내보내기) → **PSD**, or continue later with **Create Model** (모델 만들기).
   - During background processing, AI separation, rigging or motion generation, **Stop** (작업 중단) stops the work before the next step. Finished files are kept, and temporary files from the interrupted step may remain.
   - With an NVIDIA GPU, the installer first checks the CUDA driver and then tests a PyTorch calculation. It never changes the driver. Update it through the NVIDIA link in the settings if needed. At least 25 GB of free space is recommended on the install drive for the first setup.
   - **Install Basic Tools Only** (기본 도구만 설치) prepares PSD2Live and FFmpeg. Even without an NVIDIA GPU, you can open a layered PSD, rig it and export it.
   - Anime, BiRefNet, Big-LaMa and SAM are installed separately the first time you use those optional features.
4. If the install is interrupted, choose **Try Again** (다시 시도). Valid files are reused. If the problem continues, **Repair Install** (설치 복구) reinstalls the AI packages and rigging tool and checks the model files. If the GUI does not open, run **install.cmd** and read the error message.

## Settings

Click **Settings** (환경 설정) at the bottom left or press **Ctrl + ,** and choose a page on the left. Change as many items as you like, then press **Save** (저장) once at the bottom right. **Close** (닫기) or Esc discards your changes. Install and open-folder buttons act immediately.

![General page with six theme cards and the preview background setting](docs/settings.png)

For a bright interface, choose **Monochrome Paper** (모노크롬 페이퍼) and press **Save** (저장).

![The studio with the Monochrome Paper theme](docs/theme-paper.png)

| Page | What you can do |
|---|---|
| **General** (일반) | Choose a theme card: Monochrome Noir, Monochrome Paper, Deep Emerald, Midnight Ocean, Obsidian Amber or Nebula Aurora. Choose the preview background and open the result folder |
| **AI Setup** (AI 설치) | Check the GPU, driver and free space, install everything, install only the basic tools, repair the install |
| **External Tools** (외부 도구) | Use existing install paths, and choose NF4 or BF16 for models you installed yourself |
| **Motion Search** (모션 검색) | Set the port of an optional local AI server |
| **License** (라이선스) | Read the copyright, full GPL text and terms of the external tools and default models |

## Create from a single image

1. Check the required items in **Settings** (환경 설정) → **AI Setup** (AI 설치). The full AI install prepares Python 3.12, PyTorch for CUDA 12.8, inference packages, PSD2Live 3.15.0, See-through, two NF4 models and the scheduler settings. The models alone are about 5.7 GB, and at least 25 GB of free space is recommended to allow for install caches. You need an NVIDIA GPU with a compatible driver, Windows' curl.exe and an internet connection. Read each model's terms before installing.
2. Press **Open File** (파일 열기) and choose a PNG, JPG or WEBP of a single character. For a file that is already open, choose **Remove Background and Create** (자동 배경 제거 후 제작) or **Correct Background Manually** (배경 직접 보정). Once installed, the default engine is set up to run offline. Front-facing illustrations with a simple background and little overlap work best. The AI estimates the body, face and depth and creates a PSD. The program corrects the separation, rigs it with PSD2Live and plays the idle motion. Depending on the complexity of the picture, parts may be missing or colors may change.
3. **Fine-tuning**
   Select a part in the list or picture and drag it. The eye icon shows or hides it, and the arrows change its order. Double-click a name to rename it. To move parts from the rigged preview, press **Back to Part Editing** (파츠 편집으로 돌아가기). After editing, choosing a motion rigs the character again into a new result folder and plays that motion. Find the new files with **Result Folder** (결과 폴더). Ctrl+Z and Ctrl+Y undo and redo recent edits.
4. **Saving and sharing**
   Ctrl+S saves an LMS project you can edit again. An LMS file contains the original pixels, so be careful when sharing it. Ctrl+E lets you choose Live2D automatic rigging, GIF, PNG or PSD. A GIF uses the settings from the moment saving starts, and you can keep editing while it is saved.

## Edit in one window

Part editing and settings open inside the studio. Background correction and part motion use the normal preview area, with their controls in the right panel. Clicking a top menu closes the open page and moves to that feature. A finished part motion continues in the studio, where you can set its length and repeats, save it and edit its parts. While work is running, the preview shows the current step and elapsed time. The percentage is for the current step, and steps that cannot be measured show **Processing** (처리 중). The back button at the top left returns to the previous page. **Esc** first ends the current selection or preview. Export and recent results appear in the right panel. Opacity, name entry, exit, delete and install confirmations, warnings and errors, file and folder pickers and the external editor use separate windows.

### Restore and erase shortcuts

Ctrl+Z undoes one brush stroke, and Ctrl+Y or Ctrl+Shift+Z redoes it. While drawing, Esc cancels the current stroke or lasso. When you are typing a name or number, the text field's own shortcuts apply.

| Key | Background correction | Part area editing |
|---|---|---|
| B / E | Restore / erase | Add / subtract |
| L | Lasso | Lasso |
| [ / ] | Smaller / larger brush | Smaller / larger brush |
| H | Protect hat | — |
| + / − / 0 | Zoom in / zoom out / fit | — |

## Choose parts and make a motion

In **Part Motion** (파츠 모션) at the top, choose which parts stay fixed and which ones move. It does not analyze how many people or what is in the picture, and it needs no additional AI model. With two or more parts, you can use it without rigging. For a single picture, it first offers **Separate with AI** (AI로 자동 분리) or **Divide Areas Manually** (직접 영역 나누기).

1. Choose one of motions 1–4 on the right.
2. Click a part in the list or picture to add it to that motion. Click again to fix it. Everything starts fixed. **Suggested Arrangement** (추천 배치) sorts head, hair and body by part name.
3. Set the movement, strength and number of cycles for each motion. Changes loop in the preview right away.
4. Press **Finish Motion** (모션 완성하기) to play it in the studio. Save it with **Save GIF** (GIF 저장) or **Export** (내보내기) → **Part Motion Model** (파츠 모션 모델).

![Part motion page previewing Kuma's parts in the suggested arrangement](docs/part-motion.png)

| Setting | Description |
|---|---|
| **Movement** (동작) | Sway, rotate, move up and down, move left and right, breathe, shake |
| **Follow** (함께 따라가기) | Rides on another motion. For example, hair can follow the head while swaying by itself. |
| **Delay Start** (시작 시점 늦추기) | Keeps several motions from starting at the same time. |
| **Soften Joint** (이어진 곳 부드럽게) | Holds the area near the center still and moves more with distance. At 0% the whole part moves by the same amount. |
| **Center** (중심) | The point that stays attached. Drag the circle in the preview or set it with **Set Center** (중심 찍기). |

- Use **Edit** (편집) beside a part, or right-click it, to divide or refine its area (SAM, lasso, brush), merge, rename, hide or delete it. You return with your motion settings kept, and a newly cut part inherits the motion of its original part.
- Settings are kept while the same picture is open. Press **Save Settings** (설정 저장) to use them later. In another picture they apply only to parts with the same name.
- Hidden areas are extended only slightly with nearby colors. Large movements may reveal gaps behind a part.
- The **Live2D ZIP** contains a runtime model, textures and the looping motion. Extract it and open Scene.model3.json. If your viewer does not autoplay, choose the motion in the Idle group. An editable CMO3 is not included. Saving the model uses PSD2Live 3.15.0 and JPype1.
- Results are saved in the part-motions folder of the install location, together with the original parts and settings.

## Make your own motion

After rigging, press **Create Motion** (모션 만들기) on the right. The first time, PSD2Live needs a moment to read the model's parameters and ranges.

### Load the example motion

1. Download the [Kuma greeting key file](docs/kuma-greeting.json), or use `docs/kuma-greeting.json` in the source folder.
2. Choose the JSON in **Create Motion** (모션 만들기) → **Open Key File** (키 파일 열기). Six keys appear, 3 seconds long at 20 FPS.
3. Press **Generate and Play** (모션 생성 후 재생). You can play it again later from **Motion Library** (모션 보관함).

![Keyframe editor for Kuma's greeting with head X set to 15 at 1.9 seconds](docs/fresh-keys.png)

| Time | 0 s | 0.6 s | 1.2 s | 1.9 s | 2.3 s | 3 s |
|---|---:|---:|---:|---:|---:|---:|
| Head X (고개 좌우) | 0 | −15 | 0 | 15 | 12 | 0 |
| Head Y (고개 위아래) | 0 | 3 | −10 | 4 | 2 | 0 |
| Head Z (고개 기울기) | 0 | −7 | 0 | 7 | 5 | 0 |

### Start from scratch

1. A new model's default pose is at 0 seconds. Change the time to 0.5 seconds, set **Head X** (고개 좌우) to 12 and press **Add / Edit Key** (키 추가 / 수정).
2. Enter 1 second and press **Reset Pose** (자세 초기화) → **Add / Edit Key** (키 추가 / 수정) to return to the first pose. The last key sets the total length.
3. Choose linear, smooth, or hold then switch, and press **Generate and Play** (모션 생성 후 재생). Select keys from the graph or the list to edit them. Pressing **Create Motion** (모션 만들기) again while a generated motion is playing opens its keys.
4. **Save Key File** (키 파일 저장) creates a JSON file for editing. In **Motion Library** (모션 보관함) you can open a PSD2Live project, save a selected clip as a template for other models, or record physics and secondary motion into a new clip. Templates and key files are different formats. Supported parameters vary by model.
5. Find the generated project with **Result Folder** (결과 폴더). **Export** (내보내기) → **Convert Model / Video / Image** (모델 / 동영상 / 이미지 변환) uses the original PSD2Live project. To keep the background, length and repeats you see on screen, use **Save GIF** (GIF 저장). MP4, MOV, WebM, APNG and WebP use FFmpeg. If no installed executable is found, the app offers to install it or let you choose one.

![Motion library showing the generated Kuma greeting with the default clips](docs/fresh-library.png)

## Separating the background and hat

If the hood and collar were separated together in earlier work, use **Recent Work** (최근 작업) → **Correct Again** (다시 보정) to process the original separated PSD again, then press **Create Model** (모델 만들기). This is shown only when the AI original and its metadata remain. Manual edits are not carried over to the new version, and the old folder is kept.


Use **Remove Background / Hat** (배경 제거 / 모자) → **Anime / BiRefNet /** **Basic** (기본) → **Preview Automatic Separation** (자동 분리 미리보기) in that order. Change the model and preview again to compare results from the same original. Press **Back to Original** (원본으로) to clear brush marks.

- **Anime** · for anime characters, 1024 input, about 204 MB
- **BiRefNet** · high-resolution borders and translucent areas, 2048 input, about 444 MB
- **Basic** (기본) · uses OpenCV GrabCut without a model download

Models marked with ↓ can be installed from their button after the default AI environment is ready. They then run offline and use the GPU when CUDA is available. Your last choice also applies to the next automatic removal. Images that are already transparent skip removal when you start directly.

**Correct Background Manually** (배경 직접 보정) lets you check the separated area first. You can open the current picture with **Remove Background / Hat** (배경 제거 / 모자) above the canvas. Choosing **Save Character Only as PNG** (캐릭터만 PNG 저장) here saves a transparent PNG without rigging.

- **Remove Background and Create** (자동 배경 제거 후 제작) · Separates the current picture with the method you last chose, then starts AI creation immediately. Transparent PNGs keep their transparency. It stops for you to check if less than 2% or more than 99% of the picture remains.
- **Correct Background Manually** (배경 직접 보정) · Stops before creation once the background is separated. Removed areas appear as a transparent checkerboard. Paint missing parts with **Restore** (복원) and leftover background with **Erase** (지우기). Turn on **Show Removed Area** (제거 영역 표시) to see the removed parts of the original in pink. Pixels that were transparent in the original cannot be restored.
- **Border Threshold** (경계 기준) · The default 50% cuts the AI's translucent border sharply. Move right to remove more background, or left to keep more fine hair. **Original Border** (원래 경계) or 0% uses the soft AI result. The original picture's own transparency is kept.
- **Precise correction** · Zoom up to 16× with the wheel and drag with the wheel button to move. **Fit** (맞춤) shows the whole picture, Ctrl+Z undoes and Ctrl+Y redoes. Apply the correction with the start button at the bottom or **Save Character Only as PNG** (캐릭터만 PNG 저장).
- **Remove Background / Hat** (배경 제거 / 모자) · Opens the original without automatic separation. Choose **Lasso** (올가미), draw around the part to remove and release to erase the inside. **Erase** (지우기) removes only what you paint. When you finish, press the start button at the bottom.
- **Preview Automatic Separation** (자동 분리 미리보기) · Finds the border automatically so you can check and edit it. Transparent PNGs keep their alpha channel. Mark missing parts with **Restore** (복원) and leftover background with **Erase** (지우기), then press **Preview Automatic Separation** (자동 분리 미리보기) again. The basic mode recalculates from your marks, while Anime and BiRefNet apply them to the new result. Refine the final border with the brush. Ctrl+Z undoes.
- **Keep Original Background · Fill Gaps with AI** (원래 배경 유지 · AI로 빈자리 채우기) · For an original picture with a background, press **Preview Background Fill** (배경 채우기 미리보기). If the character is not separated yet, this is done automatically. If you already corrected it, the current border is used. Check the result with **Show Background Only** (배경만 보기) and save it separately with **Save Background PNG** (배경 PNG 저장).
- Starting AI creation from here separates only the character into parts and keeps the background fixed. The background is included in the app preview and GIF. To use it with a standalone Cubism model, save it as a PNG.
- **If you already removed the background** · Choose the original file again, with the same composition and its background. The current outline of the separated parts decides what to clear from the original, so traces may remain if the character has moved or changed size.
- **Big-LaMa** downloads about 206 MB the first time, then runs locally and estimates empty areas from the surrounding pattern. It cannot recreate hidden objects or text as they were. **Simple Fill** (간편 채우기) uses OpenCV without another model. Load a background of your own with **Choose Another Background Image** (다른 배경 이미지 선택).
- **Hat H** (모자 H) · Paint only the visible surface of a hat brim or hairpin. The marked area is added on top as a separate part. **Keep Original Hat and Head Accessory Colors** (모자 · 머리 장식 원본 색 유지) applies the original colors to the hat area the engine found. In this case the work stops before automatic rigging. Adjust the visibility and order of overlapping parts, then press **Create Model** (모델 만들기).
- **Apply Only Background to Existing Parts** (기존 파츠에 배경만 적용) · Replaces or removes the background image in a separated project. No new rigging is needed. Save the LMS with Ctrl+S afterwards.

The fixed background is included in the preview, GIF, PNG and exported PSD. It is stored separately in the LMS and is not included in the Cubism model. The [separation page](src/cutout.py) and [local background processing](src/matte.py) use OpenCV and NumPy from the installed image engine. No additional model is required to separate a background.

## If gaps show between parts

Choose the separation level in **Rigging Settings** (리깅 설정) at the top. With a single picture open, it applies to the next creation. For a separated project, **Clean Up and Rig Again** (정리하고 다시 리깅) saves to a new result folder. The parts from before automatic merging are kept in `unmerged.lms` in the result folder.

| Mode | Neighboring parts | Overlap at 1024px | Default movement |
|---|---|---:|---:|
| Simple | Merges clothes, face surroundings and head accessories within each group | 10px | 55% |
| Balanced | Merges clothes and accessories conservatively | 6px | 75% |
| Advanced | Keeps the current parts | 2px · touching borders only | 100% |

The basic corrections below are applied automatically in every mode, including to parts you divided or moved yourself. Your editable parts are not changed. Existing models must be rigged again.

- **Closing gaps at touching borders** · Fills the lower part opaquely under the translucent edge of the part above. This prevents the background from showing as a thin line where two soft edges meet. The character's outer outline and the eye, mouth, nose and eyebrow parts are not changed.
- **Cleaning up the separation** · When an AI separation is loaded, small specks are merged into the surrounding part, misassigned border pixels are moved to the part with the matching color, and visible borders are matched to the original colors. Fingertips mixed into the mouth layer are returned to the hand part in front of the face. For earlier work, apply this with **Recent Work** (최근 작업) → **Correct Again** (다시 보정).
- **Filling color into transparent areas** · When saving a PSD, fully transparent pixels receive the color of the nearest edge. The visible picture is the same, and this reduces the dark borders caused by black blending in when Cubism and PSD2Live interpolate textures.

### Correcting inner borders

Set these in Simple or Balanced under **Rigging Settings** (리깅 설정). Open an existing model and press **Clean Up and Rig Again** (정리하고 다시 리깅) to create a new result folder. Advanced skips the corrections below and applies only the basic ones above.

- **Border Correction** (경계 보정) ranges from 0–100% and **Inner Blending** (내부 블렌딩) from 0–12px. The defaults are 70% and 4px, based on a 1024px canvas. Setting either to 0 turns off color and frame-gap correction. Automatic merging and border extension are separate.
- **Protect Original Lines** (원본 선 보호) leaves out lines with strong contrast in the original. If no original is linked automatically, use **Choose Original** (원본 선택) with the same composition. Without an original, only borders with small color differences are softened. Transparency outside the visible parts is not changed.
- **Fix Neck and Shoulder Joint** (목 · 어깨 연결 고정) joins neck, neckwear and arm parts to the top when they are next to it in the list and touch it. Turn it off if you want the neck to move separately. Simple's own automatic merging still applies.
- **Motion Gap Correction** (모션 틈새 보정) fills only narrow gaps inside the still picture that have opaque pixels on both sides, frame by frame. It applies to previews and GIFs of part motions, normal motions, your own motions and WAV lip sync. The Cubism model includes the color correction, joining and border extension of the parts. Frame-by-frame correction does not apply in external players.
- **Fill Hidden Borders with AI** (숨은 경계 AI 채우기) is available for separated projects. It uses Big-LaMa only on empty areas completely covered by the part above. By default, nearby colors are extended. To divide merged parts again in an edited project, open the file from before the merge first.
- **Head and Body Movement** (머리와 몸의 움직임) ranges from 10–100%. For Cubism rigging it controls how far the head and body deform. For previews and GIFs it controls the matching curves and breathing in PSD2Live motions. Blinking, the mouth and WAV lip sync are unchanged.
- **To add a background to a motion**, choose **Add Background** (배경 합성) → **Add or Replace Background Image** (배경 이미지 추가 · 교체) at the top while the motion is loaded. It pauses at the current position, and no new rigging is needed. The background is cropped from the center to fit the canvas. Undo it with **Remove Background** (배경 제거), or save it to the LMS with Ctrl+S. The current background is included in GIFs.

## Merge parts

1. On the left, select the part whose name and order you want to keep, then press **Merge Parts** (파츠 합치기).
2. Check the parts that should move together. Show hidden parts first. Turn off **Show Selection Only** (선택만 보기) to check the stacking order in the full picture.
3. In projects that still match the original and its part layout, **Restore Original Colors** (원본 색 복원) can correct wrong colors in overlapping areas. It applies original colors to the opaque area of the selected parts, so check the eye and hair borders too.
4. **Merge** (합치기) makes one part using the current opacity. Ctrl+Z undoes it. Save a separate LMS file if you want to keep the original parts. Rig again before checking motions.

## If a hat is mixed into the top

For a new picture, turn on **Remove Background / Hat** (배경 제거 / 모자) → **Wearing a Hat · Wider Head Analysis** (모자 착용 · 머리 분석 범위 확대). [Head area correction](src/headroom.py) extends the estimated head size by up to 80% above, 48% to each side and 23% below, within the original picture. Because a wider area is analyzed, details in small faces may change. The option also applies when you paint the hat yourself. It stops at the part check after separation.

A picture you already separated can be corrected without generating it again.

1. Select **topwear** on the left and press **Edit Part Area** (파츠 영역 편집). Only the selected part is shown, enlarged.
2. With **SAM Click** (SAM 클릭), left-click inside the hat and right-click areas to leave out, such as clothes. Choose one of up to three candidates.
3. To limit the range yourself, draw around it with **Lasso** (올가미) and press **Separate Selection Again with SAM** (선택 영역만 SAM 재분리). Only the area around the selection is analyzed again, and the result stays inside your first selection. Refine the border with **Add** (추가) and **Subtract** (빼기).
4. Choose **headwear** in the target list. If it is missing, choose **+ New Part** (＋ 새 파츠) and enter headwear as the name. Press **Move Selected Pixels** (선택한 픽셀 이동) to apply. When merging into an existing part, the moved pixels go on top where they overlap. Coordinates are kept, and a part that becomes empty is removed.
5. Undo a wrong move with Ctrl+Z. Save the LMS, then choose a motion to rig again.

The manual tools in the [part editor](src/part_editor.py) work without a model. The [SAM integration](src/segment.py) uses Transformers from the default AI environment and [Meta SAM 2.1 Hiera Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny/tree/de431c4043854a71d8101e17995dfe596bf101a5). The install button downloads about 156 MB once, and it then runs locally. Candidates separate only pixels in the current part. Hidden areas are not redrawn.

## Motions and GIFs

- **Recent Work** (최근 작업) opens saved models or the LMS with the same parts. To remove work you no longer need, check the box on its left and press **Delete Selected Work** (선택한 작업 삭제). It moves to the Windows Recycle Bin. Work that is currently open cannot be deleted. Keep the result folder so projects stay linked.

  ![Recent work list with open, correct again and delete options](docs/history.png)

- The [motion list](src/gallery.py) shows only supported motions found in the [PSD2Live output](src/motion.py). It stays available after you edit parts. Choosing a motion rigs the edited parts again.
- Type something like “nod twice in 2 seconds” in **Find Motion** (모션 찾기), in Korean (‘2초 동안 고개를 두 번 끄덕여 줘’). It searches by keyword by default. If you set a port, the sentence and candidates are sent to a local OpenAI-compatible server only when no keyword matches, and it picks an existing motion. It does not generate new movement.
- When the border between hood and front hair is confirmed, the fur lining and front hair are made to overlap slightly. In the rigging copy, the hood is treated as a head accessory and the front hair's see-through effect is turned off.
- If a picture's eyes are separated into two, the rigging copy connects the left and right eyes individually. To reduce large irises being cut off after a blink, the iris and eye white move together, only in normal motion previews and GIFs. The eyelids still move, but the pupil does not move on its own. The editable PSD and Cubism export keep independent irises.
- If PSD2Live warns about default mouth shapes, idle, blink, nod and shake previews and GIFs use a separate PSD with the original mouth line drawn onto the face. This applies when there is one face and one mouth with no overlapping part between them. The editable original, Cubism model, talking and lip sync are unchanged.
- **WAV Lip Sync** (WAV 립싱크) uses [PSD2Live's bake-lip](src/director.py). GIFs do not contain sound.
- [Previews and GIFs](src/playback.py) use PSD2Live's PNG sequence. Changing length or repeats does not modify the Cubism model. The [progress panel](src/activity.py) shows the state of separation and rendering.

- PSD files keep only basic pixel layers, position, visibility and opacity. Groups, masks, effects, blend modes, vectors and color profiles may change. Keep your original separately.
- PNG is a still, combined image. GIFs include your fixed background and number of repeats. Without a fixed background, they are saved on a dark color.

## Results and troubleshooting

- If PSD2Live stops with a FittedEyeMotion range error while calculating the eyelids, eye parts with a gap between them are split and rigging is tried once more. If it succeeds, the rigging PSD is saved separately in rig-source in the result folder, and your editable PSD and LMS are kept.

- Results are saved in separate folders under results in the install location. The default location is %LOCALAPPDATA%\LayerMotionStudio. Open the result folder from **Settings** (환경 설정) → **General** (일반). The input PNG, intermediate results, logs, input.psd and character.lms stay on your PC. If you open another file or edit while work is running, results are not applied automatically, to protect your work. In that case, open input.psd and press **Create Model** (모델 만들기).
- The engine is in the engine folder of the install location. If something goes wrong, check install.log or run.log in the result folder, then use **Repair Install** (설치 복구). Check logs for personal paths before sharing them.
- Ctrl+O opens PSD, PNG, JPG, WEBP and LMS files. Adding a part keeps the current canvas size.

## PSD2Live automatic rigging

When AI creation finishes, the corrected character.psd and a Cubism folder are created in the same result folder. It contains the editable character.cmo3, the runtime character.moc3 and character.model3.json, textures and motion files. Keep the folder structure when moving the runtime files. Read the warnings in rigging.log and check the eyes, mouth and hair.

You can also convert existing layered pictures with **Create Model** (모델 만들기) on the right or **Export** (내보내기) → **Create Model** (모델 만들기). PSD2Live creates new rigging and motions from the default pose of the current parts. To save a motion exactly as set in the preview, use a GIF. You can open the PSD2Live editor from **Settings** (환경 설정) → **AI Setup** (AI 설치) and edit the CMO3 directly.

- If you set both a separate See-through repository you trust and its own Python in **Settings** (환경 설정) → **External Tools** (외부 도구), that environment is used first. It may download additional models. Clear the paths to return to the default engine. Paths are stored only in your personal settings file.

<a id="credits"></a>
## Sources and how they are used

Image2Live for Live2D joins part separation by [See-through](https://github.com/qingkong151/see-through-live2d) and automatic rigging by [PSD2Live](https://github.com/tsunehimatoi/psd2live) into one workflow. Thank you to the developers of both projects and the model creators.

| Step | Original project and creators | How this app uses it |
|---|---|---|
| 1. Prepare the image | Image2Live for Live2D · [layers.py](src/layers.py), [creation.py](src/creation.py) | Combines the chosen picture or the visible parts on the canvas and saves it as `input.png` in the work folder. |
| 2. Separate parts | [See-through research team](https://arxiv.org/abs/2602.03749) · [source used](https://github.com/qingkong151/see-through-live2d/tree/e4cb250dc69defe6f982168dab684aa461552b5b) | [external.py](src/external.py) runs the original `inference_psd_quantized.py` in a dedicated Python. The default install uses NF4, resolution 1024 and local model paths. |
| 3. Correct parts | Image2Live for Live2D · [creation.py](src/creation.py) | Cleans up empty layers and transparent margins in the `input.psd` made by See-through. For pictures with a transparent background, missing outlines are found by comparing with the original and added as a separate layer. |
| 4. Edit and animate | Image2Live for Live2D · [studio.py](src/studio.py), [motion.py](src/motion.py) | Supports part editing and choosing generated motions. The default rigged preview uses PSD2Live's rendering. |
| 5. Automatic rigging | [tsunehimatoi and PSD2Live contributors](https://github.com/tsunehimatoi/psd2live/graphs/contributors) · [v3.15.0](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0) | [rigging.py](src/rigging.py) passes the corrected `character.psd` to the portable edition's command-line interface. PSD2Live creates the meshes, deformers, parameters, physics and its own motions. |
| 6. Check the result | Image2Live for Live2D · [rigging.py](src/rigging.py) | Checks the `Cubism` folder for the CMO3, MOC3 and files referenced by the model JSON, and checks the MOC3 header. Judge rigging quality from `rigging.log` and the actual model. |

The code written for this project, including the [GUI](src/workspace.py), [install management](src/engine.py), project saving, part correction, preview motions and export integration, is distributed under [GPL-3.0-only](LICENSE). The [Kuma illustration](src/kuma.png) is a character made for this project with an OpenAI image generation tool. The [settings page](src/preferences.py) is based on the menu layout and controls of KUMA Harness.

### See-through code and models

The paper is [*See-through: Single-image Layer Decomposition for Anime Characters*](https://arxiv.org/abs/2602.03749) by Jian Lin, Chengze Li, Haoyun Qin, Kwun Wang Chan, Yanghua Jin, Hanyuan Liu, Stephen Chun Wang Choy and Xueting Liu.

- **Code** is downloaded from [commit e4cb250dc6 of qingkong151/see-through-live2d](https://github.com/qingkong151/see-through-live2d/commit/e4cb250dc69defe6f982168dab684aa461552b5b). See the [Apache-2.0 text](https://github.com/qingkong151/see-through-live2d/blob/e4cb250dc69defe6f982168dab684aa461552b5b/LICENSE) and the [research team repository named in the model notices](https://github.com/shitagaki-lab/see-through).
- **Weights** are two NF4 models released by The See-through Authors, downloaded from the `24yearsold` account on Hugging Face. The copyright notice is **Copyright 2026 The See-through Authors**. Apache-2.0 applies to the research team's contributions, and the terms of the base models also apply. The links below point to the revisions set in the install code.

| Model and source | Role | License and notices |
|---|---|---|
| [LayerDiff 3D NF4](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/tree/96f9311ff449dc86cfaba101ce4dfb4fd4958b80) · 96f9311ff4 | Generates body and face parts and transparent layers | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.2_layerdiff3d_nf4/blob/96f9311ff449dc86cfaba101ce4dfb4fd4958b80/NOTICE) |
| [Marigold Depth NF4](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/tree/e53b344b5aa5beec7c141bd5601decaaff0898c9) · e53b344b5a | Estimates the depth of each part and helps decide layer order | [LICENSE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/LICENSE) · [NOTICE](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) |

The original notices of the two models name the following base models. The default install uses the components contained in the NF4 weights above.

| Base model · creator | Part used | Terms in the original notice |
|---|---|---|
| [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) · Cagliostro Labs | Training base for LayerDiff 3D's UNet, text encoders and tokenizers | CreativeML Open RAIL++-M |
| [Stable Diffusion XL 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) · Stability AI | Base model of Animagine XL | CreativeML Open RAIL++-M |
| [LayerDiffuse](https://huggingface.co/lllyasviel/LayerDiffuse_Diffusers) · Lvmin Zhang | VAE for transparency and UNet attention weights | CreativeML Open RAIL-M |
| [SDXL-VAE-FP16-Fix](https://huggingface.co/madebyollin/sdxl-vae-fp16-fix) · madebyollin | Image encoding and decoding in LayerDiff 3D | MIT |
| [Marigold Depth v1.1](https://huggingface.co/prs-eth/marigold-depth-v1-1) · PRS, ETH Zürich | Training base for the depth UNet, VAE, text encoder and tokenizer | Open RAIL++-M |
| Stable Diffusion 2 · Stability AI and contributors | Base model of Marigold. [See Marigold's notice](https://huggingface.co/24yearsold/seethroughv0.0.1_marigold_nf4/blob/e53b344b5aa5beec7c141bd5601decaaff0898c9/NOTICE) | CreativeML Open RAIL++-M, including the use restrictions in Attachment A |

The [scheduler settings file](https://huggingface.co/frankjoshua/juggernautXL_version6Rundiffusion/blob/main/scheduler/scheduler_config.json) needed for inference comes from `frankjoshua/juggernautXL_version6Rundiffusion`. Only the settings JSON is downloaded from that repository. It uses the default branch at install time, so the file version may differ.

### PSD2Live and Cubism output

The default install downloads `PSD2Live-3.15.0-windows-x64-portable.zip` from the [official Windows x64 portable releases](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.15.0) and checks its SHA-256. It runs `io.github.psd2live.MainKt` in a separate process with the Java runtime included in the portable edition, using a texture atlas size of 2048. Automatic rigging uses this fixed version even if you change the editor path.

PSD2Live as a whole is licensed under [GPL-3.0](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/LICENSE). See the [source of this version](https://github.com/tsunehimatoi/psd2live/tree/v3.15.0) and its [third-party notices](https://github.com/tsunehimatoi/psd2live/blob/v3.15.0/THIRD_PARTY_NOTICES.md) for the terms of each module. This app does not port PSD2Live's MIT modules separately. The public source ZIP also does not include Live2D Cubism Editor or the SDK.

### Install tools and libraries

| Component | Purpose |
|---|---|
| [Python managed by uv](https://docs.astral.sh/uv/guides/install-python/) · [python-build-standalone](https://github.com/astral-sh/python-build-standalone) | Provides Python 3.14 for the GUI when the system has no compatible version |
| [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/0.8.2/) | Separate install of the FFmpeg executable for Windows x64 |
| [CPython 3.14](https://www.python.org/), [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/), [pip](https://pip.pypa.io/) | Windows GUI, basic virtual environment and package install |
| [Pillow 13.0.0](https://pypi.org/project/Pillow/13.0.0/) · MIT-CMU | Layer compositing, image transforms and saving GIF and PNG |
| [psd-tools 1.28.0](https://pypi.org/project/psd-tools/1.28.0/) · MIT | Reading and writing PSD pixel layers in the editor |
| [curl](https://curl.se/), [Astral uv 0.14.0](https://pypi.org/project/uv/0.14.0/) | Downloading installers and models, managing the Python 3.12 inference environment |
| [PyTorch 2.8.0 and torchvision 0.23.0](https://download.pytorch.org/whl/cu128) | GPU inference environment for CUDA 12.8 |

<details>
<summary>Packages and versions installed directly into the See-through environment</summary>

Based on `DEPS` in [engine.py](src/engine.py). This environment is separate from the GUI's [requirements.txt](requirements.txt), so versions of the same package may differ.

[pycocotools 2.0.11](https://pypi.org/project/pycocotools/2.0.11/) · [numpy 2.2.6](https://pypi.org/project/numpy/2.2.6/) · [pillow 12.1.1](https://pypi.org/project/pillow/12.1.1/) · [opencv-python 4.13.0.92](https://pypi.org/project/opencv-python/4.13.0.92/) · [pillow-jxl-plugin 1.3.7](https://pypi.org/project/pillow-jxl-plugin/1.3.7/) · [scipy 1.15.3](https://pypi.org/project/scipy/1.15.3/) · [scikit-learn 1.7.2](https://pypi.org/project/scikit-learn/1.7.2/) · [scikit-image 0.25.2](https://pypi.org/project/scikit-image/0.25.2/) · [einops 0.8.2](https://pypi.org/project/einops/0.8.2/) · [transformers 5.0.0](https://pypi.org/project/transformers/5.0.0/) · [diffusers 0.37.0](https://pypi.org/project/diffusers/0.37.0/) · [huggingface-hub 1.7.2](https://pypi.org/project/huggingface-hub/1.7.2/) · [tokenizers 0.22.2](https://pypi.org/project/tokenizers/0.22.2/) · [accelerate 1.13.0](https://pypi.org/project/accelerate/1.13.0/) · [safetensors 0.7.0](https://pypi.org/project/safetensors/0.7.0/) · [kornia 0.8.2](https://pypi.org/project/kornia/0.8.2/) · [omegaconf 2.3.0](https://pypi.org/project/omegaconf/2.3.0/) · [natsort 8.4.0](https://pypi.org/project/natsort/8.4.0/) · [termcolor 3.3.0](https://pypi.org/project/termcolor/3.3.0/) · [pyyaml 6.0.3](https://pypi.org/project/pyyaml/6.0.3/) · [psd-tools (composite) 1.14.2](https://pypi.org/project/psd-tools/1.14.2/) · [tqdm 4.67.3](https://pypi.org/project/tqdm/4.67.3/) · [bitsandbytes 0.49.2](https://pypi.org/project/bitsandbytes/0.49.2/) · [matplotlib 3.9.4](https://pypi.org/project/matplotlib/3.9.4/)

</details>

## Checks and distribution

Run these in PowerShell from the project root. The tests simulate calls to external programs.

| Path | Purpose |
|---|---|
| [src/](src/) | GUI, motion, AI inference and rigging integration |
| [tests/](tests/) | Run, editing and export tests |
| [tools/](tools/) | Creates the source ZIP |
| `dist/` | Output folder for the ZIP |
| `docs/screenshots/`, `logs/` | Local screenshots and development logs. Not included in the public ZIP. |

~~~powershell
.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.venv\Scripts\python.exe -X utf8 tools\package.py
~~~

The [distribution script](tools/package.py) collects only the listed files into `dist/LayerMotionStudio-source.zip`. Include LICENSE and NOTICE.md when distributing.


The source ZIP contains the install and integration code and documentation. Except for the public Kuma example, it does not contain personal pictures or results, external programs, AI models or personal settings. If you distribute an installed engine or model separately, check the license and notices of each original.
