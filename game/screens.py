from kivy.graphics import Color, Line, Rectangle
from kivy.properties import BooleanProperty, NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget


class NewGameSettings(FloatLayout):
    visible = BooleanProperty(False)
    selected_size = NumericProperty(10)
    selected_mode = NumericProperty(1)
    multipliers_enabled = BooleanProperty(True)
    crumble_rate = NumericProperty(2)

    def __init__(
        self,
        min_size,
        max_size,
        selected_size,
        selected_mode,
        multipliers_enabled,
        multiplier_density,
        crumble_rate,
        on_start,
        on_demo,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.min_size = min_size
        self.max_size = max_size
        self.selected_size = selected_size
        self.selected_mode = selected_mode
        self.multipliers_enabled = multipliers_enabled
        self.multiplier_density = multiplier_density
        self.crumble_rate = crumble_rate
        self.on_start = on_start
        self.on_demo = on_demo
        self.size_buttons = {}
        self.mode_buttons = {}
        self._panel_rect = None
        self._overlay_rect = None

        self.panel = FloatLayout(size_hint=(None, None))
        self.add_widget(self.panel)

        self.content_anchor = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(1, 1),
        )
        self.panel.add_widget(self.content_anchor)

        self.content = BoxLayout(
            orientation="vertical",
            spacing=18,
            padding=(36, 20, 36, 28),
            size_hint=(1, None),
        )
        self.content.bind(minimum_height=self.content.setter("height"))
        self.content_anchor.add_widget(self.content)

        self.title = Label(
            text="SeekDepth",
            font_size=84,
            color=(1, 1, 1, 1),
            size_hint=(1, None),
            height=96,
        )
        self.content.add_widget(self.title)

        self.subtitle = Label(
            text="A 3D cascade puzzler",
            font_size=36,
            color=(0.7, 0.78, 0.92, 1),
            size_hint=(1, None),
            height=48,
        )
        self.content.add_widget(self.subtitle)

        self.subtitle_spacer = Widget(size_hint=(1, None), height=36)
        self.content.add_widget(self.subtitle_spacer)

        self.size_label = Label(
            text="Board Size",
            font_size=36,
            color=(0.85, 0.88, 0.95, 1),
            size_hint=(1, None),
            height=48,
        )

        self.size_row = BoxLayout(
            orientation="horizontal",
            spacing=12,
            size_hint=(1, None),
            height=88,
        )
        # Size row is appended after mode to match layout order.

        for size in range(self.min_size, self.max_size + 1):
            btn = Button(text=f"{size} x {size} x {size}", size_hint=(1, 1), font_size=22)
            btn.bind(on_release=lambda _, s=size: self._select_size(s))
            self.size_buttons[size] = btn
            self.size_row.add_widget(btn)

        self.mode_row = BoxLayout(
            orientation="horizontal",
            spacing=16,
            size_hint=(1, None),
            height=80,
        )
        self.content.add_widget(self.mode_row)

        for mode, label in [(1, "1 Player"), (2, "2 Player")]:
            btn = Button(text=label, size_hint=(0.5, 1), font_size=26)
            btn.bind(on_release=lambda _, m=mode: self._select_mode(m))
            self.mode_buttons[mode] = btn
            self.mode_row.add_widget(btn)

        self.content.add_widget(self.size_label)
        self.content.add_widget(self.size_row)

        self.crumble_label = Label(
            text="Crumble Rate",
            font_size=36,
            color=(0.85, 0.88, 0.95, 1),
            size_hint=(1, None),
            height=48,
        )
        self.content.add_widget(self.crumble_label)

        self.crumble_row = BoxLayout(
            orientation="horizontal",
            spacing=16,
            size_hint=(1, None),
            height=70,
        )
        self.content.add_widget(self.crumble_row)

        self.crumble_buttons = {}
        for rate, label in [(1, "Every 1 Turn"), (2, "Every 2 Turns"), (3, "Every 3 Turns")]:
            btn = Button(text=label, size_hint=(1, 1), font_size=24)
            btn.bind(on_release=lambda _, r=rate: self._select_crumble_rate(r))
            self.crumble_buttons[rate] = btn
            self.crumble_row.add_widget(btn)

        self.multiplier_label = Label(
            text="Multiplier Cells",
            font_size=36,
            color=(0.85, 0.88, 0.95, 1),
            size_hint=(1, None),
            height=48,
        )
        self.content.add_widget(self.multiplier_label)

        self.multiplier_row = BoxLayout(
            orientation="horizontal",
            spacing=16,
            size_hint=(1, None),
            height=80,
        )
        self.content.add_widget(self.multiplier_row)

        self.multiplier_toggle = Button(text="Enabled", size_hint=(0.45, 1), font_size=26)
        self.multiplier_toggle.bind(on_release=lambda *_: self._toggle_multipliers())
        self.multiplier_row.add_widget(self.multiplier_toggle)

        self.multiplier_density_row = BoxLayout(
            orientation="horizontal",
            spacing=12,
            size_hint=(0.55, 1),
        )
        self.multiplier_row.add_widget(self.multiplier_density_row)

        self.density_buttons = {}
        for density, label in [("few", "Few"), ("normal", "Normal"), ("lots", "Lots")]:
            btn = Button(text=label, size_hint=(1, 1), font_size=24)
            btn.bind(on_release=lambda _, d=density: self._select_density(d))
            self.density_buttons[density] = btn
            self.multiplier_density_row.add_widget(btn)

        self.action_row = BoxLayout(
            orientation="horizontal",
            spacing=16,
            size_hint=(1, None),
            height=90,
        )
        self.action_spacer = Widget(size_hint=(1, None), height=18)
        self.content.add_widget(self.action_spacer)
        self.content.add_widget(self.action_row)

        self.start_button = Button(text="Start Game", size_hint=(0.6, 1), font_size=26)
        self.start_button.bind(on_release=lambda *_: self._start())
        self.action_row.add_widget(self.start_button)

        self.demo_button = Button(text="Demo Game", size_hint=(0.4, 1), font_size=24)
        self.demo_button.bind(on_release=lambda *_: self._demo())
        self.action_row.add_widget(self.demo_button)

        self.bind(pos=self._redraw, size=self._redraw, visible=self._redraw)
        self._refresh_buttons()
        self.hide()

    def show(self, current_size, current_mode, multipliers_enabled, multiplier_density, crumble_rate):
        self.selected_size = current_size
        self.selected_mode = current_mode
        self.multipliers_enabled = multipliers_enabled
        self.multiplier_density = multiplier_density
        self.crumble_rate = crumble_rate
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

    def _select_mode(self, mode):
        self.selected_mode = mode
        self._refresh_buttons()

    def _select_crumble_rate(self, rate):
        self.crumble_rate = rate
        self._refresh_buttons()

    def _toggle_multipliers(self):
        self.multipliers_enabled = not self.multipliers_enabled
        self._refresh_buttons()

    def _select_density(self, density):
        self.multiplier_density = density
        self._refresh_buttons()

    def _refresh_buttons(self):
        for size, btn in self.size_buttons.items():
            if size == self.selected_size:
                btn.background_color = (0.2, 0.85, 0.8, 1)
            else:
                btn.background_color = (0.2, 0.24, 0.35, 0.9)
        for mode, btn in self.mode_buttons.items():
            if mode == self.selected_mode:
                btn.background_color = (0.2, 0.85, 0.8, 1)
            else:
                btn.background_color = (0.2, 0.24, 0.35, 0.9)
        for rate, btn in self.crumble_buttons.items():
            if rate == self.crumble_rate:
                btn.background_color = (0.2, 0.85, 0.8, 1)
            else:
                btn.background_color = (0.2, 0.24, 0.35, 0.9)
        self.multiplier_toggle.text = "Enabled" if self.multipliers_enabled else "Disabled"
        self.multiplier_toggle.background_color = (0.2, 0.85, 0.8, 1) if self.multipliers_enabled else (0.4, 0.2, 0.2, 1)
        density_enabled = self.multipliers_enabled
        for density, btn in self.density_buttons.items():
            btn.disabled = not density_enabled
            if density == self.multiplier_density and density_enabled:
                btn.background_color = (0.2, 0.85, 0.8, 1)
            else:
                btn.background_color = (0.2, 0.24, 0.35, 0.9)

    def _start(self):
        if self.on_start:
            self.on_start(
                self.selected_size,
                self.selected_mode,
                self.multipliers_enabled,
                self.multiplier_density,
                self.crumble_rate,
            )

    def _demo(self):
        if self.on_demo:
            self.on_demo(
                self.selected_size,
                self.multipliers_enabled,
                self.multiplier_density,
                self.crumble_rate,
            )

    def _redraw(self, *args):
        self.canvas.before.clear()
        if not self._overlay_rect:
            self._overlay_rect = Rectangle()
        if not self._panel_rect:
            self._panel_rect = Rectangle()
        panel_w = self.width * 0.6
        panel_h = self.height * 0.65
        panel_x = self.center_x - panel_w / 2
        panel_y = self.center_y - panel_h / 2
        self.panel.pos = (panel_x, panel_y)
        self.panel.size = (panel_w, panel_h)
        self.content_anchor.pos = self.panel.pos
        self.content_anchor.size = self.panel.size
        self.content.do_layout()
        with self.canvas.before:
            overlay_alpha = 0.8 if self.visible else 0.0
            Color(0.02, 0.03, 0.06, overlay_alpha)
            self._overlay_rect.pos = self.pos
            self._overlay_rect.size = self.size
            panel_alpha = 0.97 if self.visible else 0.0
            Color(0.06, 0.08, 0.14, panel_alpha)
            self._panel_rect.pos = (panel_x, panel_y)
            self._panel_rect.size = (panel_w, panel_h)
            Color(0.18, 0.22, 0.3, panel_alpha)
            Rectangle(pos=(panel_x + 6, panel_y + 6), size=(panel_w - 12, panel_h - 12))
            Color(0.3, 0.4, 0.55, panel_alpha)
            Line(rectangle=(panel_x, panel_y, panel_w, panel_h), width=2)

        for label in (self.title, self.subtitle, self.size_label):
            label.text_size = label.size
            label.halign = "center"
            label.valign = "middle"

    def on_touch_down(self, touch):
        if not self.visible:
            return False
        if not self.panel.collide_point(*touch.pos):
            return True
        return super().on_touch_down(touch)
