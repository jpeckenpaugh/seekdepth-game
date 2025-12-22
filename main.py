from kivy.app import App
from kivy.animation import Animation
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Mesh, Rectangle
from kivy.core.window import Window
import math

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
        self.alive = [
            [[True for _ in range(size)] for _ in range(size)]
            for _ in range(size)
        ]
        self.colors = [
            [
                [self._color_for(x, y, z) for x in range(size)]
                for y in range(size)
            ]
            for z in range(size)
        ]

    def _color_for(self, x, y, z):
        center = (self.size - 1) / 2.0
        dx = x - center
        dy = y - center
        dz = z - center
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        max_dist = math.sqrt(3 * center * center)
        t = dist / max_dist if max_dist else 0.0
        gray = 1.0 * t
        return (gray, gray, gray)

    def remove(self, x, y, z):
        if 0 <= x < self.size and 0 <= y < self.size and 0 <= z < self.size:
            self.alive[z][y][x] = False


class BoardWidget(Widget):
    yaw = NumericProperty(0.0)
    pitch = NumericProperty(0.0)
    view_name = StringProperty("Front")
    layer = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cube_model = None
        self.hit_quads = []
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            yaw=self._redraw,
            pitch=self._redraw,
            view_name=self._redraw,
            layer=self._redraw,
        )

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            self.hit_quads = []
            self._draw_background()
            faces = self._cube_faces()
            draw_faces = []

            for face in faces:
                normal = face["normal"]
                rn = self._rotate_normal(*normal)
                if rn[2] >= 0:
                    continue
                brightness = max(0.0, -rn[2])
                for row in range(GRID_SIZE):
                    for col in range(GRID_SIZE):
                        cube = self._first_cube_on_ray(face, row, col)
                        if cube is None:
                            continue
                        quad, depth = self._cube_face_quad(cube, face)
                        base = self.cube_model.colors[cube[2]][cube[1]][cube[0]]
                        color = self._apply_light(base, brightness)
                        draw_faces.append((depth, color, quad, cube))

            draw_faces.sort(key=lambda item: item[0], reverse=True)
            for _, color, quad, _ in draw_faces:
                Color(*color)
                self._draw_quad(quad)
                Color(0.0, 0.0, 0.0)
                self._draw_outline(quad)

            self.hit_quads = sorted(draw_faces, key=lambda item: item[0])

    def _draw_background(self):
        steps = 20
        width = max(1, int(self.width))
        height = max(1, int(self.height))
        for i in range(steps):
            t = i / (steps - 1)
            r = 0.05 + 0.12 * t
            g = 0.06 + 0.02 * t
            b = 0.18 + 0.22 * t
            Color(r, g, b)
            x = self.x + width * t
            y = self.y
            w = width * (1 - t)
            h = height * (1 - t)
            Rectangle(pos=(x, y), size=(w, h))

    def _rotate_point(self, x, y, z):
        half = GRID_SIZE / 2
        x -= half
        y -= half
        z -= half
        yaw = math.radians(self.yaw)
        pitch = math.radians(self.pitch)
        cos_yaw = math.cos(yaw)
        sin_yaw = math.sin(yaw)
        cos_pitch = math.cos(pitch)
        sin_pitch = math.sin(pitch)
        xz = x * cos_yaw + z * sin_yaw
        zz = -x * sin_yaw + z * cos_yaw
        yz = y * cos_pitch - zz * sin_pitch
        zz2 = y * sin_pitch + zz * cos_pitch
        return xz, yz, zz2

    def _rotate_normal(self, x, y, z):
        yaw = math.radians(self.yaw)
        pitch = math.radians(self.pitch)
        cos_yaw = math.cos(yaw)
        sin_yaw = math.sin(yaw)
        cos_pitch = math.cos(pitch)
        sin_pitch = math.sin(pitch)
        xz = x * cos_yaw + z * sin_yaw
        zz = -x * sin_yaw + z * cos_yaw
        yz = y * cos_pitch - zz * sin_pitch
        zz2 = y * sin_pitch + zz * cos_pitch
        return xz, yz, zz2

    def _project(self, x, y, z):
        rx, ry, rz = self._rotate_point(x, y, z)
        fov = GRID_SIZE * 3.0
        factor = fov / (fov + rz)
        scale = min(self.width, self.height) / (GRID_SIZE * 2.2)
        px = self.center_x + rx * scale * factor
        py = self.center_y - ry * scale * factor
        return px, py

    def _project_with_depth(self, x, y, z):
        rx, ry, rz = self._rotate_point(x, y, z)
        fov = GRID_SIZE * 3.0
        factor = fov / (fov + rz)
        scale = min(self.width, self.height) / (GRID_SIZE * 2.2)
        px = self.center_x + rx * scale * factor
        py = self.center_y - ry * scale * factor
        return px, py, rz

    def _draw_quad(self, points):
        vertices = [
            points[0][0], points[0][1], 0.0, 0.0,
            points[1][0], points[1][1], 1.0, 0.0,
            points[2][0], points[2][1], 1.0, 1.0,
            points[3][0], points[3][1], 0.0, 1.0,
        ]
        Mesh(vertices=vertices, indices=[0, 1, 2, 0, 2, 3], mode="triangles")

    def _draw_outline(self, points):
        Line(points=[
            points[0][0], points[0][1],
            points[1][0], points[1][1],
            points[2][0], points[2][1],
            points[3][0], points[3][1],
            points[0][0], points[0][1],
        ], width=1)


    def _cube_faces(self):
        return [
            {
                "origin": (0, 0, 0),
                "u": (1, 0, 0),
                "v": (0, 1, 0),
                "normal": (0, 0, -1),
                "cube_origin": (0, 0, 0),
                "cube_u": (1, 0, 0),
                "cube_v": (0, 1, 0),
                "cube_depth": (0, 0, 1),
            },
            {
                "origin": (0, 0, GRID_SIZE),
                "u": (1, 0, 0),
                "v": (0, 1, 0),
                "normal": (0, 0, 1),
                "cube_origin": (0, 0, GRID_SIZE - 1),
                "cube_u": (1, 0, 0),
                "cube_v": (0, 1, 0),
                "cube_depth": (0, 0, -1),
            },
            {
                "origin": (0, 0, 0),
                "u": (0, 0, 1),
                "v": (0, 1, 0),
                "normal": (-1, 0, 0),
                "cube_origin": (0, 0, 0),
                "cube_u": (0, 0, 1),
                "cube_v": (0, 1, 0),
                "cube_depth": (1, 0, 0),
            },
            {
                "origin": (GRID_SIZE, 0, 0),
                "u": (0, 0, 1),
                "v": (0, 1, 0),
                "normal": (1, 0, 0),
                "cube_origin": (GRID_SIZE - 1, 0, 0),
                "cube_u": (0, 0, 1),
                "cube_v": (0, 1, 0),
                "cube_depth": (-1, 0, 0),
            },
            {
                "origin": (0, 0, 0),
                "u": (1, 0, 0),
                "v": (0, 0, 1),
                "normal": (0, -1, 0),
                "cube_origin": (0, 0, 0),
                "cube_u": (1, 0, 0),
                "cube_v": (0, 0, 1),
                "cube_depth": (0, 1, 0),
            },
            {
                "origin": (0, GRID_SIZE, 0),
                "u": (1, 0, 0),
                "v": (0, 0, 1),
                "normal": (0, 1, 0),
                "cube_origin": (0, GRID_SIZE - 1, 0),
                "cube_u": (1, 0, 0),
                "cube_v": (0, 0, 1),
                "cube_depth": (0, -1, 0),
            },
        ]

    def _cube_face_quad(self, cube, face):
        x, y, z = cube
        nx, ny, nz = face["normal"]
        ux, uy, uz = face["u"]
        vx, vy, vz = face["v"]
        x0 = x + (1 if nx > 0 else 0)
        y0 = y + (1 if ny > 0 else 0)
        z0 = z + (1 if nz > 0 else 0)
        x1 = x0 + ux
        y1 = y0 + uy
        z1 = z0 + uz
        x2 = x0 + ux + vx
        y2 = y0 + uy + vy
        z2 = z0 + uz + vz
        x3 = x0 + vx
        y3 = y0 + vy
        z3 = z0 + vz
        p0 = self._project_with_depth(x0, y0, z0)
        p1 = self._project_with_depth(x1, y1, z1)
        p2 = self._project_with_depth(x2, y2, z2)
        p3 = self._project_with_depth(x3, y3, z3)
        depth = (p0[2] + p1[2] + p2[2] + p3[2]) / 4.0
        quad = [(p0[0], p0[1]), (p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1])]
        return quad, depth

    def _first_cube_on_ray(self, face, row, col):
        if not self.cube_model:
            return None
        ox, oy, oz = face["cube_origin"]
        ux, uy, uz = face["cube_u"]
        vx, vy, vz = face["cube_v"]
        dx, dy, dz = face["cube_depth"]
        for step in range(GRID_SIZE):
            x = ox + col * ux + row * vx + step * dx
            y = oy + col * uy + row * vy + step * dy
            z = oz + col * uz + row * vz + step * dz
            if 0 <= x < GRID_SIZE and 0 <= y < GRID_SIZE and 0 <= z < GRID_SIZE:
                if self.cube_model.alive[z][y][x]:
                    return (x, y, z)
        return None

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        hit = self._hit_test(touch.pos)
        if hit:
            x, y, z = hit
            self.cube_model.remove(x, y, z)
            self._redraw()
            return True
        return super().on_touch_down(touch)

    def _hit_test(self, pos):
        px, py = pos
        for _, _, quad, cube in self.hit_quads:
            if self._point_in_quad(px, py, quad):
                return cube
        return None

    def _point_in_quad(self, px, py, quad):
        return (
            self._point_in_tri(px, py, quad[0], quad[1], quad[2])
            or self._point_in_tri(px, py, quad[0], quad[2], quad[3])
        )

    def _point_in_tri(self, px, py, a, b, c):
        ax, ay = a
        bx, by = b
        cx, cy = c
        v0x = cx - ax
        v0y = cy - ay
        v1x = bx - ax
        v1y = by - ay
        v2x = px - ax
        v2y = py - ay
        dot00 = v0x * v0x + v0y * v0y
        dot01 = v0x * v1x + v0y * v1y
        dot02 = v0x * v2x + v0y * v2y
        dot11 = v1x * v1x + v1y * v1y
        dot12 = v1x * v2x + v1y * v2y
        denom = dot00 * dot11 - dot01 * dot01
        if denom == 0:
            return False
        inv = 1.0 / denom
        u = (dot11 * dot02 - dot01 * dot12) * inv
        v = (dot00 * dot12 - dot01 * dot02) * inv
        return u >= 0 and v >= 0 and (u + v) <= 1

    def _apply_light(self, base, brightness):
        yellow = (1.0, 0.9, 0.4)
        intensity = 0.35 + 0.65 * brightness
        tint = 0.25 * brightness
        r = min(1.0, base[0] * intensity + yellow[0] * tint)
        g = min(1.0, base[1] * intensity + yellow[1] * tint)
        b = min(1.0, base[2] * intensity + yellow[2] * tint)
        return (r, g, b)


class GameRoot(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.z_layer = 0
        self.view_names = ["Front", "Right", "Back", "Left", "Top", "Bottom"]
        self.view_index = 0
        self.is_rotating = False
        self.cube = CubeModel(GRID_SIZE)
        self.view_transitions = {
            "Front": {"left": "Right", "right": "Left", "up": "Bottom", "down": "Top"},
            "Back": {"left": "Left", "right": "Right", "up": "Bottom", "down": "Top"},
            "Left": {"left": "Front", "right": "Back", "up": "Bottom", "down": "Top"},
            "Right": {"left": "Back", "right": "Front", "up": "Bottom", "down": "Top"},
            "Top": {"left": "Right", "right": "Left", "up": "Front", "down": "Back"},
            "Bottom": {"left": "Right", "right": "Left", "up": "Back", "down": "Front"},
        }
        self.board = BoardWidget(size_hint=(0.8, 0.8), pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.board.cube_model = self.cube
        self.board.pitch = 20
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
        self.is_rotating = True
        current = self.view_names[self.view_index]
        next_view = self.view_transitions[current][direction]
        target_yaw = self.board.yaw
        target_pitch = self.board.pitch
        if direction == "left":
            target_yaw += 90
        elif direction == "right":
            target_yaw -= 90
        elif direction == "up":
            target_pitch += 90
        elif direction == "down":
            target_pitch -= 90
        anim = Animation(yaw=target_yaw, pitch=target_pitch, duration=0.25, t="out_quad")
        anim.bind(on_complete=lambda *_: self._finish_rotation(next_view))
        anim.start(self.board)

    def _finish_rotation(self, next_view):
        self.view_index = self.view_names.index(next_view)
        self.is_rotating = False
        self._refresh_status()

    def _refresh_status(self):
        view = self.view_names[self.view_index]
        self.status.text = f"Layer Z: {self.z_layer}  |  View: {view}"
        self.board.view_name = view
        self.board.layer = self.z_layer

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
