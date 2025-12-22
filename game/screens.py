from kivy.graphics import Color, Rectangle
from kivy.properties import BooleanProperty, NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label


class NewGameSettings(FloatLayout):
    visible = BooleanProperty(False)
    selected_size = NumericProperty(10)

    def __init__(self, min_size, max_size, selected_size, on_start, on_cancel, **kwargs):
        super().__init__(**kwargs)
        self.min_size = min_size
        self.max_size = max_size
        self.selected_size = selected_size
        self.on_start = on_start
        self.on_cancel = on_cancel
        self.size_buttons = {}
        self._panel_rect = None
        self._overlay_rect = None

        self.panel = FloatLayout(size_hint=(None, None))
        self.add_widget(self.panel)

        self.title = Label(
            text="New Game",
            font_size=34,
            color=(1, 1, 1, 1),
            size_hint=(1, None),
            height=40,
            pos_hint={"top": 0.92},
        )
        self.panel.add_widget(self.title)

        self.size_label = Label(
            text="Board Size",
            font_size=24,
            color=(0.85, 0.88, 0.95, 1),
            size_hint=(1, None),
            height=30,
            pos_hint={"center_y": 0.68},
        )
        self.panel.add_widget(self.size_label)

        self.size_row = BoxLayout(
            orientation="horizontal",
            spacing=8,
            size_hint=(0.9, None),
            height=52,
            pos_hint={"center_x": 0.5, "center_y": 0.55},
        )
        self.panel.add_widget(self.size_row)

        for size in range(self.min_size, self.max_size + 1):
            btn = Button(text=str(size), size_hint=(None, None), size=(52, 52))
            btn.bind(on_release=lambda _, s=size: self._select_size(s))
            self.size_buttons[size] = btn
            self.size_row.add_widget(btn)

        self.action_row = BoxLayout(
            orientation="horizontal",
            spacing=12,
            size_hint=(0.8, None),
            height=54,
            pos_hint={"center_x": 0.5, "y": 0.1},
        )
        self.panel.add_widget(self.action_row)

        self.start_button = Button(text="Start Game", size_hint=(0.6, 1))
        self.start_button.bind(on_release=lambda *_: self._start())
        self.action_row.add_widget(self.start_button)

        self.cancel_button = Button(text="Cancel", size_hint=(0.4, 1))
        self.cancel_button.bind(on_release=lambda *_: self._cancel())
        self.action_row.add_widget(self.cancel_button)

        self.bind(pos=self._redraw, size=self._redraw, visible=self._redraw)
        self._refresh_buttons()
        self.hide()

    def show(self, current_size):
        self.selected_size = current_size
        self.visible = True
        self.opacity = 1.0
        self.disabled = False
        self._refresh_buttons()

    def hide(self):
        self.visible = False
        self.opacity = 0.0
        self.disabled = True

    def _select_size(self, size):
        self.selected_size = size
        self._refresh_buttons()

    def _refresh_buttons(self):
        for size, btn in self.size_buttons.items():
            if size == self.selected_size:
                btn.background_color = (0.2, 0.85, 0.8, 1)
            else:
                btn.background_color = (0.2, 0.24, 0.35, 0.9)

    def _start(self):
        if self.on_start:
            self.on_start(self.selected_size)

    def _cancel(self):
        if self.on_cancel:
            self.on_cancel()

    def _redraw(self, *args):
        self.canvas.before.clear()
        if not self._overlay_rect:
            self._overlay_rect = Rectangle()
        if not self._panel_rect:
            self._panel_rect = Rectangle()
        panel_w = min(self.width * 0.7, 520)
        panel_h = min(self.height * 0.6, 360)
        panel_x = self.center_x - panel_w / 2
        panel_y = self.center_y - panel_h / 2
        self.panel.pos = (panel_x, panel_y)
        self.panel.size = (panel_w, panel_h)
        with self.canvas.before:
            overlay_alpha = 0.7 if self.visible else 0.0
            Color(0.02, 0.03, 0.06, overlay_alpha)
            self._overlay_rect.pos = self.pos
            self._overlay_rect.size = self.size
            panel_alpha = 0.95 if self.visible else 0.0
            Color(0.08, 0.1, 0.18, panel_alpha)
            self._panel_rect.pos = (panel_x, panel_y)
            self._panel_rect.size = (panel_w, panel_h)

    def on_touch_down(self, touch):
        if not self.visible:
            return False
        if not self.panel.collide_point(*touch.pos):
            return True
        return super().on_touch_down(touch)
