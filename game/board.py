import math
import random
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Mesh, Rectangle

from game.model import CellType


class BoardWidget(Widget):
    yaw = NumericProperty(0.0)
    pitch = NumericProperty(0.0)
    base_pitch = NumericProperty(0.0)
    base_yaw = NumericProperty(0.0)
    front_vec = ListProperty([0.0, 0.0, 1.0])
    up_vec = ListProperty([0.0, -1.0, 0.0])
    right_vec = ListProperty([1.0, 0.0, 0.0])
    view_name = StringProperty("Front")
    layer = NumericProperty(0)
    shake_offset = ListProperty([0.0, 0.0])
    show_cleared_only = BooleanProperty(False)
    input_enabled = BooleanProperty(True)
    debug_hits = BooleanProperty(False)

    def __init__(self, grid_size, **kwargs):
        super().__init__(**kwargs)
        self.grid_size = grid_size
        self.cube_model = None
        self.hit_quads = []
        self.selected_cube = None
        self.selected_normal = None
        self.select_color = (1.0, 1.0, 1.0)
        self.current_player_id = None
        self.player_colors = {
            0: (0.2, 0.85, 0.8, 1.0),
            1: (0.75, 0.45, 0.9, 1.0),
        }
        self.removed_this_turn = []
        self.removed_last_turn = []
        self.show_removed_borders = False
        self.removed_cells = []
        self.pending_removals = 0
        self.sequence_active = False
        self.removal_pause_steps = 0
        self._rumble_anim = None
        self.on_remove_one = None
        self.on_remove_done = None
        self.on_power_trigger = None
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            yaw=self._redraw,
            pitch=self._redraw,
            base_pitch=self._redraw,
            base_yaw=self._redraw,
            front_vec=self._redraw,
            up_vec=self._redraw,
            right_vec=self._redraw,
            shake_offset=self._redraw,
            view_name=self._redraw,
            layer=self._redraw,
            show_cleared_only=self._redraw,
            input_enabled=self._redraw,
            debug_hits=self._redraw,
        )
        self._shake_anim = None
        self._triggered_multipliers = {}

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            self.hit_quads = []
            if self.show_cleared_only:
                self._draw_cleared_view()
                self.hit_quads = []
                return
            faces = self._cube_face_defs()
            draw_faces = []

            for face in faces:
                normal = face["normal"]
                rn = self._rotate_normal(*normal)
                brightness = max(0.0, -rn[2])
                for z in range(self.grid_size):
                    for y in range(self.grid_size):
                        for x in range(self.grid_size):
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
                face_idx = self._face_index_from_normal(normal)
                mark = self.cube_model.face_marks[cube[2]][cube[1]][cube[0]][face_idx]
                if mark is None:
                    Color(0.0, 0.0, 0.0)
                    self._draw_outline(quad)
                else:
                    mark_color = self.player_colors.get(mark, (0.0, 0.0, 0.0, 1.0))
                    Color(*mark_color)
                    self._draw_outline(quad)
                    if (cube in self._triggered_multipliers) and self.cube_model.cell_types[cube[2]][cube[1]][cube[0]] != CellType.NORMAL:
                        fill = (mark_color[0], mark_color[1], mark_color[2], 0.2)
                        Color(*fill)
                        self._draw_quad(quad)

            self._draw_removed_ghosts()
            if self.show_removed_borders:
                self._draw_removed_history()

            if self.debug_hits:
                self._draw_debug_face_grid()

            self.hit_quads = draw_faces

    def _rotate_point(self, x, y, z):
        half = self.grid_size / 2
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
        yaw = math.radians(self.base_yaw)
        cos_yaw = math.cos(yaw)
        sin_yaw = math.sin(yaw)
        xr = x * cos_yaw + zz * sin_yaw
        zr = -x * sin_yaw + zz * cos_yaw
        return xr, yz, zr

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
        fov = self.grid_size * 3.0
        factor = fov / (fov + rz)
        scale = min(self.width, self.height) / (self.grid_size * 1.6)
        px = self.center_x + rx * scale * factor
        py = self.center_y - ry * scale * factor
        px += self.shake_offset[0]
        py += self.shake_offset[1]
        return px, py

    def _project_with_depth(self, x, y, z):
        rx, ry, rz = self._rotate_point(x, y, z)
        fov = self.grid_size * 3.0
        factor = fov / (fov + rz)
        scale = min(self.width, self.height) / (self.grid_size * 1.6)
        px = self.center_x + rx * scale * factor
        py = self.center_y - ry * scale * factor
        px += self.shake_offset[0]
        py += self.shake_offset[1]
        return px, py, rz

    def shake(self):
        if self._shake_anim:
            self._shake_anim.cancel(self)
        offsets = [(6, 0), (-6, 0), (4, 3), (-4, -3), (2, 0), (0, 0)]
        anim = None
        for dx, dy in offsets:
            step = Animation(shake_offset=[dx, dy], duration=0.03, t="out_quad")
            anim = step if anim is None else anim + step
        self._shake_anim = anim
        anim.start(self)

    def rumble(self):
        if self._rumble_anim:
            self._rumble_anim.cancel(self)
        offsets = [(2, 0), (-2, 0), (1, 1), (-1, -1), (0, 0)]
        anim = None
        for dx, dy in offsets:
            step = Animation(shake_offset=[dx, dy], duration=0.02, t="out_quad")
            anim = step if anim is None else anim + step
        self._rumble_anim = anim
        anim.start(self)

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
            {"u": (1, 0, 0), "v": (0, 1, 0), "normal": (0, 0, -1), "neighbor": (0, 0, -1)},
            {"u": (1, 0, 0), "v": (0, 1, 0), "normal": (0, 0, 1), "neighbor": (0, 0, 1)},
            {"u": (0, 0, 1), "v": (0, 1, 0), "normal": (-1, 0, 0), "neighbor": (-1, 0, 0)},
            {"u": (0, 0, 1), "v": (0, 1, 0), "normal": (1, 0, 0), "neighbor": (1, 0, 0)},
            {"u": (1, 0, 0), "v": (0, 0, 1), "normal": (0, -1, 0), "neighbor": (0, -1, 0)},
            {"u": (1, 0, 0), "v": (0, 0, 1), "normal": (0, 1, 0), "neighbor": (0, 1, 0)},
        ]

    def _face_index_from_normal(self, normal):
        return {
            (0, 0, -1): 0,
            (0, 0, 1): 1,
            (-1, 0, 0): 2,
            (1, 0, 0): 3,
            (0, -1, 0): 4,
            (0, 1, 0): 5,
        }[normal]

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
        if nx < 0 or nx >= self.grid_size or ny < 0 or ny >= self.grid_size or nz < 0 or nz >= self.grid_size:
            return True
        return not self.cube_model.alive[nz][ny][nx]

    def on_touch_down(self, touch):
        if not self.input_enabled:
            return True
        if self.show_cleared_only:
            return True
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        hit = self._hit_test(touch.pos)
        if hit:
            cube, normal = hit
            if self.selected_cube == cube:
                x, y, z = cube
                self._remove_ray(x, y, z, normal)
                self.selected_cube = None
                self.selected_normal = None
            else:
                self.selected_cube = cube
                self.selected_normal = normal
            self._redraw()
            return True
        return super().on_touch_down(touch)

    def _hit_test(self, pos):
        px, py = pos
        face = self._view_face_def()
        if face is None:
            return None
        best_hit = None
        best_depth = None
        fallback_hit = None
        fallback_depth = None
        pad = 2.0
        for z in range(self.grid_size):
            for y in range(self.grid_size):
                for x in range(self.grid_size):
                    if not self.cube_model.alive[z][y][x]:
                        continue
                    cube = (x, y, z)
                    if not self._is_selectable_by_view(cube):
                        continue
                    if not self._is_face_exposed(x, y, z, face):
                        continue
                    quad, depth = self._cube_face_quad(cube, face)
                    if self._point_in_quad(px, py, quad):
                        if best_depth is None or depth < best_depth:
                            best_depth = depth
                            best_hit = (cube, face["normal"])
                        continue
                    minx = min(p[0] for p in quad) - pad
                    maxx = max(p[0] for p in quad) + pad
                    miny = min(p[1] for p in quad) - pad
                    maxy = max(p[1] for p in quad) + pad
                    if minx <= px <= maxx and miny <= py <= maxy:
                        if fallback_depth is None or depth < fallback_depth:
                            fallback_depth = depth
                            fallback_hit = (cube, face["normal"])
        return best_hit or fallback_hit

    def _view_face_def(self):
        fx, fy, fz = self._view_forward()
        ax, ay, az = abs(fx), abs(fy), abs(fz)
        if ax >= ay and ax >= az:
            normal = (-1, 0, 0) if fx > 0 else (1, 0, 0)
        elif ay >= ax and ay >= az:
            normal = (0, -1, 0) if fy > 0 else (0, 1, 0)
        else:
            normal = (0, 0, -1) if fz > 0 else (0, 0, 1)
        for face in self._cube_face_defs():
            if face["normal"] == normal:
                return face
        return None

    def _draw_debug_face_grid(self):
        face = self._view_face_def()
        if face is None:
            return
        Color(1.0, 0.2, 0.2, 0.35)
        for z in range(self.grid_size):
            for y in range(self.grid_size):
                for x in range(self.grid_size):
                    if not self.cube_model.alive[z][y][x]:
                        continue
                    if not self._is_selectable_by_view((x, y, z)):
                        continue
                    if not self._is_face_exposed(x, y, z, face):
                        continue
                    quad, _ = self._cube_face_quad((x, y, z), face)
                    self._draw_outline(quad, width=1)

    def _point_in_quad(self, px, py, quad):
        return self._point_in_tri(px, py, quad[0], quad[1], quad[2]) or self._point_in_tri(px, py, quad[0], quad[2], quad[3])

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
            return not any(self.cube_model.alive[z][y][ix] for ix in range(x + 1, self.grid_size))
        if ay >= ax and ay >= az:
            if fy > 0:
                return not any(self.cube_model.alive[z][iy][x] for iy in range(0, y))
            return not any(self.cube_model.alive[z][iy][x] for iy in range(y + 1, self.grid_size))
        if fz > 0:
            return not any(self.cube_model.alive[iz][y][x] for iz in range(0, z))
        return not any(self.cube_model.alive[iz][y][x] for iz in range(z + 1, self.grid_size))

    def has_selectable_moves(self):
        size = self.grid_size
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if not self.cube_model.alive[z][y][x]:
                        continue
                    if self._is_selectable_by_view((x, y, z)):
                        return True
        return False

    def _view_forward(self):
        fx, fy, fz = self.front_vec
        return self._normalize_vec((fx, fy, fz))

    def _remove_ray(self, x, y, z, normal, ignore_gaps=False, start_offset=0):
        dx, dy, dz = (-normal[0], -normal[1], -normal[2])
        cells = []
        step = start_offset
        while True:
            cx = x + dx * step
            cy = y + dy * step
            cz = z + dz * step
            if cx < 0 or cx >= self.grid_size or cy < 0 or cy >= self.grid_size or cz < 0 or cz >= self.grid_size:
                break
            if self.cube_model.alive[cz][cy][cx]:
                cells.append((cx, cy, cz))
            elif not ignore_gaps:
                break
            step += 1
        if cells:
            if not self.sequence_active:
                self.sequence_active = True
            self.pending_removals += len(cells)
            delay = 0.0
            for idx, cell in enumerate(cells):
                delay += 0.05
                if self.removal_pause_steps > 0:
                    delay += self.removal_pause_steps * 0.05
                    self.removal_pause_steps = 0
                Clock.schedule_once(lambda _, c=cell: self._remove_one(c), delay)

    def _remove_one(self, cell):
        x, y, z = cell
        cell_type = self.cube_model.cell_types[z][y][x]
        self.cube_model.remove(x, y, z)
        if self.current_player_id is not None:
            self.cube_model.mark_neighbor_faces(x, y, z, self.current_player_id)
            self.removed_this_turn.append((x, y, z, self.current_player_id))
            self.removed_cells.append((x, y, z, self.current_player_id))
            if cell_type != CellType.NORMAL:
                self._triggered_multipliers[(x, y, z)] = self.current_player_id
        if self._adjacent_special(x, y, z) and self.cube_model.cell_types[z][y][x] == CellType.NORMAL:
            self.rumble()
        self._trigger_multiplier(x, y, z)
        if self.on_remove_one:
            self.on_remove_one()
        if self.pending_removals > 0:
            self.pending_removals -= 1
        if self.sequence_active and self.pending_removals == 0:
            self.sequence_active = False
            if self.on_remove_done:
                self.on_remove_done()
        self._redraw()

    def _adjacent_special(self, x, y, z):
        for nx, ny, nz in [
            (x, y, z - 1),
            (x, y, z + 1),
            (x - 1, y, z),
            (x + 1, y, z),
            (x, y - 1, z),
            (x, y + 1, z),
        ]:
            if 0 <= nx < self.grid_size and 0 <= ny < self.grid_size and 0 <= nz < self.grid_size:
                if self.cube_model.alive[nz][ny][nx]:
                    if self.cube_model.cell_types[nz][ny][nx] != CellType.NORMAL:
                        return True
        return False

    def clear_turn_ghosts(self):
        self.removed_last_turn = self.removed_this_turn
        self.removed_this_turn = []
        self._redraw()

    def _draw_removed_ghosts(self):
        for x, y, z, player_id in self.removed_last_turn + self.removed_this_turn:
            color = self.player_colors.get(player_id, (1.0, 1.0, 1.0, 1.0))
            if (x, y, z) in self._triggered_multipliers:
                fill = (color[0], color[1], color[2], 0.2)
                Color(*fill)
                for face in self._cube_face_defs():
                    quad, _ = self._cube_face_quad((x, y, z), face)
                    self._draw_quad(quad)
            Color(*color)
            for line in self._cube_outline_lines(x, y, z):
                Line(points=line, width=1)

    def _draw_removed_history(self):
        for x, y, z, player_id in self.removed_cells:
            color = self.player_colors.get(player_id, (1.0, 1.0, 1.0, 0.5))
            if (x, y, z) in self._triggered_multipliers:
                fill = (color[0], color[1], color[2], 0.2)
                Color(*fill)
                for face in self._cube_face_defs():
                    quad, _ = self._cube_face_quad((x, y, z), face)
                    self._draw_quad(quad)
            Color(*color)
            for line in self._cube_outline_lines(x, y, z):
                Line(points=line, width=1)

    def _draw_cleared_view(self):
        self._draw_cube_frame_outline()
        faces = self._cube_face_defs()
        draw_faces = []
        for x, y, z, player_id in self.removed_cells:
            cell_type = self.cube_model.cell_types[z][y][x]
            for face in faces:
                quad, depth = self._cube_face_quad((x, y, z), face)
                draw_faces.append((depth, quad, (x, y, z), player_id, cell_type))
        draw_faces.sort(key=lambda item: item[0], reverse=True)
        for _, quad, cube, player_id, cell_type in draw_faces:
            if cell_type != CellType.NORMAL:
                fill = self._special_cell_color(cell_type)
                fill = (fill[0], fill[1], fill[2], 0.18)
            else:
                base = self.player_colors.get(player_id, (1.0, 1.0, 1.0, 1.0))
                fill = (base[0], base[1], base[2], 0.15)
            Color(*fill)
            self._draw_quad(quad)
            outline = self.player_colors.get(player_id, (0.0, 0.0, 0.0, 1.0))
            Color(outline[0], outline[1], outline[2], 0.9)
            self._draw_outline(quad, width=2)

        if self.selected_cube and self.selected_normal:
            x, y, z = self.selected_cube
            for face in faces:
                quad, _ = self._cube_face_quad((x, y, z), face)
                Color(0.85, 0.85, 0.85, 0.2)
                self._draw_quad(quad)
                Color(0.9, 0.9, 0.9, 0.9)
                self._draw_outline(quad, width=2)
            for cx, cy, cz in self._pending_clear_cells():
                Color(0.8, 0.8, 0.8, 0.6)
                for line in self._cube_outline_lines(cx, cy, cz):
                    Line(points=line, width=1)

    def _pending_clear_cells(self):
        if not self.selected_cube or not self.selected_normal:
            return []
        x, y, z = self.selected_cube
        dx, dy, dz = (-self.selected_normal[0], -self.selected_normal[1], -self.selected_normal[2])
        cells = []
        step = 0
        while True:
            cx = x + dx * step
            cy = y + dy * step
            cz = z + dz * step
            if cx < 0 or cx >= self.grid_size or cy < 0 or cy >= self.grid_size or cz < 0 or cz >= self.grid_size:
                break
            if self.cube_model.alive[cz][cy][cx]:
                cells.append((cx, cy, cz))
            else:
                break
            step += 1
        return cells

    def _draw_cube_frame_outline(self):
        corners = [
            (0, 0, 0),
            (self.grid_size, 0, 0),
            (self.grid_size, self.grid_size, 0),
            (0, self.grid_size, 0),
            (0, 0, self.grid_size),
            (self.grid_size, 0, self.grid_size),
            (self.grid_size, self.grid_size, self.grid_size),
            (0, self.grid_size, self.grid_size),
        ]
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]
        Color(0.0, 0.0, 0.0, 0.25)
        for a, b in edges:
            p0 = self._project(*corners[a])
            p1 = self._project(*corners[b])
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)

        for y in range(self.grid_size + 1):
            p0 = self._project(0, y, 0)
            p1 = self._project(self.grid_size, y, 0)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(0, y, self.grid_size)
            p3 = self._project(self.grid_size, y, self.grid_size)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)
        for x in range(self.grid_size + 1):
            p0 = self._project(x, 0, 0)
            p1 = self._project(x, self.grid_size, 0)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(x, 0, self.grid_size)
            p3 = self._project(x, self.grid_size, self.grid_size)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)
        for z in range(self.grid_size + 1):
            p0 = self._project(0, 0, z)
            p1 = self._project(self.grid_size, 0, z)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(0, self.grid_size, z)
            p3 = self._project(self.grid_size, self.grid_size, z)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)
        for x in range(self.grid_size + 1):
            p0 = self._project(x, 0, 0)
            p1 = self._project(x, 0, self.grid_size)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(x, self.grid_size, 0)
            p3 = self._project(x, self.grid_size, self.grid_size)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)
        for y in range(self.grid_size + 1):
            p0 = self._project(0, y, 0)
            p1 = self._project(0, y, self.grid_size)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(self.grid_size, y, 0)
            p3 = self._project(self.grid_size, y, self.grid_size)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)
        for z in range(self.grid_size + 1):
            p0 = self._project(0, 0, z)
            p1 = self._project(0, self.grid_size, z)
            Line(points=[p0[0], p0[1], p1[0], p1[1]], width=1)
            p2 = self._project(self.grid_size, 0, z)
            p3 = self._project(self.grid_size, self.grid_size, z)
            Line(points=[p2[0], p2[1], p3[0], p3[1]], width=1)

    def _special_cell_color(self, cell_type):
        colors = {
            CellType.MULTI_2X: (0.25, 0.9, 0.6, 1.0),
            CellType.MULTI_4X: (1.0, 0.85, 0.2, 1.0),
            CellType.MULTI_2X_POWER: (0.35, 0.75, 1.0, 1.0),
            CellType.MULTI_4X_POWER: (1.0, 0.55, 0.2, 1.0),
        }
        return colors.get(cell_type, (0.8, 0.8, 0.8, 0.85))


    def _cube_outline_lines(self, x, y, z):
        corners = [
            (x, y, z),
            (x + 1, y, z),
            (x + 1, y + 1, z),
            (x, y + 1, z),
            (x, y, z + 1),
            (x + 1, y, z + 1),
            (x + 1, y + 1, z + 1),
            (x, y + 1, z + 1),
        ]
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]
        lines = []
        for a, b in edges:
            p0 = self._project(*corners[a])
            p1 = self._project(*corners[b])
            lines.append([p0[0], p0[1], p1[0], p1[1]])
        return lines

    def _trigger_multiplier(self, x, y, z):
        cell_type = self.cube_model.cell_types[z][y][x]
        if cell_type == CellType.NORMAL:
            return
        if self.on_power_trigger:
            self.on_power_trigger(cell_type, self.current_player_id)
        self.removal_pause_steps = max(self.removal_pause_steps, 4)
        axes = [self._normalize_axis(self.right_vec)]
        if cell_type in (CellType.MULTI_4X, CellType.MULTI_4X_POWER):
            axes.append(self._normalize_axis(self.up_vec))
        ignore_gaps = cell_type in (CellType.MULTI_2X_POWER, CellType.MULTI_4X_POWER)
        for axis in axes:
            if axis == (0, 0, 0):
                continue
            self._remove_ray(x, y, z, axis, ignore_gaps=ignore_gaps, start_offset=1)
            self._remove_ray(x, y, z, (-axis[0], -axis[1], -axis[2]), ignore_gaps=ignore_gaps, start_offset=1)

    def _normalize_axis(self, vec):
        x, y, z = vec
        return (int(round(x)), int(round(y)), int(round(z)))

    def _apply_light(self, base, brightness):
        chrome = (1.0, 1.0, 1.0)
        intensity = 0.35 + 0.65 * brightness
        tint = 0.2 * brightness
        r = min(1.0, base[0] * intensity + chrome[0] * tint)
        g = min(1.0, base[1] * intensity + chrome[1] * tint)
        b = min(1.0, base[2] * intensity + chrome[2] * tint)
        return (r, g, b)
