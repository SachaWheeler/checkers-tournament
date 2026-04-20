from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Tuple
import math
import random

from .engine import (
    Move, legal_moves, apply_move, iter_pieces,
    RED, BLACK, opponent, is_king, owner
)

CENTER_SQUARES = {(r, c) for r in range(2, 6) for c in range(2, 6)}  # 16 center squares


@dataclass(frozen=True)
class Strategy:
    aggr: int      # 1..5
    center: int    # 1..5  (higher => center, lower => edge)
    king: int      # 1..5
    lookahead: int # 1..5

    def id(self) -> str:
        return f"A{self.aggr}-C{self.center}-K{self.king}-L{self.lookahead}"


def random_strategy(rng: random.Random) -> Strategy:
    return Strategy(
        aggr=rng.randint(1, 5),
        center=rng.randint(1, 5),
        king=rng.randint(1, 5),
        lookahead=rng.randint(1, 5),
    )


def evaluate(board, color: str, strat: Strategy) -> float:
    """
    Positive means good for 'color'.
    Weights are derived from degrees 1..5.
    """
    # Material
    men_value = 1.0
    king_value = 1.75

    # map degrees to weights
    # aggressiveness increases value of captures / reducing opponent pieces
    w_material = 1.0 + 0.15 * (strat.aggr - 3)
    w_safety = 1.0 - 0.10 * (strat.aggr - 3)  # more aggressive => less safety weight

    # center control: 1 favors edge, 5 favors center
    w_center = 0.4 * (strat.center - 3) / 2.0  # [-0.4 .. +0.4]

    # king focus increases bonus for advancement and kings
    w_king = 0.25 * (strat.king - 3) / 2.0     # [-0.25 .. +0.25]
    w_advance = 0.15 + 0.10 * (strat.king - 1) / 4.0  # [0.15 .. 0.25]

    def score_for(side: str) -> float:
        s = 0.0
        for r, c, p in iter_pieces(board, side):
            isK = is_king(p)
            s += king_value if isK else men_value

            # positional preference
            if (r, c) in CENTER_SQUARES:
                s += w_center
            else:
                s -= w_center  # opposite preference if you want edges

            # encourage advancement toward promotion for men
            if not isK:
                if side == RED:
                    # red promotes at row 0: higher score for smaller r
                    s += w_advance * (7 - r) / 7.0
                else:
                    s += w_advance * r / 7.0

            # king preference
            if isK:
                s += w_king

            # crude safety: pieces on edge have fewer attack vectors
            if c in (0, 7):
                s += 0.10 * w_safety
        return s

    my = score_for(color)
    opp = score_for(opponent(color))

    # from aggressive standpoint, emphasize opponent material reduction too
    return w_material * (my - opp)


def choose_move(board, color: str, strat: Strategy, rng: random.Random) -> Move:
    moves = legal_moves(board, color)
    if not moves:
        raise RuntimeError("No legal moves")

    depth = strat.lookahead + 1  # ply depth (simple mapping)

    best_score = -math.inf
    best_moves: List[Move] = []

    # Alpha-beta minimax
    def minimax(b, to_move: str, d: int, alpha: float, beta: float) -> float:
        winner = None
        # detect terminal
        # If no legal moves -> loss for to_move
        lm = legal_moves(b, to_move)
        if not lm:
            return -1e9 if to_move == color else 1e9
        if d == 0:
            return evaluate(b, color, strat)

        if to_move == color:
            v = -math.inf
            for m in lm:
                nb = apply_move(b, m)
                v = max(v, minimax(nb, opponent(to_move), d - 1, alpha, beta))
                alpha = max(alpha, v)
                if beta <= alpha:
                    break
            return v
        else:
            v = math.inf
            for m in lm:
                nb = apply_move(b, m)
                v = min(v, minimax(nb, opponent(to_move), d - 1, alpha, beta))
                beta = min(beta, v)
                if beta <= alpha:
                    break
            return v

    for m in moves:
        nb = apply_move(board, m)
        sc = minimax(nb, opponent(color), depth - 1, -math.inf, math.inf)

        # aggressiveness tiebreak: prefer capturing moves when aggr is high
        if m.is_capture():
            sc += 0.05 * (strat.aggr - 1)

        if sc > best_score + 1e-9:
            best_score = sc
            best_moves = [m]
        elif abs(sc - best_score) <= 1e-9:
            best_moves.append(m)

    return rng.choice(best_moves)