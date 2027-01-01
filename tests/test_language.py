# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import ast
import unittest
from unittest.mock import patch

from test_studio import SRC,open_studio,settle
import language

# Part names and font names that stay as they are.
KEEP=("입","코","눈썹","속눈썹","얼굴","맑은 고딕","오션 블루","라벤더","벚꽃","민트 포레스트")
FILES=[p for p in sorted(SRC.glob("*.py")) if p.name not in ("sample.py","language.py")]


def korean(path,value):
    """Every Korean text of a module. Joined pieces are read as one text with numbers for values."""
    tree=ast.parse(path.read_text("utf8"))
    inner={id(v) for n in ast.walk(tree) if isinstance(n,ast.JoinedStr) for v in n.values}
    parents={id(c):n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
    def text(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,str):
            return n.value
        if isinstance(n,ast.JoinedStr):
            return "".join(v.value if isinstance(v,ast.Constant) else "7" for v in n.values)
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Add):
            return text(n.left)+text(n.right)
        return value  # A value or a choice. Its own texts are listed separately.
    for n in ast.walk(tree):
        if id(n) in inner or not isinstance(n,(ast.Constant,ast.JoinedStr)) or not language.HANGUL.search(text(n)):
            continue
        while isinstance(parents.get(id(n)),ast.BinOp) and isinstance(parents[id(n)].op,ast.Add):
            n=parents[id(n)]
        yield n.lineno,text(n)


class LanguageTests(unittest.TestCase):
    def tearDown(self):
        language.use("ko")

    def test_every_text_is_translated(self):
        missing=[]
        for path in FILES:
            # A joined value may be empty, so each text is read with and without one.
            for (line,text),(_,short) in zip(korean(path,"7"),korean(path,"")):
                if text in KEEP:
                    continue
                for column in (0,1):
                    if all(language.HANGUL.search(language.convert(t,column)) for t in (text,short)):
                        missing.append(f"{path.name}:{line} {text!r}")
        self.assertEqual(missing,[])

    def test_translations_take_the_same_values(self):
        import re
        for line in (SRC/"texts.txt").read_text("utf8").splitlines():
            if "{" in line and not line.startswith("#"):
                key,*texts=line.split("¦")
                for text in texts:
                    # {#} and {=} belong to the Korean text only.
                    self.assertEqual(re.findall(r"\{.?\}",text),["{}"]*len(re.findall(r"\{[#=]?\}",key)),line)

    def test_joined_messages_and_names(self):
        language.use("en")
        path="C:"+"\\그림\\저장.png"
        self.assertEqual(language.tr("저장 완료   ·   "+path),"Saved   ·   "+path)
        self.assertEqual(language.tr("저장 파츠를 삭제할까요? Ctrl+Z로 되돌릴 수 있어요."),"Delete the part 저장? Ctrl+Z brings it back.")
        self.assertEqual(language.tr(language.Raw("회전")),"회전")
        self.assertEqual(language.tr("2/3  움직임 만들기  ·  3/10"),"2/3  Creating movement  ·  3/10")
        language.use("ko")
        self.assertEqual(language.tr("회전"),"회전")

    def test_window_changes_language_and_keeps_the_work(self):
        from PySide6 import QtWidgets as Q
        import external
        import tempfile
        import themes
        from pathlib import Path
        from preferences import open_settings
        saved={}
        with tempfile.TemporaryDirectory() as tmp,patch.object(external,"configure",saved.update),patch.object(themes,"FILE",Path(tmp)/"theme.txt"):
            app=open_studio()
            app.record()
            app.part.name="회전"
            parts,size=app.parts,app.size
            app.refresh()
            for code,word in (("en","Save"),("ja","保存"),("ko","저장")):
                open_settings(app)
                page=app.preferences
                combo=next(c for c in page.findChildren(Q.QComboBox) if c.findText("English")>=0)
                combo.setCurrentText(language.NAMES[code])
                next(b for b in page.findChildren(Q.QPushButton) if b.text()==language.tr("저장")).click()
                settle()
                self.assertEqual(saved["language"],code)
                self.assertIs(app.parts,parts)
                self.assertEqual((app.size,app.name.full,len(app.past)),(size,"회전",1))
                self.assertIn(word,[b.text() for b in app.topbar.findChildren(Q.QPushButton)])
            app.shutdown()


if __name__=="__main__":
    unittest.main()
