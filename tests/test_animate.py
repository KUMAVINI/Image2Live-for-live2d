# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch

from test_studio import open_studio,settle,until
import animate


def rest():
    until(lambda:not animate.clock().timer.isActive())


class AnimationTests(unittest.TestCase):
    def setUp(self):
        with patch("external.settings",return_value={}):
            self.app=open_studio()
        self.addCleanup(self.app.shutdown)
        allowed=patch.object(animate,"allowed",return_value=True)
        self.allowed=allowed.start()
        self.addCleanup(allowed.stop)

    def scenes(self):
        return [s for s in self.app.findChildren(animate.Scene) if s.isVisible()]

    def test_a_page_works_before_its_movement_ends(self):
        from PySide6.QtCore import QPoint,Qt
        from PySide6.QtTest import QTest
        app=self.app
        app.exports()
        page=app.tool_pages[-1]
        settle()
        self.assertEqual(len(self.scenes()),1)
        # What a click meets is the page itself, in its final place.
        back=next(b for b in page.findChildren(type(app.player)) if "작업실" in b.text())
        at=back.mapTo(app,back.rect().center())
        self.assertIs(app.childAt(at),back)
        QTest.mouseClick(app.childAt(at),Qt.MouseButton.LeftButton,pos=back.mapFrom(app,at))
        self.assertEqual(app.tool_pages,[])
        rest()
        settle()
        self.assertEqual(app.findChildren(animate.Scene),[])
        self.assertIs(app.childAt(app.player.mapTo(app,QPoint(5,5))),app.player)

    def test_pages_that_follow_each_other_leave_nothing_behind(self):
        import preferences
        app=self.app
        for _ in range(3):
            app.exports()
            settle()
            app.tool_pages[-1].dismiss()
            preferences.open_settings(app)
            settle()
            app.resize(app.width()-7,app.height())
            app.preferences.back()
        rest()
        settle()
        self.assertEqual((app.tool_pages,app.findChildren(animate.Scene)),([],[]))

    def test_a_quick_click_is_seen(self):
        button=self.app.player
        settle()
        button.setDown(True)
        button.grab()
        button.setDown(False)
        button.grab()
        deepest=0.
        glide=button.glides["down"]
        def step():
            nonlocal deepest
            deepest=max(deepest,glide.value)
            return not animate.clock().timer.isActive()
        until(step)
        self.assertGreater(deepest,.9)
        self.assertEqual(glide.value,0)

    def test_a_drawer_opens_at_once_and_ends_at_full_size(self):
        from motion_studio import Fold
        from workspace import label
        from PySide6.QtWidgets import QVBoxLayout,QWidget
        host=QWidget(self.app)
        column=QVBoxLayout(host)
        fold=Fold("고급")
        for i in range(5):
            fold.body.column.addWidget(label(str(i)))
        column.addWidget(fold)
        column.addStretch(1)
        host.resize(300,500)
        host.show()
        settle()
        self.assertFalse(fold.shown or fold.drawer.isVisible())
        fold.head.click()
        self.assertTrue(fold.shown and fold.drawer.isVisible())
        rest()
        settle()
        full=fold.drawer.height()
        self.assertEqual((full,fold.drawer.maximumHeight()),(fold.body.sizeHint().height(),16777215))
        fold.head.click()
        self.assertFalse(fold.shown)
        fold.head.click()  # Turned back halfway.
        rest()
        settle()
        self.assertEqual((fold.shown,fold.drawer.height()),(True,full))
        fold.head.click()
        rest()
        self.assertFalse(fold.drawer.isVisible())

    def test_the_wheel_adds_up_and_gives_way(self):
        from PySide6.QtWidgets import QScrollBar
        bar=QScrollBar(self.app)
        bar.setRange(0,1000)
        for _ in range(3):
            animate.roll(bar,60)
        rest()
        self.assertEqual(bar.value(),180)
        animate.roll(bar,-500)
        rest()
        self.assertEqual(bar.value(),0)
        animate.roll(bar,600)
        bar.setValue(900)
        rest()
        self.assertEqual(bar.value(),900)

    def test_nothing_moves_when_windows_shows_no_animations(self):
        self.allowed.return_value=False
        app=self.app
        rest()
        app.exports()
        settle()
        self.assertEqual(app.findChildren(animate.Scene),[])
        app.player.setDown(True)
        app.player.grab()
        self.assertEqual(app.player.glides["down"].value,1)
        app.player.setDown(False)
        app.player.grab()
        self.assertEqual(app.player.glides["down"].value,0)
        self.assertFalse(animate.clock().timer.isActive())

    def test_a_step_that_fails_does_not_come_again(self):
        calls=[]
        def step(passed):
            calls.append(passed)
            raise ValueError
        beat=animate.clock()
        beat.add("test",self.app,step)
        with self.assertRaises(ValueError):
            beat.beat()
        beat.beat()
        self.assertEqual(len(calls),1)


if __name__=="__main__":
    unittest.main()
