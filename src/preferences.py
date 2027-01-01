# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""One settings page with persistent navigation and a shared draft."""
import os
from pathlib import Path
import webbrowser

from PySide6 import QtCore, QtGui, QtWidgets as Q
from PySide6.QtCore import Qt

from animate import deal, follow, mix, swap
import engine, external, language, rigging
import panels as messagebox
import themes as T
from language import tr
from workspace import Button, box, button, entry, label, line_pen, mark, row, scrolled, sink, stack

PAGES=("일반","AI 설치","외부 도구","라이선스")


class ThemeCard(Button):
    """A small picture of the window in one theme, with its name and colours."""
    def __init__(self,name,action):
        super().__init__("",action)
        self.name=name
        self.colors=T.palette(name)
        self.chosen=False
        self.setFixedHeight(86)
        self.setMinimumWidth(200)
        self.setAccessibleName(tr(name)+" · "+tr(T.ABOUT[name]))
        self.setToolTip(T.ABOUT[name])

    def choose(self,on):
        self.chosen=on
        self.update()

    def paintEvent(self,event):
        p=QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        def fill(x,y,w,h,color,radius=0.,edge=None):
            p.setPen(line_pen(edge) if edge else Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(color))
            p.drawRoundedRect(QtCore.QRectF(x,y,w,h),radius,radius)
        chosen=follow(self,"chosen",self.chosen,.2)
        over=follow(self,"over",self.underMouse(),.16)
        active=max(chosen,follow(self,"focus",self.hasFocus()))
        sink(self,p)
        fill(.5,.5,self.width()-1,self.height()-1,mix(mix(T.BG,T.SOFT,over),T.SELECT,chosen),8,mix(T.DOT,T.ACC,max(active,.45*over)))
        c=self.colors
        frame=QtGui.QPainterPath()
        frame.addRoundedRect(QtCore.QRectF(11,14,86,58),5,5)
        p.save()
        p.setClipPath(frame)
        fill(11,14,86,58,c["STAGE"])
        fill(11,14,24,58,c["PANEL"])
        fill(40,30,51,25,c["SOFT"],3)
        fill(40,60,26,7,c["ACC"],3.5)
        p.restore()
        p.setPen(line_pen(c["DOT"]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(frame)
        room=self.width()-109-12
        font=QtGui.QFont(self.font())
        for text,size,bold,color,y,space in ((tr(self.name),14,True,T.FG,12,room-(18 if self.chosen else 0)),
                                             (tr(T.ABOUT[self.name]),12,False,T.DIM,35,room)):
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QtGui.QColor(color))
            p.drawText(QtCore.QRect(109,y,space,21),Qt.AlignmentFlag.AlignVCenter,
                       QtGui.QFontMetrics(font).elidedText(text,Qt.TextElideMode.ElideRight,space))
        for i,key in enumerate(("BG","SOFT","ACC")):
            fill(109+i*14,61,10,10,c[key],5,T.DIM if key!="ACC" else c[key])
        if chosen:
            x=self.width()-27
            p.setOpacity(chosen)
            fill(x+8-8*chosen,19-8*chosen,16*chosen,16*chosen,T.ACC,8*chosen)
            p.setPen(line_pen(T.BG,2))
            p.drawPolyline([QtCore.QPointF(x+4.5,19),QtCore.QPointF(x+7,21.7),QtCore.QPointF(x+11.7,16.3)])
        p.end()


def open_settings(app, initial="일반"):
    existing=getattr(app,"preferences",None)
    if existing is not None and not existing.closed:
        existing.raise_()
        return
    win=app.preferences=messagebox.Panel(app,"환경 설정",margins=(0,0,0,0))
    main=row(win.content,spacing=0)
    nav=box("panel",(16,20,16,20),4,190)
    main.addWidget(nav)
    nav.column.addWidget(label("설정",big=True))
    nav.column.addSpacing(10)
    body=box("bg",(20,14,20,14),8)
    main.addWidget(body,1)
    heading=label("",big=True)
    body.column.addWidget(heading)
    pages=Q.QStackedWidget()
    body.column.addWidget(pages,1)
    tabs={}
    columns={}
    def go(name):
        swap(body)
        for key,tab in tabs.items():
            tab.set(selected=key==name)
        heading.setText(name)
        pages.setCurrentIndex(PAGES.index(name))
        if name=="AI 설치":
            probe()
    for key in PAGES:
        tab=tabs[key]=button(key,lambda k=key:go(k))
        mark(tab,left=True)
        nav.column.addWidget(tab)
        page=box("bg",(0,0,8,0),12)
        columns[key]=page.column
        pages.addWidget(page if key=="라이선스" else scrolled(page))
    nav.column.addStretch(1)

    def card(page):
        item=box("soft",(18,12,18,12),8)
        columns[page].addWidget(item)
        return item.column
    def setting(column,name,note,control):
        words=box(spacing=1)
        stack(words.column,label(name),label(note,"dim",wrap=True))
        row(column,(words,1),control,spacing=14)
    def choice(options,value):
        item=Q.QComboBox()
        item.addItems([tr(text) for text in options])
        item.setCurrentText(tr(value))
        item.setMinimumSize(170,30)
        item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        item.wheelEvent=lambda event:event.ignore()
        return item

    backgrounds=["테마에 맞춤","라이트","다크"]
    bg=choice(backgrounds,backgrounds[app.backdrop])
    general=card("일반")
    stack(general,label("화면 테마"),label("색상을 고르고 저장을 누르면 적용됩니다.","dim"))
    picked=T.current
    cards=win.theme_cards={}
    def pick_theme(name):
        nonlocal picked
        picked=name
        for key,item in cards.items():
            item.choose(key==name)
    grid=Q.QGridLayout()
    grid.setSpacing(10)
    for i,name in enumerate(T.PALETTES):
        cards[name]=ThemeCard(name,lambda n=name:pick_theme(n))
        grid.addWidget(cards[name],i//3,i%3)
    for i in range(3):
        grid.setColumnStretch(i,1)
    general.addLayout(grid)
    pick_theme(picked)
    general=card("일반")
    speech=choice(map(language.Raw,language.NAMES.values()),language.Raw(language.NAMES[language.current]))
    setting(general,"언어 · Language","저장을 누르면 바로 바뀝니다.",speech)
    setting(general,"미리보기 배경","GIF와 원본 이미지에는 적용되지 않습니다.",bg)
    general=card("일반")
    def open_folder():
        path=engine.BASE.parent/"results"
        path.mkdir(parents=True,exist_ok=True)
        os.startfile(path)
    setting(general,"제작 결과","자동 저장된 모델과 파츠를 확인합니다.",button("폴더 열기  ↗",open_folder))
    setting(general,"AI 엔진","설치 상태와 필요한 파일을 확인합니다.",button("설치 관리  ›",lambda:go("AI 설치")))

    import background_ai
    import setup_tools
    import paths
    from concurrent.futures import ThreadPoolExecutor
    usage=label("저장 공간을 확인하는 중…","dim",wrap=True)
    def measure():
        """A folder with many files takes a moment, so the window does not wait for it."""
        pool=ThreadPoolExecutor(max_workers=1)
        task=pool.submit(setup_tools.storage)
        pool.shutdown(wait=False)
        def show():
            if not task.done():
                win.after(100,show)
                return
            tools,results,previews,parts=task.result()
            usage.setText(f"도구 {tools:.1f} GB   ·   작업 {results:.1f} GB   ·   미리보기 {previews:.1f} GB   ·   파츠 모션 {parts:.1f} GB")
            tidy.setEnabled(previews>=.05 and not app.job)
        show()
    def clean():
        if app.job or app.saving or not messagebox.askyesno("미리보기 정리",
                "지금 열린 작업을 뺀 모든 작업의 미리보기 그림을 지울까요?\n\n모델과 직접 만든 모션은 그대로 있습니다. 지운 미리보기는 모션을 다시 볼 때 새로 만듭니다.",parent=win):
            return
        tidy.setEnabled(False)
        usage.setText("미리보기를 지우는 중…")
        app.aside("미리보기 정리","미리보기를 지우는 중…",lambda:setup_tools.clean_previews(app.completed))
        if not win.closed:
            measure()
    tidy=button("미리보기 정리",clean)
    tidy.setEnabled(False)
    words=box(spacing=1)
    stack(words.column,label("저장 공간"),usage)
    row(general,(words,1),tidy,spacing=14)
    measure()
    columns["일반"].addStretch(1)
    install=columns["AI 설치"]
    status=card("AI 설치")
    def relocate():
        if app.job:
            return
        path=messagebox.open_folder(win,"AI 엔진 · 모델 · PSD2Live · FFmpeg · 결과를 둘 폴더",
                                    paths.ROOT if paths.ROOT.exists() else Path.home())
        if not path:
            return
        target=Path(path)
        if target==paths.ROOT:
            return
        reason=paths.problem(target)
        if reason:
            messagebox.showerror("설치 위치",reason,parent=win)
            return
        free=paths.free_space(target)
        note=f"\n\n남은 공간 {free:.1f} GB · 처음 설치 시 25 GB 이상 권장" if free<25 else ""
        if paths.installed():
            note+="\n\n기존 설치와 결과는 원래 폴더에 남습니다. 새 위치에 없는 도구는 다시 설치해야 합니다."
        if not messagebox.askyesno("설치 위치",f"다음 폴더에 도구와 제작 결과를 저장합니다.\n{target}{note}\n\n적용하려면 앱을 다시 시작해야 해요. 지금 다시 시작할까요?",parent=win):
            return
        if app.saving or not app.discard():
            return
        try:
            paths.save(target)
            app.restart()
        except OSError as exc:
            paths.save(paths.ROOT)
            messagebox.showerror("설치 위치",str(exc),parent=win)
    pick_root=button("폴더 변경",relocate)
    pick_root.setEnabled(not app.job)
    row(status,label("설치 위치"),(label(language.Raw(paths.ROOT),"dim",elide=True),1),pick_root,spacing=10)
    for ok,text in [(engine.runtime_ready(),"AI 전용 Python 3.12 · PyTorch CUDA"),
                    ((engine.SOURCE/engine.SCRIPT).is_file(),"See-through 파츠 분리"),
                    (engine.weights_ready(),"LayerDiff 3D + Marigold NF4 · 약 5.7 GB"),
                    (engine.scheduler_ready(),"추론 스케줄러"),
                    (any(background_ai.ready(key) for key in background_ai.FILES),"배경 제거 모델 · 약 0.2 GB"),
                    (rigging.ready(),"PSD2Live 3.15.0 · 리깅")]:
        row(status,label(text),None,label("설치됨" if ok else "설치 필요","mint" if ok else "accent"))
    media=label("확인 중","dim")
    row(status,label("FFmpeg · 영상 내보내기"),None,media)
    gpu=label("NVIDIA GPU와 드라이버 확인 중…","dim",wrap=True)
    space=paths.free_space()
    notes=box(spacing=2)
    stack(notes.column,gpu,label(f"남은 공간 {space:.1f} GB   ·   처음 설치 시 25 GB 이상 권장","accent" if space<25 else "dim"),
          label("기본 도구는 PSD2Live와 FFmpeg입니다. AI 설치 전 모델별 조건을 확인하세요.","dim",wrap=True))
    install.addWidget(notes)
    def browse(url):
        return lambda:webbrowser.open(url)
    row(install,*[button(k+" 이용 조건 ↗",browse(f"https://huggingface.co/{repo}/blob/{rev}/LICENSE"))
                  for k,(repo,rev) in engine.MODELS.items()],
        button("NVIDIA 드라이버 ↗",browse("https://www.nvidia.com/Download/index.aspx")),None)
    def begin(mode):
        if app.job:
            return
        if mode=="repair" and not messagebox.askyesno("설치 복구","전용 AI 패키지와 리깅 도구를 다시 설치하고 모델 파일을 검사합니다. 사용자 작업은 유지됩니다. 계속할까요?",parent=win):
            return
        reason=setup_tools.shortage(mode)
        if reason:
            messagebox.showerror("저장 공간 확인",reason,parent=win)
            return
        win.dismiss()
        app.start_install(mode)
    def editor_action():
        win.dismiss()
        app.launch() if rigging.ready() else app.install_rig()
    full=button("AI + 기본 도구 한 번에 설치",lambda:begin("full"),True)
    ai_only=button("파츠 분리 AI만 설치",lambda:begin("ai"))
    basic=button("기본 도구만 설치",lambda:begin("basic"))
    repair=button("설치 복구",lambda:begin("repair"))
    editor=button("PSD2Live 열기" if rigging.ready() else "PSD2Live만 설치",editor_action)
    for item in (full,ai_only,repair):
        item.setEnabled(False)
    for item in (basic,editor):
        item.setEnabled(not app.job)
    row(install,(full,1),(ai_only,1))
    row(install,(basic,1),(repair,1),(editor,1))
    install.addStretch(1)
    probing=False
    def finished(task):
        nonlocal probing
        if not task.done():
            win.after(150,finished,task)
            return
        probing=False
        try:
            (ok,desc),path=task.result()
        except OSError as exc:
            mark(gpu,role="accent")
            gpu.setText("설치 환경 확인 실패   ·   "+str(exc))
            return
        gpu.setText(desc)
        mark(gpu,role="mint" if ok else "accent")
        media.setText("설치됨" if path else "설치 필요")
        mark(media,role="mint" if path else "accent")
        if path and rigging.ready():
            basic.set(text="기본 도구 설치됨",enabled=False)
        if not ok:
            full.set(text="AI 설치에는 호환 NVIDIA GPU가 필요합니다")
        elif not app.job:
            ai_only.set(text="분리 AI 설치됨" if app.managed else "파츠 분리 AI만 설치",enabled=not app.managed)
            full.set(text="설치 확인 및 누락 항목 설치" if app.managed else "AI + 기본 도구 한 번에 설치",enabled=True)
            if engine.PY.exists() or setup_tools.ERROR.exists():
                repair.setEnabled(True)
    def probe():
        # Only probe when this tab is shown. Other settings work without loading CUDA.
        nonlocal probing
        if probing:
            return
        probing=True
        pool=ThreadPoolExecutor(max_workers=1)
        task=pool.submit(lambda:(setup_tools.gpu_check(),setup_tools.ffmpeg_path()))
        pool.shutdown(wait=False)
        win.after(100,finished,task)

    fields={}
    tools=card("외부 도구")
    tools.addWidget(label("기본 엔진을 사용하려면 경로를 비워 두세요. 신뢰하는 파일만 선택하세요.","dim",wrap=True))
    for key,title in [("editor","PSD2Live 편집기"),("root","See-through 저장소 폴더"),("python","See-through Python")]:
        tools.addSpacing(4)
        tools.addWidget(label(title))
        field=fields[key]=entry(app.configs.get(key,""))
        def pick(k=key,v=field):
            base=Path(v.text()) if v.text() else Path(app.folder)
            base=base.parent if base.is_file() else base
            path=messagebox.open_folder(win,"폴더 선택",base) if k=="root" else \
                messagebox.open_file(win,"실행 파일 선택",base,[("실행 파일","*.exe")])
            if path:
                v.setText(str(Path(path)))
        row(tools,(field,1),button("선택",pick))
    precision=choice(["NF4","BF16"],"NF4" if app.configs.get("nf4",True) else "BF16")
    setting(tools,"사용자 설치 모델","BF16은 그룹 오프로딩을 사용합니다.",precision)
    columns["외부 도구"].addStretch(1)

    legal=columns["라이선스"]
    stack(legal,label("Image2Live   ·   © 2026 KUMAVINI","mint",True),
          label("자체 코드는 GPL-3.0-only에 따라 수정·재배포할 수 있으며 보증 없이 제공됩니다. "
                "외부 도구와 모델에는 별도의 조건이 적용됩니다.","dim",wrap=True))
    reader=Q.QPlainTextEdit()
    reader.setReadOnly(True)
    def read_terms(*files):
        try:
            reader.setPlainText("\n\n".join(path.read_text("utf-8-sig") for path in files))
        except OSError as exc:
            messagebox.showerror("고지문 열기",str(exc),parent=win)
    root=Path(__file__).resolve().parents[1]
    row(legal,button("GPL 전문",lambda:read_terms(root/"LICENSE")),
        button("외부 구성 요소 고지",lambda:read_terms(root/("NOTICE.ko.md" if language.current=="ko" else "NOTICE.md"))),
        button("소스 저장소 ↗",browse("https://github.com/KUMAVINI/Image2Live-for-live2d")),None)
    links=[]
    for key,(repo,rev) in engine.MODELS.items():
        title={"layerdiff":"LayerDiff 3D","depth":"Marigold Depth"}[key]
        files=tuple(engine.BASE/key/n for n in ("LICENSE","NOTICE"))
        if all(p.is_file() for p in files):
            links.append(button(title+" 조건",lambda f=files:read_terms(*f)))
        else:
            links.append(button(title+" 조건 ↗",browse(f"https://huggingface.co/{repo}/blob/{rev}/LICENSE")))
    row(legal,*links,None)
    legal.addWidget(reader,1)
    if (root/"LICENSE").is_file():
        read_terms(root/"LICENSE")

    def save():
        config=dict(app.configs,**{k:v.text().strip() for k,v in fields.items()})
        config.update(language=list(language.NAMES)[speech.currentIndex()],nf4=precision.currentText()=="NF4",backdrop=bg.currentIndex())
        external.configure(config)
        app.configs=config
        app.backdrop=config["backdrop"]
        win.dismiss()
        T.apply_theme(app,picked)
        app.update_tools()
        if config["language"]!=language.current:
            app.translate(config["language"])
        app.note("설정을 저장했어요.")
    row(body.column,None,button("닫기",lambda:win.back()),button("저장",save,True))
    go(initial)
    deal(body,cards.values())
