import math
import random
from enum import IntEnum


class CellType(IntEnum):
    NORMAL = 0
    MULTI_2X = 1
    MULTI_4X = 2
    MULTI_2X_POWER = 3
    MULTI_4X_POWER = 4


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
        self.cell_types = [
            [
                [CellType.NORMAL for _ in range(size)]
                for _ in range(size)
            ]
            for _ in range(size)
        ]
        self._place_special_cells()

    def _place_special_cells(self):
        size = self.size
        total = size * size * size
        counts = {
            CellType.MULTI_2X: max(1, total // 80),
            CellType.MULTI_4X: max(1, total // 120),
            CellType.MULTI_2X_POWER: max(1, total // 200),
            CellType.MULTI_4X_POWER: max(1, total // 300),
        }
        positions = [(x, y, z) for z in range(size) for y in range(size) for x in range(size)]
        random.shuffle(positions)
        idx = 0
        for cell_type, count in counts.items():
            placed = 0
            while placed < count and idx < len(positions):
                x, y, z = positions[idx]
                idx += 1
                if self.cell_types[z][y][x] != CellType.NORMAL:
                    continue
                self.cell_types[z][y][x] = cell_type
                placed += 1

    def remove(self, x, y, z):
        if 0 <= x < self.size and 0 <= y < self.size and 0 <= z < self.size:
            self.alive[z][y][x] = False

    def set_alive(self, x, y, z, alive):
        if 0 <= x < self.size and 0 <= y < self.size and 0 <= z < self.size:
            self.alive[z][y][x] = alive
