from __future__ import annotations

import random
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
                symbols.append("X" if cell in occupied else "O")
            elif reveal and cell in occupied:
                symbols.append("■")
            else:
                symbols.append("~")
        lines.append(f"{r + 1:>2} " + " ".join(symbols))
    return "\n".join(lines)


class Computer:
    """AI knows only observed shots and lengths of ships not yet sunk."""

    def __init__(self, difficulty: str, rng: random.Random):
        if difficulty not in ("easy", "medium", "hard"):
            raise ValueError("Неизвестная сложность")
        self.difficulty = difficulty
        self.rng = rng
        self.remaining = {(r, c) for r in range(SIZE) for c in range(SIZE)}
        self.misses: set[Coord] = set()
        self.hits: set[Coord] = set()  # Hits belonging to a ship not yet sunk.
        self.fleet = list(FLEET)

    def targets(self) -> set[Coord]:
        """Possible finishing shots: extend known line or probe four neighbors."""
        if not self.hits:
            return set()
        rows = {r for r, _ in self.hits}
        cols = {c for _, c in self.hits}
        if len(self.hits) > 1 and len(rows) == 1:
            row = next(iter(rows))
            columns = [c for _, c in self.hits]
            candidates = {(row, min(columns) - 1), (row, max(columns) + 1)}
        elif len(self.hits) > 1 and len(cols) == 1:
            col = next(iter(cols))
            row_values = [r for r, _ in self.hits]
            candidates = {(min(row_values) - 1, col), (max(row_values) + 1, col)}
        else:
            candidates = {p for hit in self.hits for p in neighbors(hit)}
        return candidates & self.remaining

    def probability_scores(self) -> dict[Coord, int]:
        """Count placements compatible with observed misses and active hits."""
        scores = {cell: 0 for cell in self.remaining}
        available = self.remaining | self.hits
        for length in self.fleet:
            for r in range(SIZE):
                for c in range(SIZE):
                    for dr, dc in ((0, 1), (1, 0)):
                        placement = {(r + dr * i, c + dc * i)
                                     for i in range(length)}
                        if (len(placement) != length
                                or any(not (0 <= x < SIZE and 0 <= y < SIZE)
                                       for x, y in placement)
                                or not placement <= available
                                or (self.hits and not self.hits <= placement)):
                            continue
                        for cell in placement & self.remaining:
                            scores[cell] += 1
        return scores

    def choose(self) -> Coord:
        if not self.remaining:
            raise RuntimeError("Нет доступных клеток для выстрела")
        if self.difficulty == "easy":
            choices = sorted(self.remaining)
        elif self.difficulty == "medium":
            targets = self.targets()
            if targets:
                choices = sorted(targets)
            else:
                parity = {p for p in self.remaining if sum(p) % 2 == 0}
                choices = sorted(parity if max(self.fleet, default=1) > 1 and parity
                                 else self.remaining)
        else:
            scores = self.probability_scores()
            targets = self.targets()
            pool = (targets or self.remaining) if self.hits else self.remaining
            maximum = max(scores[p] for p in pool)
            choices = sorted(p for p in pool if scores[p] == maximum)
        cell = self.rng.choice(choices)
        self.remaining.remove(cell)
        return cell

    def observe(self, cell: Coord, result: str,
                sunk_ship: frozenset[Coord] | None = None) -> None:
        if result == "miss":
            self.misses.add(cell)
        elif result == "hit":
            self.hits.add(cell)
        elif result == "sunk" and sunk_ship is not None:
            self.hits.difference_update(sunk_ship)
            if len(sunk_ship) in self.fleet:
                self.fleet.remove(len(sunk_ship))
            # Ships cannot touch: eliminate every surrounding unshot cell.
            for ship_cell in sunk_ship:
                for nearby in neighbors(ship_cell, diagonal=True):
                    self.remaining.discard(nearby)


def format_coord(cell: Coord) -> str:
    return f"{chr(ord('A') + cell[1])}{cell[0] + 1}"


def show_final(player: Board, enemy: Board, winner: str, last_shot: Coord) -> None:
    """Show the decisive move, including the board updated by that move."""
    print(f"\nПоследний ход: {winner} — {format_coord(last_shot)}. Корабль потоплен!")
    print("\nИтог — ваше поле:\n" + render(player, reveal=True))
    print("\nИтог — поле противника:\n" + render(enemy, reveal=True))
    print(f"Корабли противника: потоплено {enemy.sunk_count}, "
          f"осталось {enemy.remaining_count}.")
    print(f"Ваши корабли: потоплено {player.sunk_count}, "
          f"осталось {player.remaining_count}.")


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
                show_final(player, enemy, "игрок", target)
                print("Победа! Вы потопили весь флот противника.")
                break
        else:
            target = ai.choose()
            result, ship = player.shoot(target)
            ai.observe(target, result, ship)
            label = format_coord(target)
            print(f"Компьютер стреляет в {label}: {describe(result)}")
            if player.defeated:
                show_final(player, enemy, "компьютер", target)
                print("Поражение. Ваш флот потоплен.")
                break
        if result == "miss":
            player_turn = not player_turn


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nИгра завершена.")