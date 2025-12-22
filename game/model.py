import math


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
