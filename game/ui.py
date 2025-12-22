import math
import random
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Rectangle
from kivy.core.window import Window

from .board import BoardWidget
from .model import CellType, CubeModel
from .screens import NewGameSettings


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
        Clock.schedule_once(lambda *_: self._clear_flash(), duration)

    def _build_flash_lines(self):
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


class GameRoot(FloatLayout):
    def __init__(self, cube, grid_size, **kwargs):
        super().__init__(**kwargs)
        self.current_player = 0
        self.scores = [0, 0]
        self.wins = [0, 0]
        self.z_layer = 0
        self.grid_size = grid_size
        self.player_count = 1
        self.ai_in_progress = False
        self.demo_mode = False
        self.multipliers_enabled = True
        self.multiplier_density = "normal"
        self.crumble_rate = 2
        self._turns_since_shrink = 0
        self._shrink_frontier = set()
        self._shrink_removed = set()
        self.game_over = False
        self.multiplier_counts = [
            {
                CellType.MULTI_2X: 0,
                CellType.MULTI_4X: 0,
                CellType.MULTI_2X_POWER: 0,
                CellType.MULTI_4X_POWER: 0,
            },
            {
                CellType.MULTI_2X: 0,
                CellType.MULTI_4X: 0,
                CellType.MULTI_2X_POWER: 0,
                CellType.MULTI_4X_POWER: 0,
            },
        ]
        self.view_names = ["Front", "Right", "Back", "Left", "Top", "Bottom"]
        self.view_index = 0
        self.is_rotating = False
        self.cube = cube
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

        self.board = BoardWidget(grid_size, size_hint=(1.0, 1.0), pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.board.cube_model = self.cube
        self.board.base_pitch = 20
        self.board.base_yaw = 0
        self.board.pitch = 0
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.board.on_remove_one = self._on_cube_removed
        self.board.on_remove_done = self._advance_turn
        self.board.on_power_trigger = self._on_power_trigger
        self.board.debug_hits = False
        self.add_widget(self.board)

        self.hint_label = Label(
            text="Press 'n' to start a new game. Use 'shift' for x-ray view.",
            font_size=28,
            color=(0.9, 0.95, 1, 0.8),
            size_hint=(1, None),
            height=40,
            pos_hint={"center_x": 0.5, "y": 0.02},
        )
        self.add_widget(self.hint_label)

        self.endgame_label = Label(
            text="",
            font_size=176,
            color=(1, 1, 1, 1),
            size_hint=(0.9, None),
            height=240,
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.endgame_label.opacity = 0.0
        self.endgame_label.disabled = True
        self.endgame_label.halign = "center"
        self.endgame_label.valign = "middle"
        self.endgame_label.text_size = self.endgame_label.size
        self.endgame_label.bind(size=self._sync_endgame_text)
        self.add_widget(self.endgame_label)

        self.p1_card = ScoreCard(
            "Player 1",
            (0.2, 0.85, 0.8, 1),
            size_hint=(None, None),
            size=(440, 300),
            pos_hint={"x": 0.02, "top": 0.98},
        )
        self.add_widget(self.p1_card)

        self.p2_card = ScoreCard(
            "Player 2",
            (0.75, 0.45, 0.9, 1),
            size_hint=(None, None),
            size=(440, 300),
            pos_hint={"right": 0.98, "top": 0.98},
        )
        self.add_widget(self.p2_card)

        self.p1_multi = MultipliersCard(
            "Multipliers",
            (0.2, 0.85, 0.8, 1),
            size_hint=(None, None),
            size=(440, 180),
            pos_hint={"x": 0.02, "top": 0.62},
        )
        self.add_widget(self.p1_multi)

        self.p2_multi = MultipliersCard(
            "Multipliers",
            (0.75, 0.45, 0.9, 1),
            size_hint=(None, None),
            size=(440, 180),
            pos_hint={"right": 0.98, "top": 0.62},
        )
        self.add_widget(self.p2_multi)

        self.settings = NewGameSettings(
            min_size=5,
            max_size=10,
            selected_size=self.grid_size,
            selected_mode=self.player_count,
            multipliers_enabled=self.multipliers_enabled,
            multiplier_density=self.multiplier_density,
            crumble_rate=self.crumble_rate,
            on_start=self._start_new_game_with_size,
            on_demo=self._start_demo_game,
            size_hint=(1, 1),
        )
        self.add_widget(self.settings)

        self._refresh_status()
        Clock.schedule_once(lambda *_: self.board._redraw(), 0)
        Window.bind(on_key_down=self._on_key_down)
        Window.bind(on_key_up=self._on_key_up)
        Window.bind(on_resize=lambda *_: self.board._redraw())
        Clock.schedule_once(lambda *_: self._open_settings(), 0)
        self._set_board_visible(False)
        self._set_cards_visible(False)
        self._set_hint_visible(True)

    def _on_key_down(self, window, key, scancode, codepoint, modifiers):
        if self.settings.visible:
            if codepoint:
                key_char = codepoint.lower()
                if key_char in ("1", "2"):
                    self.settings._select_mode(int(key_char))
                elif key_char in ("5", "6", "7", "8", "9"):
                    self.settings._select_size(int(key_char))
                elif key_char == "s":
                    self.settings._start()
                elif key_char == "d":
                    self.settings._demo()
            return True
        if "shift" in modifiers:
            self.board.show_cleared_only = True
        if codepoint and codepoint.lower() == "n":
            self._open_settings()
            return True
        if self.game_over:
            if key in (273, 274, 276, 275):
                self._rotate({273: "up", 274: "down", 276: "left", 275: "right"}[key])
            return True
        if self.demo_mode:
            return True
        if self.player_count == 1 and self.current_player == 1:
            return True
        if key == 273:  # up
            self._rotate("up")
        elif key == 274:  # down
            self._rotate("down")
        elif key == 276:  # left
            self._rotate("left")
        elif key == 275:  # right
            self._rotate("right")
        elif codepoint and codepoint.lower() == "h":
            self.board.debug_hits = not self.board.debug_hits
            self.board._redraw()
        elif codepoint and codepoint.lower() == "d":
            self.board.show_removed_borders = not self.board.show_removed_borders
            self.board._redraw()
        return True

    def _on_key_up(self, window, key, scancode):
        if self.game_over:
            return True
        self.board.show_cleared_only = False
        return True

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
        anim.bind(on_complete=lambda *_: self._finish_rotation())
        anim.start(self.board)

    def _finish_rotation(self):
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
        self.board.view_name = self.view_names[self.view_index]
        self.board.layer = self.z_layer
        self.p1_card.set_score(self.scores[0], self.wins[0])
        self.p2_card.set_score(self.scores[1], self.wins[1])
        self.p1_card.set_active(self.current_player == 0)
        self.p2_card.set_active(self.current_player == 1)
        if self.multipliers_enabled:
            self.p1_multi.set_text(self._multiplier_text(0))
            self.p2_multi.set_text(self._multiplier_text(1))
        if self.game_over:
            self.board.disabled = True
            self.board.input_enabled = False
        elif self.demo_mode:
            self.board.disabled = True
            self.board.input_enabled = False
        elif self._ai_enabled() and self.current_player == 1:
            self.board.disabled = True
            self.board.input_enabled = False
        elif self.board.opacity > 0:
            self.board.disabled = False
            self.board.input_enabled = True
        if self.current_player == 0:
            self.board.select_color = (0.2, 0.85, 0.8)
            self.board.current_player_id = 0
            self._animate_yaw(5.0)
        elif self.current_player == 1:
            self.board.select_color = (0.75, 0.45, 0.9)
            self.board.current_player_id = 1
            self._animate_yaw(-5.0)
        else:
            self.board.select_color = (1.0, 1.0, 1.0)
            self.board.current_player_id = None
            self._animate_yaw(0.0)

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

    def _on_cube_removed(self):
        self.scores[self.current_player] += 1
        self._refresh_status()

    def _advance_turn(self):
        self.current_player = 1 - self.current_player
        self.board.select_color = (0.2, 0.85, 0.8) if self.current_player == 0 else (0.75, 0.45, 0.9)
        self.board._redraw()
        self.board.clear_turn_ghosts()
        self._flash_active_player(0, flashes=1)
        self.ai_in_progress = False
        self._turns_since_shrink += 1
        if self.crumble_rate > 0 and self._turns_since_shrink >= self.crumble_rate:
            self._turns_since_shrink = 0
            self._apply_auto_shrink()
        if self._check_game_over():
            return
        self._maybe_start_ai_turn(1.2 if self.demo_mode else 0.6)

    def _on_power_trigger(self, cell_type, player_id):
        self.board.shake()
        if player_id == 0:
            card = self.p1_card
            color = (0.2, 0.85, 0.8, 0.9)
        else:
            card = self.p2_card
            color = (0.75, 0.45, 0.9, 0.9)
        if cell_type == CellType.MULTI_4X_POWER:
            color = (1.0, 0.9, 0.2, 0.9)
        card.trigger_flash(color)
        if player_id in (0, 1):
            self.multiplier_counts[player_id][cell_type] += 1
            self._refresh_status()

    def _new_game(self):
        self.cube.reset()
        self.scores = [0, 0]
        self.current_player = -1
        self._turns_since_shrink = 0
        self._shrink_frontier = self._initial_shrink_frontier()
        self._shrink_removed = set()
        self.game_over = False
        self.multiplier_counts = [
            {
                CellType.MULTI_2X: 0,
                CellType.MULTI_4X: 0,
                CellType.MULTI_2X_POWER: 0,
                CellType.MULTI_4X_POWER: 0,
            },
            {
                CellType.MULTI_2X: 0,
                CellType.MULTI_4X: 0,
                CellType.MULTI_2X_POWER: 0,
                CellType.MULTI_4X_POWER: 0,
            },
        ]
        self.front_vec = (0, 0, 1)
        self.up_vec = (0, -1, 0)
        self.right_vec = (1, 0, 0)
        self.view_index = self.view_names.index("Front")
        self.board.front_vec = list(self.front_vec)
        self.board.up_vec = list(self.up_vec)
        self.board.right_vec = list(self.right_vec)
        self.board.selected_cube = None
        self.board.selected_normal = None
        self.board.removed_cells = []
        self.board.removed_this_turn = []
        self.board.removed_last_turn = []
        self.board.show_cleared_only = False
        self.endgame_label.text = ""
        self._set_endgame_visible(False)
        self._refresh_status()
        self._animate_new_game()

    def _open_settings(self):
        self.current_player = -1
        self._refresh_status()
        self._set_board_visible(False)
        self._set_cards_visible(False)
        self._set_hint_visible(False)
        self._set_endgame_visible(False)
        self.settings.show(
            self.grid_size,
            self.player_count,
            self.multipliers_enabled,
            self.multiplier_density,
            self.crumble_rate,
        )

    def _close_settings(self):
        self.settings.hide()

    def _start_new_game_with_size(self, size, player_count, multipliers_enabled, multiplier_density, crumble_rate):
        self.settings.hide()
        self.player_count = player_count
        self.demo_mode = False
        self.multipliers_enabled = multipliers_enabled
        self.multiplier_density = multiplier_density
        self.crumble_rate = crumble_rate
        if size != self.grid_size:
            self.grid_size = size
            self.cube = CubeModel(
                size,
                multipliers_enabled=self.multipliers_enabled,
                multiplier_density=self.multiplier_density,
            )
            self.board.cube_model = self.cube
            self.board.grid_size = size
        else:
            self.cube.multipliers_enabled = self.multipliers_enabled
            self.cube.multiplier_density = self.multiplier_density
        self._set_board_visible(True)
        self._set_cards_visible(True)
        self._set_hint_visible(True)
        self._set_multiplier_cards_visible(self.multipliers_enabled)
        self._new_game()

    def _start_demo_game(self, size, multipliers_enabled, multiplier_density, crumble_rate):
        self.settings.hide()
        self.player_count = 2
        self.demo_mode = True
        self.multipliers_enabled = multipliers_enabled
        self.multiplier_density = multiplier_density
        self.crumble_rate = crumble_rate
        if size != self.grid_size:
            self.grid_size = size
            self.cube = CubeModel(
                size,
                multipliers_enabled=self.multipliers_enabled,
                multiplier_density=self.multiplier_density,
            )
            self.board.cube_model = self.cube
            self.board.grid_size = size
        else:
            self.cube.multipliers_enabled = self.multipliers_enabled
            self.cube.multiplier_density = self.multiplier_density
        self._set_board_visible(True)
        self._set_cards_visible(True)
        self._set_hint_visible(True)
        self._set_multiplier_cards_visible(self.multipliers_enabled)
        self._new_game()

    def _set_board_visible(self, visible):
        self.board.opacity = 1.0 if visible else 0.0
        self.board.disabled = not visible or self.demo_mode

    def _set_cards_visible(self, visible):
        alpha = 1.0 if visible else 0.0
        self.p1_card.opacity = alpha
        self.p2_card.opacity = alpha
        self.p1_card.disabled = not visible
        self.p2_card.disabled = not visible
        self._set_multiplier_cards_visible(visible and self.multipliers_enabled)

    def _set_hint_visible(self, visible):
        self.hint_label.opacity = 1.0 if visible else 0.0
        self.hint_label.disabled = not visible

    def _set_multiplier_cards_visible(self, visible):
        alpha = 1.0 if visible else 0.0
        self.p1_multi.opacity = alpha
        self.p2_multi.opacity = alpha
        self.p1_multi.disabled = not visible
        self.p2_multi.disabled = not visible

    def _set_endgame_visible(self, visible):
        self.endgame_label.opacity = 1.0 if visible else 0.0
        self.endgame_label.disabled = not visible
        if visible:
            self.endgame_label.size_hint = (0.9, None)
            self.endgame_label.height = 240
            self.endgame_label.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        else:
            self.endgame_label.size_hint = (None, None)
            self.endgame_label.size = (0, 0)
            self.endgame_label.pos = (-1000, -1000)

    def _ai_enabled(self):
        return self.player_count == 1 or self.demo_mode

    def _maybe_start_ai_turn(self, delay):
        if not self._ai_enabled():
            return
        if self.settings.visible or self.current_player != 1:
            if not self.demo_mode:
                return
        if self.demo_mode and self.current_player not in (0, 1):
            return
        if self.ai_in_progress:
            return
        self.ai_in_progress = True
        Clock.schedule_once(lambda *_: self._ai_rotate_sequence(random.randint(0, 3)), delay)

    def _ai_rotate_sequence(self, remaining):
        if not self._ai_enabled() or self.settings.visible:
            self.ai_in_progress = False
            return
        if not self.demo_mode and self.current_player != 1:
            self.ai_in_progress = False
            return
        if remaining <= 0:
            Clock.schedule_once(lambda *_: self._ai_select_cube(), 0.3)
            return
        if self.is_rotating:
            Clock.schedule_once(lambda *_: self._ai_rotate_sequence(remaining), 0.1)
            return
        direction = random.choice(["up", "down", "left", "right"])
        self._rotate(direction)
        delay = random.uniform(0.6, 0.9)
        Clock.schedule_once(lambda *_: self._ai_rotate_sequence(remaining - 1), delay)

    def _ai_select_cube(self):
        if not self._ai_enabled() or self.settings.visible:
            self.ai_in_progress = False
            return
        if not self.demo_mode and self.current_player != 1:
            self.ai_in_progress = False
            return
        candidates = self._ai_selectable_cubes()
        if not candidates:
            self.ai_in_progress = False
            return
        cube = random.choice(candidates)
        self.board.selected_cube = cube
        self.board._redraw()
        Clock.schedule_once(lambda *_: self._ai_confirm_cube(cube), 0.45)

    def _ai_confirm_cube(self, cube):
        if not self._ai_enabled() or self.settings.visible:
            self.ai_in_progress = False
            return
        if not self.demo_mode and self.current_player != 1:
            self.ai_in_progress = False
            return
        if self.board.selected_cube != cube:
            self.board.selected_cube = cube
        normal = self._ai_face_normal()
        x, y, z = cube
        self.board._remove_ray(x, y, z, normal)
        self.board.selected_cube = None
        self.board._redraw()

    def _ai_selectable_cubes(self):
        cubes = []
        size = self.board.grid_size
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if not self.cube.alive[z][y][x]:
                        continue
                    if self.board._is_selectable_by_view((x, y, z)):
                        cubes.append((x, y, z))
        return cubes

    def _ai_face_normal(self):
        fx, fy, fz = self.front_vec
        ax, ay, az = abs(fx), abs(fy), abs(fz)
        if ax >= ay and ax >= az:
            return (-int(round(fx)), 0, 0)
        if ay >= ax and ay >= az:
            return (0, -int(round(fy)), 0)
        return (0, 0, -int(round(fz)))

    def _multiplier_text(self, player_id):
        counts = self.multiplier_counts[player_id]
        return (
            "Multipliers\n"
            f"2x: {counts[CellType.MULTI_2X]}   4x: {counts[CellType.MULTI_4X]}\n"
            f"2xP: {counts[CellType.MULTI_2X_POWER]}   4xP: {counts[CellType.MULTI_4X_POWER]}"
        )

    def _check_game_over(self):
        if self.board.has_selectable_moves():
            return False
        self.game_over = True
        self.board.show_cleared_only = True
        self.board.selected_cube = None
        self.board.selected_normal = None
        self.board._redraw()
        if self.scores[0] > self.scores[1]:
            message = "Player 1 Wins"
            self.wins[0] += 1
        elif self.scores[1] > self.scores[0]:
            message = "Player 2 Wins"
            self.wins[1] += 1
        else:
            message = "Tie Game"
        self.endgame_label.text = message
        self._set_endgame_visible(True)
        self.board.disabled = True
        self.board.input_enabled = False
        return True

    def _sync_endgame_text(self, *args):
        self.endgame_label.text_size = self.endgame_label.size

    def _apply_auto_shrink(self):
        if not self._shrink_frontier:
            return
        size = self.cube.size
        to_remove = []
        for x, y, z in self._shrink_frontier:
            if 0 <= x < size and 0 <= y < size and 0 <= z < size:
                if self.cube.alive[z][y][x]:
                    to_remove.append((x, y, z))
        if not to_remove:
            return
        next_frontier = set()
        for x, y, z in to_remove:
            self.cube.remove(x, y, z)
            self._shrink_removed.add((x, y, z))
            for nx, ny, nz in [
                (x + 1, y, z),
                (x - 1, y, z),
                (x, y + 1, z),
                (x, y - 1, z),
                (x, y, z + 1),
                (x, y, z - 1),
            ]:
                if 0 <= nx < size and 0 <= ny < size and 0 <= nz < size:
                    if (nx, ny, nz) in self._shrink_removed:
                        continue
                    next_frontier.add((nx, ny, nz))
        self._shrink_frontier = next_frontier
        self.board._redraw()

    def _initial_shrink_frontier(self):
        size = self.cube.size
        if size <= 0:
            return set()
        last = size - 1
        return {
            (0, 0, 0),
            (0, 0, last),
            (0, last, 0),
            (0, last, last),
            (last, 0, 0),
            (last, 0, last),
            (last, last, 0),
            (last, last, last),
        }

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
        Clock.schedule_once(lambda *_: self._shell_rotation("right", shells, shell_keys, index + 1), 0.15)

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
        self._pick_starting_player()

    def _pick_starting_player(self):
        self.current_player = random.choice([0, 1])
        self.board.select_color = (0.2, 0.85, 0.8) if self.current_player == 0 else (0.75, 0.45, 0.9)
        self.board._redraw()
        self._flash_active_player(0, flashes=2)
        self._maybe_start_ai_turn(1.4 if self.demo_mode else 1.0)

    def _animate_yaw(self, target):
        anim = Animation(base_yaw=target, duration=0.4, t="out_quad")
        anim.start(self.board)

    def _flash_active_player(self, step, flashes):
        total_steps = flashes * 2
        if step > total_steps:
            self._refresh_status()
            return
        active = step % 2 == 0
        self.p1_card.set_active(active and self.current_player == 0)
        self.p2_card.set_active(active and self.current_player == 1)
        Clock.schedule_once(lambda *_: self._flash_active_player(step + 1, flashes), 0.2)
