from kivy.graphics import Color, Rectangle
from kivy.uix.widget import Widget


def _background_color(t):
    r = 0.20 + 0.15 * t
    g = 0.75 - 0.00 * t
    b = 0.75 + 0.25 * t
    return r, g, b


class _GradientWidget(Widget):
    def __init__(self, reverse=False, **kwargs):
        super().__init__(**kwargs)
        self.reverse = reverse
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            steps = 80
            width = max(1, int(self.width))
            height = max(1, int(self.height))
            for i in range(steps):
                t = i / (steps - 1)
                if self.reverse:
                    t = 1 - t
                r, g, b = _background_color(t)
                Color(r, g, b)
                x = self.x + width * (i / (steps - 1))
                y = self.y
                w = width * (1 - (i / (steps - 1)))
                h = height * (1 - (i / (steps - 1)))
                Rectangle(pos=(x, y), size=(w, h))


class BackgroundWidget(_GradientWidget):
    def __init__(self, **kwargs):
        super().__init__(reverse=False, **kwargs)


class SettingsBackgroundWidget(_GradientWidget):
    def __init__(self, **kwargs):
        super().__init__(reverse=True, **kwargs)
