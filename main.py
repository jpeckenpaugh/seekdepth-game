from kivymd.app import MDApp
from kivy.clock import Clock
from kivy.core.window import Window

from game.model import CubeModel
from game.game_root import GameScreenManager

GRID_SIZE = 10


class SeekDepth(MDApp):
    def build(self):
#        self.theme_cls.primary_palette = "Teal"
#        self.theme_cls.accent_palette = "BlueGray"
#        self.theme_cls.theme_style = "Dark"
        self.cube = CubeModel(GRID_SIZE)
        return GameScreenManager(self.cube, GRID_SIZE)

    def on_start(self):
        try:
            Window.maximize()
        except Exception:
            pass
        self._last_size = Window.size
        self._stable_ticks = 0
        Clock.schedule_interval(self._stabilize_layout, 0.05)
        if self.root:
            self.root._open_settings()

    def _stabilize_layout(self, dt):
        if Window.size == self._last_size:
            self._stable_ticks += 1
        else:
            self._last_size = Window.size
            self._stable_ticks = 0
        if self.root:
            self.root.board._redraw()
        if self._stable_ticks >= 3:
            return False
        return True


if __name__ == "__main__":
    SeekDepth().run()
