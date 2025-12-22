from kivy.app import App
from kivy.animation import Animation
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, PopMatrix, PushMatrix, Rectangle, Rotate
from kivy.core.window import Window

GRID_SIZE = 10
LAYERS = 10


class CubeModel:
    def __init__(self, size):
        self.size = size
        self.cells = [
            [
                [{"pos": (x + 1, y + 1, z + 1)} for x in range(size)]
                for y in range(size)
            ]
            for z in range(size)
        ]


class BoardWidget(Widget):
    rotation_angle = NumericProperty(0.0)
    rotation_axis = ListProperty([0.0, 0.0, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            rotation_angle=self._redraw,
            rotation_axis=self._redraw,
        )

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            PushMatrix()
            Rotate(angle=self.rotation_angle, axis=tuple(self.rotation_axis), origin=self.center)

            cell = min(self.width, self.height) / GRID_SIZE
            board_size = cell * GRID_SIZE
            origin_x = self.center_x - board_size / 2
            origin_y = self.center_y - board_size / 2

            max_dist = GRID_SIZE // 2 - 1
            center_a = GRID_SIZE // 2 - 1
            center_b = GRID_SIZE // 2
            min_gray = 0.2

            # Concentric shading from center (dark) to edges (white).
            for row in range(GRID_SIZE):
                for col in range(GRID_SIZE):
                    dist = max(
                        min(abs(row - center_a), abs(row - center_b)),
                        min(abs(col - center_a), abs(col - center_b)),
                    )
                    t = dist / max_dist
                    gray = min_gray + (1.0 - min_gray) * t
                    Color(gray, gray, gray)
                    Rectangle(
                        pos=(origin_x + col * cell, origin_y + row * cell),
                        size=(cell, cell),
                    )

            # Grid lines on top.
            Color(0.0, 0.0, 0.0)
            for i in range(GRID_SIZE + 1):
                x = origin_x + i * cell
                y = origin_y + i * cell
                Line(points=[x, origin_y, x, origin_y + board_size], width=1)
                Line(points=[origin_x, y, origin_x + board_size, y], width=1)

            PopMatrix()


class GameRoot(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.z_layer = 0
        self.view_names = ["Front", "Right", "Back", "Left", "Top", "Bottom"]
        self.view_index = 0
        self.is_rotating = False
        self.cube = CubeModel(GRID_SIZE)
        self.view_transitions = {
            "Front": {"left": "Left", "right": "Right", "up": "Top", "down": "Bottom"},
            "Back": {"left": "Right", "right": "Left", "up": "Top", "down": "Bottom"},
            "Left": {"left": "Back", "right": "Front", "up": "Top", "down": "Bottom"},
            "Right": {"left": "Front", "right": "Back", "up": "Top", "down": "Bottom"},
            "Top": {"left": "Left", "right": "Right", "up": "Back", "down": "Front"},
            "Bottom": {"left": "Left", "right": "Right", "up": "Front", "down": "Back"},
        }
        max_index = GRID_SIZE
        self.view_axes = {
            "Front": {"right": (1, 0, 0), "down": (0, 1, 0), "depth": (0, 0, 1), "origin": (1, 1, 1)},
            "Back": {"right": (-1, 0, 0), "down": (0, 1, 0), "depth": (0, 0, -1), "origin": (max_index, 1, max_index)},
            "Right": {"right": (0, 0, 1), "down": (0, 1, 0), "depth": (-1, 0, 0), "origin": (max_index, 1, 1)},
            "Left": {"right": (0, 0, -1), "down": (0, 1, 0), "depth": (1, 0, 0), "origin": (1, 1, max_index)},
            "Top": {"right": (-1, 0, 0), "down": (0, 0, 1), "depth": (0, 1, 0), "origin": (max_index, 1, 1)},
            "Bottom": {"right": (1, 0, 0), "down": (0, 0, 1), "depth": (0, -1, 0), "origin": (1, max_index, 1)},
        }

        self.board = BoardWidget(size_hint=(0.8, 0.8), pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.add_widget(self.board)

        self.status = Label(size_hint=(1, None), height=30, pos_hint={"center_x": 0.5, "top": 1})
        self.add_widget(self.status)

        self.hint = Label(
            text="Arrows: layer  Shift+Arrows: rotate",
            size_hint=(1, None),
            height=24,
            pos_hint={"center_x": 0.5, "y": 0},
        )
        self.add_widget(self.hint)

        self._add_arrows()
        Window.bind(on_key_down=self._on_key_down)
        self._refresh_status()

    def _add_arrows(self):
        size = (50, 50)
        up = Button(text="^", size_hint=(None, None), size=size, pos_hint={"center_x": 0.5, "top": 0.9})
        down = Button(text="v", size_hint=(None, None), size=size, pos_hint={"center_x": 0.5, "y": 0.1})
        left = Button(text="<", size_hint=(None, None), size=size, pos_hint={"x": 0.1, "center_y": 0.5})
        right = Button(text=">", size_hint=(None, None), size=size, pos_hint={"right": 0.9, "center_y": 0.5})

        up.bind(on_press=lambda *_: self._change_layer(1))
        down.bind(on_press=lambda *_: self._change_layer(-1))
        left.bind(on_press=lambda *_: self._rotate("left"))
        right.bind(on_press=lambda *_: self._rotate("right"))

        self.add_widget(up)
        self.add_widget(down)
        self.add_widget(left)
        self.add_widget(right)

    def _change_layer(self, delta):
        self.z_layer = (self.z_layer + delta) % LAYERS
        self._refresh_status()

    def _rotate(self, direction):
        if self.is_rotating:
            return
        current = self.view_names[self.view_index]
        next_view = self.view_transitions[current][direction]
        axis, angle = self._rotation_axis_angle(direction)
        self.is_rotating = True
        self.board.rotation_axis = axis
        anim = Animation(rotation_angle=angle, duration=0.25, t="out_quad")
        anim.bind(on_complete=lambda *_: self._finish_rotation(next_view))
        anim.start(self.board)

    def _finish_rotation(self, next_view):
        self.view_index = self.view_names.index(next_view)
        self.board.rotation_angle = 0.0
        self.is_rotating = False
        self._refresh_status()

    def _rotation_axis_angle(self, direction):
        if direction in ("left", "right"):
            axis = (0.0, 1.0, 0.0)
            angle = 90 if direction == "left" else -90
        else:
            axis = (1.0, 0.0, 0.0)
            angle = 90 if direction == "up" else -90
        return axis, angle

    def _cell_to_world(self, row, col, layer, view_name):
        axes = self.view_axes[view_name]
        ox, oy, oz = axes["origin"]
        rx, ry, rz = axes["right"]
        dx, dy, dz = axes["down"]
        lx, ly, lz = axes["depth"]
        x = ox + col * rx + row * dx + layer * lx
        y = oy + col * ry + row * dy + layer * ly
        z = oz + col * rz + row * dz + layer * lz
        return (x, y, z)

    def _refresh_status(self):
        view = self.view_names[self.view_index]
        self.status.text = f"Layer Z: {self.z_layer}  |  View: {view}"

    def _on_key_down(self, window, key, scancode, codepoint, modifiers):
        is_shift = "shift" in modifiers
        if key == 273:  # up
            if is_shift:
                self._rotate("up")
            else:
                self._change_layer(1)
        elif key == 274:  # down
            if is_shift:
                self._rotate("down")
            else:
                self._change_layer(-1)
        elif key == 276:  # left
            if is_shift:
                self._rotate("left")
        elif key == 275:  # right
            if is_shift:
                self._rotate("right")
        return True


class MyGame(App):
    def build(self):
        return GameRoot()

    def on_start(self):
        try:
            Window.maximize()
        except Exception:
            pass

if __name__ == "__main__":
    MyGame().run()
