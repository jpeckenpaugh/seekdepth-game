from kivy.app import App
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.properties import ListProperty, NumericProperty, StringProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Mesh, Rectangle
from kivy.core.window import Window
import math
import random

GRID_SIZE = 10
LAYERS = 10


class CubeModel:
    def __init__(self, size):
        self.size = size
        self.reset()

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

    def reset(self):
        size = self.size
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

    def remove(self, x, y, z):
        if 0 <= x < self.size and 0 <= y < self.size and 0 <= z < self.size:
            self.alive[z][y][x] = False

    def set_alive(self, x, y, z, alive):
        if 0 <= x < self.size and 0 <= y < self.size and 0 <= z < self.size:
            self.alive[z][y][x] = alive


class BoardWidget(Widget):
    yaw = NumericProperty(0.0)
    pitch = NumericProperty(0.0)
    base_pitch = NumericProperty(0.0)
    front_vec = ListProperty([0.0, 0.0, 1.0])
    up_vec = ListProperty([0.0, -1.0, 0.0])
    right_vec = ListProperty([1.0, 0.0, 0.0])
    view_name = StringProperty("Front")
    layer = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cube_model = None
        self.hit_quads = []
        self.selected_cube = None
        self.select_color = (1.0, 1.0, 1.0)
        self.on_remove_one = None
        self.on_remove_done = None
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            yaw=self._redraw,
            pitch=self._redraw,
            base_pitch=self._redraw,
            front_vec=self._redraw,
            up_vec=self._redraw,
            right_vec=self._redraw,
            view_name=self._redraw,
            layer=self._redraw,
        )

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            self.hit_quads = []
            faces = self._cube_face_defs()
            draw_faces = []

            for face in faces:
                normal = face["normal"]
                rn = self._rotate_normal(*normal)
                brightness = max(0.0, -rn[2])
                for z in range(GRID_SIZE):
                    for y in range(GRID_SIZE):
                        for x in range(GRID_SIZE):
                            if not self.cube_model.alive[z][y][x]:
                                continue
                            if not self._is_face_exposed(x, y, z, face):
                                continue
                            quad, depth = self._cube_face_quad((x, y, z), face)
                            base = self.cube_model.colors[z][y][x]
                            color = self._apply_light(base, brightness)
                            draw_faces.append((depth, color, quad, (x, y, z), face["normal"]))

            draw_faces.sort(key=lambda item: item[0], reverse=True)
            for _, color, quad, cube, normal in draw_faces:
                if self.selected_cube == cube:
                    Color(*self.select_color)
                else:
                    Color(*color)
                self._draw_quad(quad)
                Color(0.0, 0.0, 0.0)
                self._draw_outline(quad)

            self.hit_quads = draw_faces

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
        right, up, front = self._basis_vectors()
        xz = x * right[0] + y * right[1] + z * right[2]
        yz = x * up[0] + y * up[1] + z * up[2]
        zz = x * front[0] + y * front[1] + z * front[2]
        return self._apply_base_pitch(xz, yz, zz)

    def _rotate_normal(self, x, y, z):
        right, up, front = self._basis_vectors()
        xz = x * right[0] + y * right[1] + z * right[2]
        yz = x * up[0] + y * up[1] + z * up[2]
        zz = x * front[0] + y * front[1] + z * front[2]
        return self._apply_base_pitch(xz, yz, zz)

    def _apply_base_pitch(self, x, y, z):
        pitch = math.radians(self.base_pitch)
        cos_pitch = math.cos(pitch)
        sin_pitch = math.sin(pitch)
        yz = y * cos_pitch - z * sin_pitch
        zz = y * sin_pitch + z * cos_pitch
        return x, yz, zz

    def _basis_vectors(self):
        right = self._normalize_vec(self.right_vec)
        up = self._normalize_vec(self.up_vec)
        front = self._normalize_vec(self.front_vec)
        return right, up, front

    def _normalize_vec(self, vec):
        x, y, z = vec
        length = math.sqrt(x * x + y * y + z * z)
        if length == 0:
            return (0.0, 0.0, 1.0)
        return (x / length, y / length, z / length)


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

    def _draw_outline(self, points, width=1):
        Line(points=[
            points[0][0], points[0][1],
            points[1][0], points[1][1],
            points[2][0], points[2][1],
            points[3][0], points[3][1],
            points[0][0], points[0][1],
        ], width=width)


    def _cube_face_defs(self):
        return [
            {
                "u": (1, 0, 0),
                "v": (0, 1, 0),
                "normal": (0, 0, -1),
                "neighbor": (0, 0, -1),
            },
            {
                "u": (1, 0, 0),
                "v": (0, 1, 0),
                "normal": (0, 0, 1),
                "neighbor": (0, 0, 1),
            },
            {
                "u": (0, 0, 1),
                "v": (0, 1, 0),
                "normal": (-1, 0, 0),
                "neighbor": (-1, 0, 0),
            },
            {
                "u": (0, 0, 1),
                "v": (0, 1, 0),
                "normal": (1, 0, 0),
                "neighbor": (1, 0, 0),
            },
            {
                "u": (1, 0, 0),
                "v": (0, 0, 1),
                "normal": (0, -1, 0),
                "neighbor": (0, -1, 0),
            },
            {
                "u": (1, 0, 0),
                "v": (0, 0, 1),
                "normal": (0, 1, 0),
                "neighbor": (0, 1, 0),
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

    def _is_face_exposed(self, x, y, z, face):
        dx, dy, dz = face["neighbor"]
        nx = x + dx
        ny = y + dy
        nz = z + dz
        if nx < 0 or nx >= GRID_SIZE or ny < 0 or ny >= GRID_SIZE or nz < 0 or nz >= GRID_SIZE:
            return True
        return not self.cube_model.alive[nz][ny][nx]

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        hit = self._hit_test(touch.pos)
        if hit:
            cube, normal = hit
            if self.selected_cube == cube:
                x, y, z = cube
                self._remove_ray(x, y, z, normal)
                self.selected_cube = None
            else:
                self.selected_cube = cube
            self._redraw()
            return True
        return super().on_touch_down(touch)

    def _hit_test(self, pos):
        px, py = pos
        for _, _, quad, cube, normal in reversed(self.hit_quads):
            if self._point_in_quad(px, py, quad):
                if self._is_selectable_by_view(cube):
                    return (cube, normal)
                return None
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

    def _is_selectable_by_view(self, cube):
        x, y, z = cube
        fx, fy, fz = self._view_forward()
        ax, ay, az = abs(fx), abs(fy), abs(fz)
        if ax >= ay and ax >= az:
            if fx > 0:
                return not any(self.cube_model.alive[z][y][ix] for ix in range(0, x))
            return not any(self.cube_model.alive[z][y][ix] for ix in range(x + 1, GRID_SIZE))
        if ay >= ax and ay >= az:
            if fy > 0:
                return not any(self.cube_model.alive[z][iy][x] for iy in range(0, y))
            return not any(self.cube_model.alive[z][iy][x] for iy in range(y + 1, GRID_SIZE))
        if fz > 0:
            return not any(self.cube_model.alive[iz][y][x] for iz in range(0, z))
        return not any(self.cube_model.alive[iz][y][x] for iz in range(z + 1, GRID_SIZE))

    def _view_forward(self):
        fx, fy, fz = self.front_vec
        return self._normalize_vec((fx, fy, fz))

    def _remove_ray(self, x, y, z, normal):
        dx, dy, dz = (-normal[0], -normal[1], -normal[2])
        cells = []
        step = 0
        while True:
            cx = x + dx * step
            cy = y + dy * step
            cz = z + dz * step
            if cx < 0 or cx >= GRID_SIZE or cy < 0 or cy >= GRID_SIZE or cz < 0 or cz >= GRID_SIZE:
                break
            if not self.cube_model.alive[cz][cy][cx]:
                break
            cells.append((cx, cy, cz))
            step += 1
        total = len(cells)
        for idx, cell in enumerate(cells):
            Clock.schedule_once(lambda _, c=cell, i=idx, t=total: self._remove_one(c, i, t), idx * 0.05)

    def _remove_one(self, cell, idx, total):
        x, y, z = cell
        self.cube_model.remove(x, y, z)
        if self.on_remove_one:
            self.on_remove_one()
        if self.on_remove_done and idx == total - 1:
            self.on_remove_done()
        self._redraw()

    def _apply_light(self, base, brightness):
        yellow = (1.0, 0.9, 0.4)
        intensity = 0.35 + 0.65 * brightness
        tint = 0.25 * brightness
        r = min(1.0, base[0] * intensity + yellow[0] * tint)
        g = min(1.0, base[1] * intensity + yellow[1] * tint)
        b = min(1.0, base[2] * intensity + yellow[2] * tint)
        return (r, g, b)


class BackgroundWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            width = max(1, int(self.width))
            height = max(1, int(self.height))
            steps = 80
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


class ScoreCard(Widget):
    def __init__(self, title, color, **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.card_color = color
        self.label = Label(color=(1, 1, 1, 1), font_size=48)
        self.add_widget(self.label)
        self.bind(pos=self._redraw, size=self._redraw)

    def set_score(self, score):
        self.label.text = f"{self.title}\nScore: {score}"

    def set_active(self, active):
        self.active = active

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


class GameRoot(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_player = 0
        self.scores = [0, 0]
        self.z_layer = 0
        self.view_names = ["Front", "Right", "Back", "Left", "Top", "Bottom"]
        self.view_index = 0
        self.is_rotating = False
        self.cube = CubeModel(GRID_SIZE)
        self.front_vec = (0, 0, 1)
        self.up_vec = (0, -1, 0)
        self.right_vec = (1, 0, 0)
        self.pending_vectors = None
        self.face_from_vec = {
            (0, 0, 1): "Front",
            (0, 0, -1): "Back",
            (1, 0, 0): "Right",
            (-1, 0, 0): "Left",
            (0, -1, 0): "Top",
            (0, 1, 0): "Bottom",
        }
        self.background = BackgroundWidget(size_hint=(1, 1))
        self.add_widget(self.background)

        self.board = BoardWidget(size_hint=(0.8, 0.8), pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.board.cube_model = self.cube
        self.board.base_pitch = 20
        self.board.pitch = 0
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.board.on_remove_one = self._on_cube_removed
        self.board.on_remove_done = self._advance_turn
        self.add_widget(self.board)

        self.p1_card = ScoreCard(
            "Player 1",
            (0.2, 0.85, 0.8, 1),
            size_hint=(None, None),
            size=(440, 160),
            pos_hint={"x": 0.02, "top": 0.98},
        )
        self.add_widget(self.p1_card)

        self.p2_card = ScoreCard(
            "Player 2",
            (0.75, 0.45, 0.9, 1),
            size_hint=(None, None),
            size=(440, 160),
            pos_hint={"right": 0.98, "top": 0.98},
        )
        self.add_widget(self.p2_card)

        Window.bind(on_key_down=self._on_key_down)
        Window.bind(on_resize=lambda *_: self.board._redraw())
        self._refresh_status()
        Clock.schedule_once(lambda *_: self.board._redraw(), 0)

    def _rotate(self, direction):
        if self.is_rotating:
            return
        self.is_rotating = True
        axis, angle = self._rotation_axis_angle(direction)
        target_front = self._rotate_vec(self.front_vec, axis, angle)
        target_up = self._rotate_vec(self.up_vec, axis, angle)
        target_right = self._rotate_vec(self.right_vec, axis, angle)
        self.pending_vectors = (target_front, target_up, target_right)
        anim = Animation(
            front_vec=list(target_front),
            up_vec=list(target_up),
            right_vec=list(target_right),
            duration=0.25,
            t="out_quad",
        )
        anim.bind(on_complete=lambda *_: self._finish_rotation(direction))
        anim.start(self.board)

    def _finish_rotation(self, direction):
        if self.pending_vectors:
            self.front_vec, self.up_vec, self.right_vec = self.pending_vectors
            self.pending_vectors = None
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.view_index = self.view_names.index(self.face_from_vec[self.front_vec])
        self.is_rotating = False
        self._refresh_status()

    def _refresh_status(self):
        view = self.view_names[self.view_index]
        self.board.view_name = view
        self.board.layer = self.z_layer
        self.p1_card.set_score(self.scores[0])
        self.p2_card.set_score(self.scores[1])
        self.p1_card.set_active(self.current_player == 0)
        self.p2_card.set_active(self.current_player == 1)
        self.board.select_color = (0.2, 0.85, 0.8) if self.current_player == 0 else (0.75, 0.45, 0.9)

    def _rotate_orientation(self, direction):
        axis, angle = self._rotation_axis_angle(direction)
        self.front_vec = self._rotate_vec(self.front_vec, axis, angle)
        self.up_vec = self._rotate_vec(self.up_vec, axis, angle)
        self.right_vec = self._rotate_vec(self.right_vec, axis, angle)

    def _rotation_axis_angle(self, direction):
        if direction in ("left", "right"):
            axis = self.up_vec
            angle = 90 if direction == "right" else -90
        else:
            axis = self.right_vec
            angle = 90 if direction == "up" else -90
        return axis, angle

    def _rotate_vec(self, vec, axis, angle_deg):
        angle = math.radians(angle_deg)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        ax, ay, az = axis
        vx, vy, vz = vec
        dot = ax * vx + ay * vy + az * vz
        cross_x = ay * vz - az * vy
        cross_y = az * vx - ax * vz
        cross_z = ax * vy - ay * vx
        rx = vx * cos_a + cross_x * sin_a + ax * dot * (1 - cos_a)
        ry = vy * cos_a + cross_y * sin_a + ay * dot * (1 - cos_a)
        rz = vz * cos_a + cross_z * sin_a + az * dot * (1 - cos_a)
        return (int(round(rx)), int(round(ry)), int(round(rz)))


    def _on_key_down(self, window, key, scancode, codepoint, modifiers):
        if key == 273:  # up
            self._rotate("up")
        elif key == 274:  # down
            self._rotate("down")
        elif key == 276:  # left
            self._rotate("left")
        elif key == 275:  # right
            self._rotate("right")
        elif codepoint and codepoint.lower() == "n":
            self._new_game()
        return True

    def _on_cube_removed(self):
        self.scores[self.current_player] += 1
        self._refresh_status()

    def _advance_turn(self):
        self.current_player = 1 - self.current_player
        self._refresh_status()

    def _new_game(self):
        self.cube.reset()
        self.scores = [0, 0]
        self.current_player = 0
        self.front_vec = (0, 0, 1)
        self.up_vec = (0, -1, 0)
        self.right_vec = (1, 0, 0)
        self.view_index = self.view_names.index("Front")
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.board.selected_cube = None
        self._refresh_status()
        self._animate_new_game()

    def _animate_new_game(self):
        size = self.cube.size
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    self.cube.set_alive(x, y, z, False)

        center_a = (size // 2) - 1
        center_b = size // 2
        shells = {}
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    dist = max(
                        min(abs(x - center_a), abs(x - center_b)),
                        min(abs(y - center_a), abs(y - center_b)),
                        min(abs(z - center_a), abs(z - center_b)),
                    )
                    shells.setdefault(dist, []).append((x, y, z))

        shell_keys = sorted(shells.keys())
        self._play_shell_sequence(shells, shell_keys, 0)

    def _play_shell_sequence(self, shells, shell_keys, index):
        if index >= len(shell_keys):
            self._reset_view_orientation()
            return
        cells = shells[shell_keys[index]]
        self._add_shell(cells)
        if index == len(shell_keys) - 1:
            self._reset_view_orientation()
            return
        Clock.schedule_once(
            lambda *_: self._shell_rotation("right", shells, shell_keys, index + 1),
            0.15,
        )

    def _add_shell(self, cells):
        for x, y, z in cells:
            self.cube.set_alive(x, y, z, True)
        self.board._redraw()

    def _shell_rotation(self, direction, shells=None, shell_keys=None, next_index=None):
        axis, angle = self._rotation_axis_angle(direction)
        target_front = self._rotate_vec(self.front_vec, axis, angle)
        target_up = self._rotate_vec(self.up_vec, axis, angle)
        target_right = self._rotate_vec(self.right_vec, axis, angle)
        anim = Animation(
            front_vec=list(target_front),
            up_vec=list(target_up),
            right_vec=list(target_right),
            duration=0.25,
            t="out_quad",
        )
        if shells is not None and shell_keys is not None and next_index is not None:
            anim.bind(
                on_complete=lambda *_: self._after_shell_rotation(
                    shells, shell_keys, next_index, target_front, target_up, target_right
                )
            )
        anim.start(self.board)

    def _after_shell_rotation(self, shells, shell_keys, next_index, front, up, right):
        self.front_vec = front
        self.up_vec = up
        self.right_vec = right
        self.board.front_vec = list(front)
        self.board.up_vec = list(up)
        self.board.right_vec = list(right)
        self._play_shell_sequence(shells, shell_keys, next_index)

    def _reset_view_orientation(self):
        self.front_vec = (0, 0, 1)
        self.up_vec = (0, -1, 0)
        self.right_vec = (1, 0, 0)
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.view_index = self.view_names.index("Front")
        self._refresh_status()


class MyGame(App):
    def build(self):
        return GameRoot()

    def on_start(self):
        try:
            Window.maximize()
        except Exception:
            pass
        self._last_size = Window.size
        self._stable_ticks = 0
        Clock.schedule_interval(self._stabilize_layout, 0.05)
        if self.root:
            self.root._new_game()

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
    MyGame().run()
