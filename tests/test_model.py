import random

from game.model import CellType, CubeModel


def test_cube_model_dimensions_and_reset():
    model = CubeModel(size=4, multipliers_enabled=False)
    assert model.size == 4
    assert len(model.alive) == 4
    assert all(model.alive[z][y][x] for z in range(4) for y in range(4) for x in range(4))
    assert all(
        model.cell_types[z][y][x] == CellType.NORMAL
        for z in range(4)
        for y in range(4)
        for x in range(4)
    )


def test_cube_model_multipliers_placed_when_enabled():
    random.seed(42)
    model = CubeModel(size=6, multipliers_enabled=True, multiplier_density="normal")
    special = [
        model.cell_types[z][y][x]
        for z in range(6)
        for y in range(6)
        for x in range(6)
        if model.cell_types[z][y][x] != CellType.NORMAL
    ]
    assert len(special) >= 4
    assert CellType.MULTI_2X in special
    assert CellType.MULTI_4X in special


def test_remove_and_set_alive_bounds():
    model = CubeModel(size=3, multipliers_enabled=False)
    model.remove(1, 1, 1)
    assert model.alive[1][1][1] is False
    model.set_alive(1, 1, 1, True)
    assert model.alive[1][1][1] is True
    # Out-of-bounds calls should be safe no-ops
    model.remove(-1, 0, 0)
    model.set_alive(3, 0, 0, False)


def test_mark_neighbor_faces():
    model = CubeModel(size=3, multipliers_enabled=False)
    model.remove(1, 1, 1)
    model.mark_neighbor_faces(1, 1, 1, player_id=1)
    # Neighbor at (1, 1, 0) has its +z face (index 1) marked
    assert model.face_marks[0][1][1][1] == 1
    # Neighbor at (1, 1, 2) has its -z face (index 0) marked
    assert model.face_marks[2][1][1][0] == 1
