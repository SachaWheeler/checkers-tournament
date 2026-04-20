from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict, Set
import json
import random

from .engine import (
    initial_board, apply_move, legal_moves, terminal_render, game_over,
    RED, BLACK, opponent, board_key
)
from .ai import Strategy, random_strategy, choose_move


@dataclass
class TournamentConfig:
    games_per_round: int = 5
    max_rounds: int = 50
    seed: Optional[int] = None
    log_path: str = "tournament_log.jsonl"
    render: bool = False

    # Draw rules:
    repetition_draw_count: int = 3   # 3-fold repetition
    no_capture_plies_draw: int = 80  # 40 full moves (each ply = one side's move)
    max_plies: int = 600             # hard safety limit; if reached => draw


def play_one_game(
    red_strat: Strategy,
    black_strat: Strategy,
    starting: str,
    rng: random.Random,
    render: bool,
    repetition_draw_count: int,
    no_capture_plies_draw: int,
    max_plies: int,
) -> str:
    board = initial_board()
    to_move = starting

    no_capture_plies = 0
    seen: Dict[tuple, int] = {}

    ply = 0
    while ply < max_plies:
        # repetition check at the start of the turn
        k = board_key(board, to_move)
        seen[k] = seen.get(k, 0) + 1
        if seen[k] >= repetition_draw_count:
            return "draw"

        # no-capture check
        if no_capture_plies >= no_capture_plies_draw:
            return "draw"

        winner = game_over(board, to_move)
        if winner is not None:
            return winner

        strat = red_strat if to_move == RED else black_strat
        m = choose_move(board, to_move, strat, rng)

        if m.is_capture():
            no_capture_plies = 0
        else:
            no_capture_plies += 1

        board = apply_move(board, m)

        if render:
            print("\n" + terminal_render(board))
            print(f"Move {ply+1}: {to_move} played {m.path} captures={m.captures}")

        to_move = opponent(to_move)
        ply += 1

    return "draw"


def run_round(red_strat: Strategy, black_strat: Strategy, cfg: TournamentConfig, rng: random.Random) -> Dict:
    # alternate who starts each game
    results = []
    red_wins = 0
    black_wins = 0
    draws = 0

    for i in range(cfg.games_per_round):
        starting = RED if i % 2 == 0 else BLACK
        winner = play_one_game(
            red_strat,
            black_strat,
            starting,
            rng,
            cfg.render,
            repetition_draw_count=cfg.repetition_draw_count,
            no_capture_plies_draw=cfg.no_capture_plies_draw,
            max_plies=cfg.max_plies,
        )
        results.append({"game_index": i, "starting": starting, "winner": winner})

        if winner == RED:
            red_wins += 1
        elif winner == BLACK:
            black_wins += 1
        else:
            draws += 1

    # Decide round winner (if tied, tiebreak randomly)
    if red_wins > black_wins:
        round_winner = RED
    elif black_wins > red_wins:
        round_winner = BLACK
    else:
        round_winner = rng.choice([RED, BLACK])

    return {
        "red_strategy": red_strat.id(),
        "black_strategy": black_strat.id(),
        "games": results,
        "red_wins": red_wins,
        "black_wins": black_wins,
        "draws": draws,
        "round_winner": round_winner,
        "round_loser": BLACK if round_winner == RED else RED,
    }


def run_tournament(cfg: TournamentConfig, pinned_red: Optional[Strategy], pinned_black: Optional[Strategy]) -> None:
    rng = random.Random(cfg.seed)

    red = pinned_red or random_strategy(rng)
    black = pinned_black or random_strategy(rng)

    tried_vs: Dict[str, Set[str]] = {}

    with open(cfg.log_path, "a", encoding="utf-8") as f:
        for round_idx in range(cfg.max_rounds):
            summary = run_round(red, black, cfg, rng)
            summary["round_index"] = round_idx
            summary["pinned_red"] = pinned_red.id() if pinned_red else None
            summary["pinned_black"] = pinned_black.id() if pinned_black else None

            f.write(json.dumps(summary) + "\n")
            f.flush()

            print(
                f"Round {round_idx}: winner={summary['round_winner']} "
                f"(R={summary['red_wins']} B={summary['black_wins']} D={summary['draws']}) "
                f"red={red.id()} black={black.id()}"
            )

            loser_side = summary["round_loser"]
            winner_side = summary["round_winner"]

            # pinned strategies never change
            if loser_side == RED and pinned_red is not None:
                continue
            if loser_side == BLACK and pinned_black is not None:
                continue

            winner_strat = red if winner_side == RED else black
            loser_strat = red if loser_side == RED else black

            w_id = winner_strat.id()
            tried_vs.setdefault(w_id, set()).add(loser_strat.id())

            new_strat = None
            for _ in range(500):
                cand = random_strategy(rng)
                if cand.id() not in tried_vs[w_id]:
                    new_strat = cand
                    break
            if new_strat is None:
                new_strat = random_strategy(rng)

            if loser_side == RED:
                red = new_strat
            else:
                black = new_strat