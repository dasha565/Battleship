import random
import unittest

from battleship import Board, Computer, FLEET, SIZE, neighbors, parse_coord, random_board


class BattleshipTests(unittest.TestCase):
    def test_coordinates(self):
        self.assertEqual(parse_coord('a1'), (0, 0))
        self.assertEqual(parse_coord(' J10 '), (9, 9))
        for invalid in ('A0', 'K1', 'A11', 'A', 'Q', 'A1B'):
            with self.assertRaises(ValueError):
                parse_coord(invalid)

    def test_placement_and_shots(self):
        board = Board()
        self.assertTrue(board.place({(0, 0), (0, 1)}))
        self.assertFalse(board.place({(1, 2)}))  # Diagonal touch.
        self.assertFalse(board.place({(2, 0), (2, 2)}))  # Gap.
        self.assertFalse(board.place({(9, 9), (10, 9)}))
        self.assertEqual(board.sunk_count, 0)
        self.assertEqual(board.remaining_count, 1)
        self.assertEqual(board.shoot((0, 0))[0], 'hit')
        self.assertEqual(board.sunk_count, 0)
        self.assertEqual(board.shoot((0, 0))[0], 'repeat')
        self.assertEqual(board.shoot((7, 7))[0], 'miss')
        result, sunk = board.shoot((0, 1))
        self.assertEqual(result, 'sunk')
        self.assertEqual(len(sunk), 2)
        self.assertEqual(board.sunk_count, 1)
        self.assertEqual(board.remaining_count, 0)
        self.assertTrue(board.defeated)

    def test_random_fleet(self):
        for seed in range(12):
            board = random_board(random.Random(seed))
            self.assertEqual(sorted(map(len, board.ships)), sorted(FLEET))
            self.assertEqual(len(set().union(*board.ships)), sum(FLEET))
            for i, ship in enumerate(board.ships):
                for cell in ship:
                    others = set().union(*(board.ships[:i] + board.ships[i + 1:]))
                    self.assertFalse(set(neighbors(cell, True)) & others)

    def test_all_strategies_finish_without_repeating(self):
        for difficulty in ('easy', 'medium', 'hard'):
            for seed in range(5):
                board = random_board(random.Random(seed))
                ai = Computer(difficulty, random.Random(seed + 100))
                fired = set()
                for _ in range(SIZE * SIZE):
                    cell = ai.choose()
                    self.assertNotIn(cell, fired)
                    fired.add(cell)
                    result, ship = board.shoot(cell)
                    ai.observe(cell, result, ship)
                    if board.defeated:
                        break
                self.assertTrue(board.defeated, (difficulty, seed))


if __name__ == '__main__':
    unittest.main()