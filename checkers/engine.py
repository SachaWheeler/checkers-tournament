from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Optional, Iterable, Dict

# Board is 8x8.
# We'll use chars:
#   'r' red man, 'R' red king
#   'b' black man, 'B' black king
#   '.' empty
#
# Standard checkers only uses dark squares; we still store full 8x8 for simplicity.

RED = "r"
BLACK = "b"

@dataclass(frozen=True)
class Move:
    # path is list of positions visited, including start and final
    # captures is list of captured positions (in order)
    path: Tuple[Tuple[int, int], ...]
    captures: Tuple[Tuple[int, int], ...]

    def is_capture(self) -> bool:
        return len(self.captures) > 0


def initial_board() -> List[List[str]]:
    b = [["." for _ in range(8)] for _ in range(8)]
    # black on rows 0..2, red on rows 5..7
    for r in range(3):
        for c in range(8):
            if (r + c) % 2 == 1:
                b[r][c] = "b"
    for r in range(5, 8):
        for c in range(8):
            if (r + c) % 2 == 1:
                b[r][c] = "r"
    return b


def board_key(board: List[List[str]], color_to_move: str) -> Tuple[str, str]:
    """
    Hashable key for repetition detection: (side_to_move, board_string).
    """
    s = "".join("".join(row) for row in board)
    return (color_to_move, s)


def clone_board(board: List[List[str]]) -> List[List[str]]:
    return [row[:] for row in board]


def in_bounds(r: int, c: int) -> bool:
    return 0 <= r < 8 and 0 <= c < 8


def is_red(piece: str) -> bool:
    return piece in ("r", "R")


def is_black(piece: str) -> bool:
    return piece in ("b", "B")


def is_king(piece: str) -> bool:
    return piece in ("R", "B")


def owner(piece: str) -> Optional[str]:
    if piece == ".":
        return None
    return RED if is_red(piece) else BLACK


def opponent(color: str) -> str:
    return BLACK if color == RED else RED


def directions_for(piece: str, color: str) -> List[Tuple[int, int]]:
    # For men: red moves "up" (row decreases), black moves "down" (row increases)
    # Kings: both
    if is_king(piece):
        return [(-1, -1), (-1, 1), (1, -1), (1, 1)]
    if color == RED:
        return [(-1, -1), (-1, 1)]
    else:
        return [(1, -1), (1, 1)]


def maybe_promote(piece: str, r: int) -> str:
    if piece == "r" and r == 0:
        return "R"
    if piece == "b" and r == 7:
        return "B"
    return piece


def apply_move(board: List[List[str]], move: Move) -> List[List[str]]:
    b = clone_board(board)
    (sr, sc) = move.path[0]
    piece = b[sr][sc]
    b[sr][sc] = "."
    # remove captures
    for (cr, cc) in move.captures:
        b[cr][cc] = "."
    (er, ec) = move.path[-1]
    piece = maybe_promote(piece, er)
    b[er][ec] = piece
    return b


def iter_pieces(board: List[List[str]], color: str) -> Iterable[Tuple[int,int,str]]:
    for r in range(8):
        for c in range(8):
            p = board[r][c]
            if p != "." and owner(p) == color:
                yield r, c, p


def simple_moves_from(board: List[List[str]], r: int, c: int, piece: str, color: str) -> List[Move]:
    moves: List[Move] = []
    for dr, dc in directions_for(piece, color):
        nr, nc = r + dr, c + dc
        if in_bounds(nr, nc) and board[nr][nc] == ".":
            moves.append(Move(path=((r, c), (nr, nc)), captures=()))
    return moves


def capture_sequences_from(board: List[List[str]], r: int, c: int, piece: str, color: str) -> List[Move]:
    """
    Returns all multi-jump capture sequences starting from (r,c).
    Implements 'a piece can jump many other pieces in a row of legal moves'.
    """
    results: List[Move] = []
    opp = opponent(color)

    def dfs(cur_board: List[List[str]], pr: int, pc: int, cur_piece: str,
            path: List[Tuple[int,int]], caps: List[Tuple[int,int]]):
        found_extension = False
        for dr, dc in directions_for(cur_piece, color):
            mr, mc = pr + dr, pc + dc
            lr, lc = pr + 2*dr, pc + 2*dc
            if not (in_bounds(mr, mc) and in_bounds(lr, lc)):
                continue
            mid = cur_board[mr][mc]
            if mid == ".":
                continue
            if owner(mid) != opp:
                continue
            if cur_board[lr][lc] != ".":
                continue

            # perform capture
            nb = clone_board(cur_board)
            nb[pr][pc] = "."
            nb[mr][mc] = "."
            # move piece
            moved_piece = cur_piece
            moved_piece = maybe_promote(moved_piece, lr)  # promotion mid-sequence
            nb[lr][lc] = moved_piece

            found_extension = True
            dfs(nb, lr, lc, moved_piece,
                path + [(lr, lc)],
                caps + [(mr, mc)])

        if not found_extension and caps:
            results.append(Move(path=tuple(path), captures=tuple(caps)))

    dfs(board, r, c, piece, [(r, c)], [])
    return results


def legal_moves(board: List[List[str]], color: str) -> List[Move]:
    captures: List[Move] = []
    noncaps: List[Move] = []

    for r, c, p in iter_pieces(board, color):
        caps = capture_sequences_from(board, r, c, p, color)
        if caps:
            captures.extend(caps)
        else:
            noncaps.extend(simple_moves_from(board, r, c, p, color))

    # Forced capture rule
    return captures if captures else noncaps


def terminal_render(board: List[List[str]]) -> str:
    # pretty print with coordinates
    lines = []
    lines.append("    0 1 2 3 4 5 6 7")
    lines.append("   -----------------")
    for r in range(8):
        row = " ".join(board[r])
        lines.append(f"{r} | {row}")
    return "\n".join(lines)


def game_over(board: List[List[str]], color_to_move: str) -> Optional[str]:
    """
    Returns winner color ('r' or 'b') if game is over, else None.
    Game ends if current player has no legal moves or no pieces.
    """
    red_pieces = sum(1 for _ in iter_pieces(board, RED))
    black_pieces = sum(1 for _ in iter_pieces(board, BLACK))
    if red_pieces == 0:
        return BLACK
    if black_pieces == 0:
        return RED
    if not legal_moves(board, color_to_move):
        return opponent(color_to_move)
    return None