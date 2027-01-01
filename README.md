# Image2Live for Live2D

**Make Live2D easy**

**English** · [日本語](README.ja.md) · [한국어](README.ko.md)

Copyright © 2026 [KUMAVINI](https://github.com/KUMAVINI) · [GPL-3.0-only](LICENSE) · [Third-party components and model notices](NOTICE.md)

A Windows editor that turns a single illustration into a moving character. See-through separates the parts on your own PC, and PSD2Live handles automatic rigging and motion generation.

The app is available in English, Japanese and Korean. It starts in your Windows display language, and you can change it under **Settings** → **General** → **Language**. The screenshots below show the Korean interface.

> There is still plenty to polish. I will keep improving usability and automatic rigging quality so that anyone can bring a character to life from one picture.

## Original Kuma and the finished GIF

| Original illustration · PNG | Nod motion · GIF |
|:---:|:---:|
| <img src="src/kuma.png" alt="Original illustration of Kuma in a bear hood" width="410"> | <img src="docs/fresh-nod.gif" alt="Kuma playing the default PSD2Live nod motion" width="410"> |

[Original PNG](src/kuma.png) · [Nod GIF](docs/fresh-nod.gif) · [Installation](#getting-started) · [Settings](#settings) · [Walkthrough](#kuma-walkthrough) · [SAM editing](#separate-only-the-brooch-with-sam) · [License](#license-and-copyright)

## Kuma walkthrough

These screenshots show the current source version. The first two use the **Midnight Ocean** theme and the rest use the default **Monochrome Noir**. A single Kuma PNG was newly separated with See-through, the hood and collar borders were corrected, and the result was rigged with PSD2Live. The menus differ from the old v0.1 release.

### 1. Open a picture

Kuma, the built-in character, is a 1254 × 1254 transparent PNG. You can choose another character with **Open File** on the left. For this example, click **Background / Hat** at the top to adjust how much of the head is analyzed.

![Kuma illustration as a single part, with automatic and manual start buttons](docs/start.png)

### 2. Set up the background and hat

Kuma already has a transparent background, so nothing needs to be removed. Turn on **Wearing a hat · wider head analysis**, **Keep hat and hair accessory colors** and **Separate only · no rigging**, then press the start button at the bottom. The hat option widens the analyzed area above and beside the head.

![Background and accessory settings showing the transparent area and the wider head analysis option](docs/cutout.png)

### 3. Separate with AI and check the parts

See-through analyzes the body and face separately and works out the depth and order of the parts. If the original separation is still available, **Recent Work** → **Correct Again** skips the AI step.

| Separating face parts | Estimating depth and order |
|:---:|:---:|
| ![Progress while separating Kuma's face parts](docs/fresh-separating.png) | ![Progress while estimating the depth of Kuma's parts](docs/fresh-depth.png) |

This example produced **13 parts**. Use the eye icons in the list on the left to hide the hood and the top in turn. Check that the lower edge of the hood is not stuck to the top and that the neck and back hair are not covered.

![Kuma's separated part list and the combined picture](docs/fresh-parts.png)

### 4. Rig and choose a motion

Press **Create Model** and PSD2Live builds the model and loads the idle motion. Check that the clothes do not cover the neck or back hair and that the mouth and eyes look natural.

| Automatic rigging | Idle motion |
|:---:|:---:|
| ![PSD2Live building the model](docs/fresh-rigging.png) | ![The idle motion loaded](docs/fresh-idle.png) |

This example uses **Nod** with a length of **1.58 seconds** and **5 repeats**. Every default motion the model supports is listed on the right.

![The nod motion with a total playing time of 7.9 seconds](docs/fresh-nod.png)

### 5. Export a GIF

Click **Save GIF** at the top, or choose **Export** → **GIF**. For a sharper picture or a clear background, choose **Export** → **WebP**. Use **Save** to keep the parts as an LMS file. To edit a motion you made again later, use **Save Key File** or keep the result folder with it.

| Save the current work | Choose a PSD2Live output format |
|:---:|:---:|
| ![Export menu for GIF, PNG, PSD and models](docs/export.png) | ![Live2D, image, video, game and web output formats](docs/formats.png) |

[View the finished GIF again](docs/fresh-nod.gif) · 512 × 512 · 7.9 seconds in total

> This automatic rig produced 10 warnings about mouth shapes and texture placement. The GIF is a preview made from PSD2Live's PNG sequence. Before using the model in Live2D Cubism, open it and check the mouth shapes and part order.

## Separate only the brooch with SAM

This is a **separate editing example** using the same Kuma picture. It is not needed for the GIF above. The same method works whenever an accessory is stuck to a clothing part.

1. Select a part on the left and open **Edit Part Area**.
2. With **SAM Click**, click the bear brooch in the middle of the ribbon. Choose the range you want from the 3 candidates. Right-click places to exclude.

![Three SAM candidates from a single click on the brooch, and the selected area](docs/sam-select.png)

3. Refine the outline with **Refine Selection with SAM**. The result stays inside the area you first selected.
4. Choose **+ New Part** in the target list, enter **brooch** as the name and press **Move Selected Pixels**. The brooch is added as a new part, and the same pixels are removed from the original part.

| Separated again inside the selection | Part list after the move |
|:---:|:---:|
| ![Only the selected brooch area analyzed again](docs/sam-refine.png) | ![The separated brooch added as its own part](docs/sam-move.png) |

## License and copyright

- **Settings** → **License** shows the full GPL text, third-party notices and the terms of the default NF4 models you installed.
- **Image2Live's own code** is distributed under [GPL-3.0-only](LICENSE). Please also read the [third-party notices](NOTICE.md) and [sources and how they are used](#credits).
- **The Kuma example** is an illustration made with an OpenAI image generation tool. It is used for the app icon, screenshots and GIF. Before distributing results made from another picture, check the terms of that picture and of the models you used.
- **SAM 2.1 Tiny** uses [Meta's Apache-2.0 checkpoint](https://github.com/facebookresearch/sam2#license). The [model file](https://huggingface.co/facebook/sam2.1-hiera-tiny) is downloaded with the AI install and is not included in the source ZIP. The See-through weights have separate [base model terms](#see-through-code-and-models).
- **Live2D®** is a registered trademark of Live2D Inc. Image2Live is an independent project and is not affiliated with Live2D Inc. [Trademark guidelines](https://www.live2d.jp/en/brand/)

## Getting started

1. On Windows 10/11 x64, download the ZIP of the [latest release](https://github.com/KUMAVINI/Image2Live-for-live2d/releases/latest) and **extract everything** into a writable folder. The first install needs an internet connection plus PowerShell and curl.exe, which come with Windows.
2. Run **start.cmd**. If a compatible Python 3.14 is not available, uv downloads a private copy for your user account. GUI packages go into the project's .venv, and your system Python and PATH are not changed. A desktop shortcut is created.
3. The **AI Setup** page opens first. Read the model terms, then press **Install AI + Basic Tools**. You can return to this page through **Settings** → **AI Setup**.

   ![First AI setup page showing the install location, required items and GPU status](docs/install-before.png)

   | Installing · step and elapsed time | Installed |
   |:---:|:---:|
   | ![Progress page during the PyTorch step](docs/install-progress.png) | ![Page with every item marked as installed](docs/install-after.png) |

   - If your system drive is short on space, choose another drive before installing with **Install location** → **Change Folder** at the top. The AI engine, models, PSD2Live, FFmpeg, SAM, Big-LaMa and your results are stored in that folder. The app restarts, and then you can start the install. The path may contain only English (ASCII) characters.
   - You can also switch locations later with **Change Folder**. The existing install and work files stay in the old folder. Install again any tools missing from the new location. Choosing the old folder again brings back the earlier install. Theme, path settings and the GUI's Python stay in `%LOCALAPPDATA%\Image2Live`. A PC that was set up with version 2.5 or earlier keeps using the folder under its old name, `LayerMotionStudio`.
   - **Install Separation AI Only** skips PSD2Live and FFmpeg. Open one picture and press **Separate Only**. The background is removed, the picture is split into parts, and it stops at part editing without automatic rigging. Save the layers with **Export** → **PSD**, or continue later with **Create Model**.
   - During background processing, AI separation, rigging or motion generation, **Stop** stops the work before the next step. Finished files are kept, and temporary files from the interrupted step may remain.
   - With an NVIDIA GPU, the installer first checks the CUDA driver and then tests a PyTorch calculation. It never changes the driver. Update it through the NVIDIA link in the settings if needed. At least 25 GB of free space is recommended on the install drive for the first setup. The install stops before downloading if the drive clearly cannot hold it. If Windows lacks the Visual C++ runtime, the copy that came with the app is used. A GPU with 8 GB of memory or more is recommended. Tested on an RTX 5070 12 GB.
   - **Install Basic Tools Only** prepares PSD2Live and FFmpeg. Even without an NVIDIA GPU, you can open a layered PSD, rig it and export it.
   - The Anime model that removes backgrounds (204 MB) and SAM 2.1 Tiny (156 MB), which tells people and parts apart, are installed together with the AI. BiRefNet and Big-LaMa are installed separately the first time you use those features.
4. If the install is interrupted, choose **Try Again**. Valid files are reused, and large files go on from where the download stopped. If the problem continues, **Repair Install** reinstalls the AI packages and rigging tool and checks the model files. If the GUI does not open, run **install.cmd** and read the error message.
5. To move to a new version, extract the new ZIP into a **new folder** and run its **start.cmd**. The desktop shortcut then opens the new version. The installed AI and your works carry over. You can delete the folder of the old version unless you saved files of your own in it.

## Settings

Click **Settings** at the bottom left or press **Ctrl + ,** and choose a page on the left. Change as many items as you like, then press **Save** once at the bottom right. **Close** or Esc discards your changes. Install and open-folder buttons act immediately.

![General page with six theme cards and the preview background setting](docs/settings.png)

For a bright interface, choose **Monochrome Paper** and press **Save**.

![The studio with the Monochrome Paper theme](docs/theme-paper.png)

| Page | What you can do |
|---|---|
| **General** | Choose a theme card: Monochrome Noir, Monochrome Paper, Deep Emerald, Midnight Ocean, Obsidian Amber or Nebula Aurora. Choose the interface language and the preview backdrop, open the result folder, check the storage and clear previews |
| **AI Setup** | Check the GPU, driver and free space, install everything, install only the basic tools, repair the install |
| **External Tools** | Use existing install paths, and choose NF4 or BF16 for models you installed yourself |
| **License** | Read the copyright, full GPL text and terms of the external tools and default models |

## Create from a single image

1. Check the required items in **Settings** → **AI Setup**. The full AI install prepares Python 3.12, PyTorch for CUDA 12.8, inference packages, PSD2Live 3.15.0, See-through, two NF4 models and the scheduler settings. The models alone are about 5.7 GB, and at least 25 GB of free space is recommended to allow for install caches. You need an NVIDIA GPU with a compatible driver, Windows' curl.exe and an internet connection. Read each model's terms before installing.
2. Drop a PNG, JPG or WEBP of a character on the window. You can also choose it with **Open File**, or paste a copied picture with Ctrl+V. Pictures with [other people](#pictures-with-other-people) work too. For a file that is already open, choose **Remove Background and Create** or **Fix Background**. Once installed, the default engine is set up to run offline. Front-facing illustrations with a simple background and little overlap work best. The AI estimates the body, face and depth and creates a PSD. The program corrects the separation, rigs it with PSD2Live and plays the idle motion. Depending on the complexity of the picture, parts may be missing or colors may change.
3. **Fine-tuning**
   Select a part in the list or picture and drag it. The eye icon shows or hides it, and the arrows change its order. Double-click a name to rename it. To move parts from the rigged preview, press **Back to Part Editing**. After editing, choosing a motion rigs the character again into a new result folder and plays that motion. Find the new files with **Result Folder**. Ctrl+Z and Ctrl+Y undo and redo recent edits.
4. **Saving and sharing**
   Ctrl+S saves an LMS project you can edit again. An LMS file contains the original pixels, so be careful when sharing it. Ctrl+E lets you choose Live2D automatic rigging, GIF, PNG or PSD. A GIF uses the settings from the moment saving starts, and you can keep editing while it is saved.

## Edit in one window

Part editing and settings open inside the studio. Background correction and part motion use the normal preview area, with their controls in the right panel. Clicking a top menu closes the open page and moves to that feature. A finished part motion continues in the studio, where you can set its length and repeats, save it and edit its parts. While work is running, the preview shows the current step and elapsed time. The percentage is for the current step, and steps that cannot be measured show **Working**. The back button at the top left returns to the previous page. **Esc** first ends the current selection or preview. Export and recent results appear in the right panel. Opacity, name entry, exit, delete and install confirmations, warnings and errors, file and folder pickers and the external editor use separate windows.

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

In **Part Motion** at the top, choose which parts stay fixed and which ones move. It does not analyze how many people or what is in the picture, and it needs no additional AI model. With two or more parts, you can use it without rigging. For a single picture, it first offers **Separate with AI** or **Divide Manually**.

1. **Pick a mood**: Calm breathing, Gentle breeze, Head tilt, Happy bounce, Dozing off or Shivering. An AI-separated picture starts moving as soon as the page opens.
2. **Change one place**: Click a place in the picture, then pick a movement or **Fixed**. The head, hair and body are each picked as one, and joined parts move along.
3. **Adjust everything**: Make the whole motion smaller, bigger, slower or faster. **Ctrl+Z** undoes a change.
4. Press **Finish Motion** to play it in the studio. Save it with **Save GIF** or **Export** → **Part Motion Model**.

![Easy view of the part motion page with Kuma's whole head chosen](docs/part-motion.png)

For finer control, press **Detailed**. **What moves** lists the places that move now by name, such as Whole head, Hair and Body. Choose one, then click a part to make it move along, or click it again to fix it. To move parts on their own, press **＋ New Motion** and click them. **Suggest** sorts head, hair and body by part name.

| Setting | Description |
|---|---|
| **Movement** | Sway, rotate, move up and down, move left and right, breathe, shake |
| **Follow** | Rides on another motion. For example, hair can follow the head while swaying by itself. |
| **Delay start** | Keeps several motions from starting at the same time. |
| **Soften joint** | Holds the area near the center still and moves more with distance. At 0% the whole part moves by the same amount. |
| **Center** | The point that stays attached. Drag the circle in the preview or set it with **Set Center**. |

- Use **Edit** beside a part, or right-click it, to divide or refine its area (SAM, lasso, brush), merge, rename, hide or delete it. You return with your motion settings kept, and a newly cut part inherits the motion of its original part.
- Settings are kept while the same picture is open. Press **Save Settings** to use them later. In another picture they apply only to parts with the same name.
- Hidden areas are extended only slightly with nearby colors. Large movements may reveal gaps behind a part.
- The **Live2D ZIP** contains a runtime model, textures and the looping motion. Extract it and open Scene.model3.json. If your viewer does not autoplay, choose the motion in the Idle group. An editable CMO3 is not included. Saving the model uses PSD2Live 3.15.0 and JPype1.
- Results are saved in the part-motions folder of the install location, together with the original parts and settings.

## Make your own motion

After rigging, press **Create Motion** on the right. The first time, loading the character takes a few seconds.

1. Pick a motion under **Start from** on the left and your character moves right away. Save it as it is if you like it, or choose **Blank** to start from scratch.
2. Drag the character itself to pose it: head, eyes, mouth and body, and also the arms on full-body models whose arms are separate parts. The knob above the head tilts it. Double-click a part to reset it.
3. Choose one of 12 expressions under **Expression**, such as Smile, Surprised or Bashful. For fine adjustments use the sliders below.
4. Press **＋ Next pose** and drag again to carry the movement on. Poses are recorded as you change them, so there is nothing to add by hand.
5. Press **Save and play**. The motion plays in the studio and stays in the **Motion Library**.

![Creating a motion for Kuma by dragging the head, with the poses on the timeline below](docs/fresh-keys.png)

| To do this | Do that |
|---|---|
| Preview | **Play** or Space. Hair and clothes swing as well. |
| Change when a pose comes | Drag its picture on the timeline, or enter the **Time of the chosen pose** |
| Change the length | Drag the last picture, or enter a **Length** |
| Duplicate, delete, copy or paste a pose | **Duplicate**, **Delete**, Ctrl+C, Ctrl+V, or right-click its picture |
| Undo or redo | Ctrl+Z, Ctrl+Y |
| Make the movement bigger, smaller, faster or slower | **Adjust everything** |
| Zoom in on the face | **Zoom face** or the mouse wheel |

- Breathing, blinks and a body that follows the head are added for you. Turn off **Breathe and blink on its own** if you do not want them.
- Closing without saving keeps the motion you were making. Press **Create Motion** again to carry on. Starting another motion leaves it in the **Motion Library**.
- **Advanced** holds the movement between poses, the frame rate, every parameter of the model, and opening or saving key files. Try the [Kuma greeting key file](docs/kuma-greeting.json). Supported parameters vary by model.

### Motion Library

Your own motions and the built-in ones appear as moving pictures. Point at one to see it move, and click it to play it large in the studio.

- **Edit** opens the saved poses again. When you save, the previous version goes to the Recycle Bin. To keep both, press **Save as a new motion**.
- **Make it mine** starts from a built-in motion such as Nod and lets you change its poses. The built-in motion stays as it is.
- **Carry on** opens a motion that you have not saved yet.
- **Use here** under **From my other works** brings a motion of another character over. What this character cannot move is left out, and the original stays as it is.
- **GIF** saves one right away. **⋯** renames, duplicates or deletes a motion. Deleted motions go to the Recycle Bin.
- **Advanced tools** opens the PSD2Live project, saves a clip as a template for other models, or records physics and secondary motion into a new clip. Templates and key files are different formats.

![Motion library with pictures of your own and the built-in motions](docs/fresh-library.png)

Find the generated project with **Result Folder**. **Export** → **Convert Model / Video / Image** uses the original PSD2Live project. To keep the background, length and repeats you see on screen, use **Save GIF** or **Export** → **WebP**, which do not need FFmpeg. On the convert page, MP4, MOV, WebM, APNG and WebP use FFmpeg. If no installed executable is found, the app offers to install it or let you choose one.

## Separating the background and hat

If the hood and collar were separated together in earlier work, use **Recent Work** → **Correct Again** to process the original separated PSD again, then press **Create Model**. This is shown only when the AI original and its metadata remain. Manual edits are not carried over to the new version, and the old folder is kept.

Whichever button you start with, a background that is still there is removed first. Open **Background / Hat** to check the result. Press **Anime**, **BiRefNet** or **Basic** to redo it that way from the same original and compare. Press **Reset** to clear brush marks and return to the original.

- **Anime** · for anime characters, 1024 input, about 204 MB
- **BiRefNet** · high-resolution borders and translucent areas, 2048 input, about 444 MB
- **Basic** · uses OpenCV GrabCut without a model download. It often leaves some of the background, so it always stops before creation and shows the result

Models marked with ↓ can be installed from their button after the default AI environment is ready. They then run offline and use the GPU when CUDA is available. Your last choice also applies to the next automatic removal. A picture whose background is already gone is used as it is.

**Fix Background** lets you check the separated area first. You can open the current picture with **Background / Hat** above the canvas. Choosing **Save Character PNG** here saves a transparent PNG without rigging.

- **Remove Background and Create** · Separates the current picture with the method you last chose, then starts AI creation immediately. Transparent PNGs keep their transparency. It stops for you to check if almost none of the character or all of the background is left.
- **Create with the background** · Press **Reset**, then the start button. The app asks whether to remove the background. **Create with Background** splits the whole picture into parts.
- **Fix Background** · Stops before creation once the background is separated. Removed areas appear as a transparent checkerboard. Paint missing parts with **Restore** and leftover background with **Erase**. Turn on **Show Removed Area** to see the removed parts of the original in pink. Pixels that were transparent in the original cannot be restored.
- **Border threshold** · The default 50% cuts the AI's translucent border sharply. Move right to remove more background, or left to keep more fine hair. **Original** or 0% uses the soft AI result. The original picture's own transparency is kept.
- **Precise correction** · Zoom up to 16× with the wheel and drag with the wheel button to move. **Fit** shows the whole picture, Ctrl+Z undoes and Ctrl+Y redoes. Apply the correction with the start button at the bottom or **Save Character PNG**.
- **Background / Hat** · Removes the background if it is still there, then waits. Press **Reset** to erase by hand from the original. Choose **Lasso**, draw around the part to remove and release to erase the inside. **Erase** removes only what you paint. When you finish, press the start button at the bottom.
- **Remove Background** · Finds the border automatically so you can check and edit it. Transparent PNGs keep their alpha channel. Mark missing parts with **Restore** and leftover background with **Erase**, then press **Remove Background** again. The basic mode recalculates from your marks, while Anime and BiRefNet apply them to the new result. Refine the final border with the brush. Ctrl+Z undoes.
- **Keep background · fill gaps with AI** · For an original picture with a background, press **Preview Background Fill**. If the character is not separated yet, this is done automatically. If you already corrected it, the current border is used. Check the result with **Background Only** and save it separately with **Save Background PNG**.
- Starting AI creation from here separates only the character into parts and keeps the background fixed. The background is included in the app preview and GIF. To use it with a standalone Cubism model, save it as a PNG.
- **If you already removed the background** · Choose the original file again, with the same composition and its background. The current outline of the separated parts decides what to clear from the original, so traces may remain if the character has moved or changed size.
- **Big-LaMa** downloads about 206 MB the first time, then runs locally and estimates empty areas from the surrounding pattern. It cannot recreate hidden objects or text as they were. **Simple Fill** uses OpenCV without another model. Load a background of your own with **Choose another background**.
- **Hat H** · Paint only the visible surface of a hat brim or hairpin. The marked area is added on top as a separate part. **Keep hat and hair accessory colors** applies the original colors to the hat area the engine found. In this case the work stops before automatic rigging. Adjust the visibility and order of overlapping parts, then press **Create Model**.
- **Apply Background to Current Parts** · Replaces or removes the background image in a separated project. No new rigging is needed. Save the LMS with Ctrl+S afterwards.

The fixed background is included in the preview, GIF, PNG and exported PSD. It is stored separately in the LMS and is not included in the Cubism model. The [separation page](src/cutout.py) and [local background processing](src/matte.py) use OpenCV and NumPy from the installed image engine. **Basic** needs no additional model. **Anime** and **BiRefNet** download theirs once.

### Pictures with other people

See-through separates one character at a time. Before it starts, the app looks for other people in the picture. This takes a few seconds. If there is only one character, creation goes on by itself. Otherwise only the character you chose is separated, enlarged to the full working size, and then put back in its place.

- **Two or more characters** · Click the one to move, then press the start button. The others are tinted pink and stay as they are. To animate another one, open the same picture again and click that character.
- **Only a hand, an arm or part of a body** · What reaches in from the edge of the picture is tinted pink. If it is right, press the start button. If it belongs to the character, click it.
- **Not found or not exact** · Under **03 Other People**, mark the person yourself with **Select by Hand** (SAM, lasso, brush). This is needed when both wear the same clothes and touch, or when a hand does not reach the edge of the picture. If everything is one character, press **It Is All One Character**.
- **Keep them in the picture** · The others are added as a separate part called `other person`, which stays still while the character moves. Turn it off to take them out. What they covered is not drawn anew.
- **In front of the character** · The app estimates the order, and you can change it here or later in the part list. Whoever is behind is extended a little beneath the one in front, so that no gap opens in motion.

## If gaps show between parts

Choose the separation level in **Rigging** at the top. With a single picture open, it applies to the next creation. For a separated project, **Clean Up and Rig Again** saves to a new result folder. The parts from before automatic merging are kept in `unmerged.lms` in the result folder.

| Mode | Neighboring parts | Overlap at 1024px | Default movement |
|---|---|---:|---:|
| Simple | Merges clothes, face surroundings and head accessories within each group | 10px | 55% |
| Balanced | Merges clothes and accessories conservatively | 6px | 75% |
| Advanced | Keeps the current parts | 2px · touching borders only | 100% |

The basic corrections below are applied automatically in every mode, including to parts you divided or moved yourself. Your editable parts are not changed. Existing models must be rigged again.

- **Closing gaps at touching borders** · Fills the lower part opaquely under the translucent edge of the part above. This prevents the background from showing as a thin line where two soft edges meet. The character's outer outline and the eye, mouth, nose and eyebrow parts are not changed.
- **Cleaning up the separation** · When an AI separation is loaded, small specks are merged into the surrounding part, misassigned border pixels are moved to the part with the matching color, and visible borders are matched to the original colors. Fingertips mixed into the mouth layer are returned to the hand part in front of the face. For earlier work, apply this with **Recent Work** → **Correct Again**.
- **Filling color into transparent areas** · When saving a PSD, fully transparent pixels receive the color of the nearest edge. The visible picture is the same, and this reduces the dark borders caused by black blending in when Cubism and PSD2Live interpolate textures.

### Correcting inner borders

Set these in Simple or Balanced under **Rigging**. Open an existing model and press **Clean Up and Rig Again** to create a new result folder. Advanced skips the corrections below and applies only the basic ones above.

- **Border correction** ranges from 0–100% and **Inner blending** from 0–12px. The defaults are 70% and 4px, based on a 1024px canvas. Setting either to 0 turns off color and frame-gap correction. Automatic merging and border extension are separate.
- **Protect original lines** leaves out lines with strong contrast in the original. If no original is linked automatically, use **Choose Original** with the same composition. Without an original, only borders with small color differences are softened. Transparency outside the visible parts is not changed.
- **Fix neck and shoulder joint** joins neck, neckwear and arm parts to the top when they are next to it in the list and touch it. Turn it off if you want the neck to move separately. Simple's own automatic merging still applies.
- **Correct motion gaps** fills only narrow gaps inside the still picture that have opaque pixels on both sides, frame by frame. It applies to previews and GIFs of part motions, normal motions, your own motions and WAV lip sync. The Cubism model includes the color correction, joining and border extension of the parts. Frame-by-frame correction does not apply in external players.
- **Fill hidden borders with AI** is available for separated projects. It uses Big-LaMa only on empty areas completely covered by the part above. By default, nearby colors are extended. To divide merged parts again in an edited project, open the file from before the merge first.
- **Head and body movement** ranges from 10–100%. For Cubism rigging it controls how far the head and body deform. For previews and GIFs it controls the matching curves and breathing in PSD2Live motions. Blinking, the mouth and WAV lip sync are unchanged.
- **To add a background to a motion**, choose **Background** → **Add or Replace Background Image** at the top while the motion is loaded. It pauses at the current position, and no new rigging is needed. The background is cropped from the center to fit the canvas. Undo it with **Remove Background**, or save it to the LMS with Ctrl+S. The current background is included in GIFs.

## Merge parts

1. On the left, select the part whose name and order you want to keep, then press **Merge Parts**.
2. Check the parts that should move together. Show hidden parts first. Turn off **Show selection only** to check the stacking order in the full picture.
3. In projects that still match the original and its part layout, **Restore original colors** can correct wrong colors in overlapping areas. It applies original colors to the opaque area of the selected parts, so check the eye and hair borders too.
4. **Merge** makes one part using the current opacity. Ctrl+Z undoes it. Save a separate LMS file if you want to keep the original parts. Rig again before checking motions.

## If a hat is mixed into the top

For a new picture, turn on **Background / Hat** → **Wearing a hat · wider head analysis**. [Head area correction](src/headroom.py) extends the estimated head size by up to 80% above, 48% to each side and 23% below, within the original picture. Because a wider area is analyzed, details in small faces may change. The option also applies when you paint the hat yourself. It stops at the part check after separation.

A picture you already separated can be corrected without generating it again.

1. Select **topwear** on the left and press **Edit Part Area**. Only the selected part is shown, enlarged.
2. With **SAM Click**, left-click inside the hat and right-click areas to leave out, such as clothes. Choose one of up to three candidates.
3. To limit the range yourself, draw around it with **Lasso** and press **Refine Selection with SAM**. Only the area around the selection is analyzed again, and the result stays inside your first selection. Refine the border with **Add** and **Cut**.
4. Choose **headwear** in the target list. If it is missing, choose **+ New Part** and enter headwear as the name. Press **Move Selected Pixels** to apply. When merging into an existing part, the moved pixels go on top where they overlap. Coordinates are kept, and a part that becomes empty is removed.
5. Undo a wrong move with Ctrl+Z. Save the LMS, then choose a motion to rig again.

The manual tools in the [part editor](src/part_editor.py) work without a model. The [SAM integration](src/segment.py) uses Transformers from the default AI environment and [Meta SAM 2.1 Hiera Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny/tree/de431c4043854a71d8101e17995dfe596bf101a5). The install button downloads about 156 MB once, and it then runs locally. Candidates separate only pixels in the current part. Hidden areas are not redrawn.

## Motions and GIFs

- **Recent Work** opens saved models or the LMS with the same parts. To remove work you no longer need, check the box on its left and press **Delete Selected**. It moves to the Windows Recycle Bin. Work that is currently open cannot be deleted. Keep the result folder so projects stay linked.

  ![Recent work list with open, correct again and delete options](docs/history.png)

- The [motion list](src/gallery.py) shows only supported motions found in the [PSD2Live output](src/motion.py). It stays available after you edit parts. Choosing a motion rigs the edited parts again.
- Every model gets idle, nod, head shake, talk, head tilt and shy motions. For a full-body picture with lowered arms and both legs visible, the arms and legs are separated by side and get joints, which adds wave and cheer. If the pose or the separation does not suit, only the motions that work are added. If a check fails, the model stays as it was before. Advanced does not separate arms and legs.
- When the border between hood and front hair is confirmed, the fur lining and front hair are made to overlap slightly. In the rigging copy, the hood is treated as a head accessory and the front hair's see-through effect is turned off. The effect is also off when the bangs cover most of an eye, so that the covered eye does not show through.
- If a picture's eyes are separated into two, the rigging copy connects the left and right eyes individually. To reduce large irises being cut off after a blink, the iris and eye white move together, only in normal motion previews and GIFs. The eyelids still move, but the pupil does not move on its own. The editable PSD and Cubism export keep independent irises.
- If the mouth is drawn only as a closed line, that line is kept and an open mouth is made in the same place and color, shown only while talking. A mouth that is already open, or one made of several parts, is not changed. Models from earlier versions get this when you create them again.
- **WAV Lip Sync** uses [PSD2Live's bake-lip](src/director.py). GIFs do not contain sound.
- [Previews and GIFs](src/playback.py) use PSD2Live's PNG sequence. Changing length or repeats does not modify the Cubism model. The [progress panel](src/activity.py) shows the state of separation and rendering.

- PSD files keep only basic pixel layers, position, visibility and opacity. Groups, masks, effects, blend modes, vectors and color profiles may change. Keep your original separately.
- PNG is a still, combined image. GIFs include your fixed background and number of repeats. Without a fixed background, they are saved on a dark color. **Export** → **WebP** saves up to 768px on the long side and stays clear without a fixed background.

## Results and troubleshooting

- If PSD2Live stops with a FittedEyeMotion range error while calculating the eyelids, eye parts with a gap between them are split and rigging is tried once more. If it succeeds, the rigging PSD is saved separately in rig-source in the result folder, and your editable PSD and LMS are kept.

- Results are saved in separate folders under results in the install location. The default location is %LOCALAPPDATA%\Image2Live (LayerMotionStudio if it was installed with version 2.5 or earlier). Open the result folder from **Settings** → **General**. The input PNG, intermediate results, logs, input.psd and character.lms stay on your PC. If you open another file or edit while work is running, results are not applied automatically, to protect your work. In that case, open input.psd and press **Create Model**.
- The engine is in the engine folder of the install location. If something goes wrong, check install.log or run.log in the result folder, then use **Repair Install**. Check logs for personal paths before sharing them.
- Ctrl+O opens PSD, PNG, JPG, WEBP, AVIF, GIF, BMP and LMS files. A GIF opens with its first frame. Adding a part keeps the current canvas size.

## PSD2Live automatic rigging

When AI creation finishes, the corrected character.psd and a Cubism folder are created in the same result folder. It contains the editable character.cmo3, the runtime character.moc3 and character.model3.json, textures and motion files. Keep the folder structure when moving the runtime files. Read the warnings in rigging.log and check the eyes, mouth and hair.

You can also convert existing layered pictures with **Create Model** on the right or **Export** → **Create Model**. PSD2Live creates new rigging and motions from the default pose of the current parts. To save a motion exactly as set in the preview, use a GIF. You can open the PSD2Live editor from **Settings** → **AI Setup** and edit the CMO3 directly.

- If you set both a separate See-through repository you trust and its own Python in **Settings** → **External Tools**, that environment is used first. It may download additional models. Clear the paths to return to the default engine. Paths are stored only in your personal settings file.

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

The [distribution script](tools/package.py) collects only the listed files into `dist/Image2Live-source.zip`. Include LICENSE and the NOTICE files when distributing.

The source ZIP contains the install and integration code and documentation. Except for the public Kuma example, it does not contain personal pictures or results, external programs, AI models or personal settings. If you distribute an installed engine or model separately, check the license and notices of each original.
