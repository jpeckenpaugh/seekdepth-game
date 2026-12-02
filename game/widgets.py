from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.properties import BooleanProperty, ListProperty, NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget


class MenuLabel(Label):
    """Plain label with the dark-on-light styling used by the menus."""

    def __init__(self, **kwargs):
        kwargs.setdefault("color", (0.1, 0.1, 0.15, 1))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        kwargs.setdefault("font_size", 18)
        super().__init__(**kwargs)
        self.bind(size=self._sync_text_size)

    def _sync_text_size(self, *args):
        self.text_size = (self.width, self.height)


class MenuButton(Button):
    """Rounded, flat-coloured button replacing KivyMD's raised button."""

    bg_color = ListProperty([0.93, 0.93, 0.95, 1])
    radius = NumericProperty(6)

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", (0.1, 0.1, 0.15, 1))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, bg_color=self._redraw, disabled=self._redraw)

    def _redraw(self, *args):
        self.text_size = (self.width - 12, self.height - 8)
        self.canvas.before.clear()
        with self.canvas.before:
            r, g, b, a = self.bg_color
            Color(0, 0, 0, 0.12)
            RoundedRectangle(pos=(self.x, self.y - 2), size=self.size, radius=[self.radius])
            Color(r, g, b, a * 0.55 if self.disabled else a)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.radius])


class CardPanel(BoxLayout):
    """Rounded card with a soft drop shadow (replaces KivyMD's MDCard)."""

    bg_color = ListProperty([0.97, 0.97, 0.99, 1])
    radius = NumericProperty(18)

    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, bg_color=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            for step, alpha in ((6, 0.05), (3, 0.08), (1, 0.10)):
                Color(0, 0, 0, alpha)
                RoundedRectangle(
                    pos=(self.x - step * 0.5, self.y - step),
                    size=(self.width + step, self.height + step),
                    radius=[self.radius + step],
                )
            Color(*self.bg_color)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.radius])


class ScoreCard(Widget):
    def __init__(self, title, color, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.card_color = color
        self.active = False
        self.flash_active = False
        self.flash_color = (1.0, 1.0, 1.0, 1.0)
        self.flash_lines = []
        self.label = Label(color=(1, 1, 1, 1), font_size=60)
        self.add_widget(self.label)
        self.bind(pos=self._redraw, size=self._redraw)

    def set_score(self, score, wins):
        self.label.text = f"{self.title}\nScore: {score}\nWins: {wins}"

    def set_active(self, active):
        self.active = active
        self._redraw()

    def trigger_flash(self, color, duration=0.3):
        self.flash_active = True
        self.flash_color = color
        self._build_flash_lines()
        self._redraw()
        from kivy.clock import Clock
        Clock.schedule_once(lambda *_: self._clear_flash(), duration)

    def _build_flash_lines(self):
        import math
        import random
        self.flash_lines = []
        cx = self.center_x
        cy = self.center_y
        radius = min(self.width, self.height) * 0.35
        for _ in range(10):
            angle = random.uniform(0, math.pi * 2)
            inner = radius * 0.4
            outer = radius
            x0 = cx + math.cos(angle) * inner
            y0 = cy + math.sin(angle) * inner
            x1 = cx + math.cos(angle) * outer
            y1 = cy + math.sin(angle) * outer
            self.flash_lines.append((x0, y0, x1, y1))

    def _clear_flash(self):
        self.flash_active = False
        self.flash_lines = []
        self._redraw()

    def _redraw(self, *args):
        self.label.pos = self.pos
        self.label.size = self.size
        self.label.halign = "center"
        self.label.valign = "middle"
        self.label.text_size = self.size
        self.canvas.before.clear()
        with self.canvas.before:
            r, g, b, a = self.card_color
            bg_alpha = 0.3 if self.active else 0.15
            Color(r, g, b, bg_alpha)
            Rectangle(pos=self.pos, size=self.size)
            border_alpha = 1.0 if self.active else 0.8
            Color(r, g, b, border_alpha)
            width = 3 if self.active else 2
            Line(rectangle=(self.x, self.y, self.width, self.height), width=width)
            if self.flash_active:
                fr, fg, fb, fa = self.flash_color
                Color(fr, fg, fb, fa)
                for x0, y0, x1, y1 in self.flash_lines:
                    Line(points=[x0, y0, x1, y1], width=2)


class MultipliersCard(Widget):
    def __init__(self, title, color, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.card_color = color
        self.label = Label(color=(1, 1, 1, 1), font_size=28)
        self.add_widget(self.label)
        self.bind(pos=self._redraw, size=self._redraw)

    def set_text(self, text):
        self.label.text = text

    def _redraw(self, *args):
        self.label.pos = self.pos
        self.label.size = self.size
        self.label.halign = "center"
        self.label.valign = "middle"
        self.label.text_size = self.size
        self.canvas.before.clear()
        with self.canvas.before:
            r, g, b, a = self.card_color
            Color(r, g, b, 0.12)
            Rectangle(pos=self.pos, size=self.size)
            Color(r, g, b, 0.8)
            Line(rectangle=(self.x, self.y, self.width, self.height), width=2)


class LogoMark(Widget):
    def __init__(self, text="SeekDepth", **kwargs):
        super().__init__(**kwargs)
        self.text = text
        self.shadow = MenuLabel(text=self.text, halign="center", valign="middle")
        self.main = MenuLabel(text=self.text, halign="center", valign="middle")
        self.add_widget(self.shadow)
        self.add_widget(self.main)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        for label in (self.shadow, self.main):
            label.pos = self.pos
            label.size = self.size
            label.text_size = self.size
        self.shadow.font_size = 86
        self.shadow.color = (0.0, 0.0, 0.0, 0.25)
        self.shadow.pos = (self.x, self.y - 4)
        self.main.font_size = 86
        self.main.color = (0.15, 0.45, 0.65, 1)
