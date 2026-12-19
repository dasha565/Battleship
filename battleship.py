"""Console Battleship: no external dependencies."""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field

SIZE = 10
FLEET = (4, 3, 3, 2, 2, 2, 1, 1, 1, 1)
Coord = tuple[int, int]


def neighbors(cell: Coord, diagonal: bool = False) -> list[Coord]:
    r, c = cell
    offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
    if diagonal:
        offsets += ((-1, -1), (-1, 1), (1, -1), (1, 1))
    return [(r + dr, c + dc) for dr, dc in offsets
            if 0 <= r + dr < SIZE and 0 <= c + dc < SIZE]


@dataclass
class Board:
    ships: list[frozenset[Coord]] = field(default_factory=list)
    shots: set[Coord] = field(default_factory=set)

    def place(self, cells: set[Coord]) -> bool:
        if not cells or any(not (0 <= r < SIZE and 0 <= c < SIZE) for r, c in cells):
            return False
        rows, cols = {r for r, _ in cells}, {c for _, c in cells}
        if len(rows) != 1 and len(cols) != 1:
            return False
        if len(rows) == 1 and sorted(cols) != list(range(min(cols), max(cols) + 1)):
            return False
        if len(cols) == 1 and sorted(rows) != list(range(min(rows), max(rows) + 1)):
            return False
        occupied = set().union(*self.ships) if self.ships else set()
        if cells & occupied or any(set(neighbors(cell, diagonal=True)) & occupied
                                   for cell in cells):
            return False
        self.ships.append(frozenset(cells))
        return True

    def shoot(self, cell: Coord) -> tuple[str, frozenset[Coord] | None]:
        if cell in self.shots:
            return "repeat", None
        self.shots.add(cell)
        for ship in self.ships:
            if cell in ship:
                if ship <= self.shots:
                    return "sunk", ship
                return "hit", None
        return "miss", None

    @property
    def sunk_count(self) -> int:
        return sum(ship <= self.shots for ship in self.ships)

    @property
    def remaining_count(self) -> int:
        return len(self.ships) - self.sunk_count

    @property
    def defeated(self) -> bool:
        return all(ship <= self.shots for ship in self.ships)


def random_board(rng: random.Random) -> Board:
    # Restart if random greedy placement blocks a later ship.
    for _ in range(1000):
        board = Board()
        for length in FLEET:
            candidates = []
            for r in range(SIZE):
                for c in range(SIZE):
                    for dr, dc in ((0, 1), (1, 0)):
                        cells = {(r + dr * i, c + dc * i) for i in range(length)}
                        trial = Board(board.ships.copy())
                        if trial.place(cells):
                            candidates.append(cells)
            if not candidates:
                break
            board.place(rng.choice(candidates))
        if len(board.ships) == len(FLEET):
            return board
    raise RuntimeError("Не удалось разместить флот")


def parse_coord(value: str) -> Coord:
    value = value.strip().upper().replace(" ", "")
    if len(value) < 2 or not ('A' <= value[0] < chr(ord('A') + SIZE)):
        raise ValueError("Введите координату, например A1")
    try:
        number = int(value[1:])
    except ValueError as exc:
        raise ValueError("Введите координату, например A1") from exc
    if not 1 <= number <= SIZE:
        raise ValueError(f"Номер строки должен быть от 1 до {SIZE}")
    return number - 1, ord(value[0]) - ord('A')


def render(board: Board, reveal: bool = False) -> str:
    lines = ["   " + " ".join(chr(ord('A') + c) for c in range(SIZE))]
    occupied = set().union(*board.ships) if board.ships else set()
    for r in range(SIZE):
        symbols = []
        for c in range(SIZE):
            cell = (r, c)
            if cell in board.shots:
                symbols.append("X" if cell in occupied else "·")
            elif reveal and cell in occupied:
                symbols.append("■")
            else:
                symbols.append("~")
        lines.append(f"{r + 1:>2} " + " ".join(symbols))
    return "\n".join(lines)


class Computer:
    def __init__(self, difficulty: str, rng: random.Random):
        if difficulty not in ("easy", "medium", "hard"):
            raise ValueError("Неизвестная сложность")
        self.difficulty = difficulty
        self.rng = rng
        self.remaining = {(r, c) for r in range(SIZE) for c in range(SIZE)}
        self.misses: set[Coord] = set()
        self.hits: set[Coord] = set()  # Hits belonging to a ship not yet sunk.
        self.queue: deque[Coord] = deque()
        self.fleet = list(FLEET)

    def choose(self) -> Coord:
        if self.difficulty == "easy":
            cell = self.rng.choice(sorted(self.remaining))
        elif self.difficulty == "medium":
            while self.queue and self.queue[0] not in self.remaining:
                self.queue.popleft()
            if self.queue:
                cell = self.queue.popleft()
            else:
                parity = sorted(p for p in self.remaining if sum(p) % 2 == 0)
                cell = self.rng.choice(parity or sorted(self.remaining))
        else:
            scores = {cell: 0 for cell in self.remaining}
            for length in self.fleet:
                for r in range(SIZE):
                    for c in range(SIZE):
                        for dr, dc in ((0, 1), (1, 0)):
                            placement = {(r + dr * i, c + dc * i)
                                         for i in range(length)}
                            if (len(placement) != length
                                    or any(not (0 <= x < SIZE and 0 <= y < SIZE)
                                           for x, y in placement)
                                    or placement & self.misses
                                    or not placement <= (self.remaining | self.hits)):
                                continue
                            # With unresolved hits, prioritise compatible placements.
                            if self.hits and not self.hits <= placement:
                                continue
                            for cell in placement & self.remaining:
                                scores[cell] += 1
            maximum = max(scores.values())
            choices = sorted(p for p, score in scores.items() if score == maximum)
            cell = self.rng.choice(choices)
        self.remaining.remove(cell)
        return cell

    def observe(self, cell: Coord, result: str,
                sunk_ship: frozenset[Coord] | None = None) -> None:
        if result == "miss":
            self.misses.add(cell)
        elif result == "hit":
            self.hits.add(cell)
            if self.difficulty == "medium":
                for neighbor in neighbors(cell):
                    if neighbor in self.remaining and neighbor not in self.queue:
                        self.queue.appendleft(neighbor)
        elif result == "sunk" and sunk_ship is not None:
            self.hits.difference_update(sunk_ship)
            if len(sunk_ship) in self.fleet:
                self.fleet.remove(len(sunk_ship))
            # Ships cannot touch, so surrounding unshot squares are impossible.
            for ship_cell in sunk_ship:
                for nearby in neighbors(ship_cell, diagonal=True):
                    self.remaining.discard(nearby)
            if self.difficulty == "medium":
                self.queue.clear()
        # No repeat result: choose() never returns a previously fired square.


def describe(result: str) -> str:
    return {"hit": "Попадание!", "miss": "Мимо.", "sunk": "Корабль потоплен!"}[result]


def main() -> None:
    rng = random.Random()
    print("МОРСКОЙ БОЙ: поле 10×10, флот 4,3,3,2,2,2,1,1,1,1.")
    print("Корабли не соприкасаются даже по диагонали. Попадание даёт ещё ход.")
    while True:
        difficulty = input("Сложность [1 — легко, 2 — средне, 3 — сложно]: ").strip()
        if difficulty in ("1", "2", "3"):
            break
        print("Введите 1, 2 или 3.")
    player = random_board(rng)
    enemy = random_board(rng)
    ai = Computer({"1": "easy", "2": "medium", "3": "hard"}[difficulty], rng)
    print("Ваш флот размещён автоматически. ~ вода, ■ корабль, X попадание, · промах.")
    player_turn = True
    while True:
        print("\nВаше поле:\n" + render(player, reveal=True))
        print("\nПоле противника:\n" + render(enemy))
        print(f"\nКорабли противника: потоплено {enemy.sunk_count}, "
              f"осталось {enemy.remaining_count}.")
        print(f"Ваши корабли: потоплено {player.sunk_count}, "
              f"осталось {player.remaining_count}.")
        if player_turn:
            try:
                target = parse_coord(input("Ваш выстрел (например, A1): "))
            except ValueError as exc:
                print(exc)
                continue
            result, _ = enemy.shoot(target)
            if result == "repeat":
                print("Сюда уже стреляли. Выберите другую клетку.")
                continue
            print("Ваш выстрел:", describe(result))
            if enemy.defeated:
                print("Победа! Вы потопили весь флот противника.")
                break
        else:
            target = ai.choose()
            result, ship = player.shoot(target)
            ai.observe(target, result, ship)
            label = f"{chr(ord('A') + target[1])}{target[0] + 1}"
            print(f"Компьютер стреляет в {label}: {describe(result)}")
            if player.defeated:
                print("Поражение. Ваш флот потоплен.")
                break
        if result == "miss":
            player_turn = not player_turn


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nИгра завершена.")