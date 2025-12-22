from kivy.graphics import Color, Rectangle
from kivy.uix.widget import Widget


class BackgroundWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            steps = 80
            width = max(1, int(self.width))
            height = max(1, int(self.height))
            for i in range(steps):
                t = i / (steps - 1)
                r = 0.20 + 0.15 * t
                g = 0.75 - 0.00 * t
                b = 0.75 + 0.25 * t
                Color(r, g, b)
                x = self.x + width * t
                y = self.y
                w = width * (1 - t)
                h = height * (1 - t)
                Rectangle(pos=(x, y), size=(w, h))
