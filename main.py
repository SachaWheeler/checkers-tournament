import argparse
from checkers.ai import Strategy
from checkers.tournament import TournamentConfig, run_tournament


def parse_strategy(s: str) -> Strategy:
    """
    Format: A,C,K,L  (all ints 1..5)
    Example: 5,5,5,3
      A aggressiveness
      C center_control
      K king_focus
      L lookahead
    """
    parts = [p.strip() for p in s.split(",")]
    if len(parts) != 4:
        raise ValueError("Strategy must be 4 comma-separated integers: A,C,K,L (each 1..5)")
    vals = list(map(int, parts))
    for v in vals:
        if v < 1 or v > 5:
            raise ValueError("Each strategy value must be 1..5")
    return Strategy(aggr=vals[0], center=vals[1], king=vals[2], lookahead=vals[3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--red", type=str, default=None, help="Pinned red strategy: A,C,K,L (1..5)")
    ap.add_argument("--black", type=str, default=None, help="Pinned black strategy: A,C,K,L (1..5)")
    ap.add_argument("--games-per-round", type=int, default=5)
    ap.add_argument("--max-rounds", type=int, default=50, help="Stop after this many rounds (safety).")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--log", type=str, default="tournament_log.jsonl")
    ap.add_argument("--render", action="store_true", help="Render games in terminal (slower).")
    args = ap.parse_args()

    red = parse_strategy(args.red) if args.red else None
    black = parse_strategy(args.black) if args.black else None

    cfg = TournamentConfig(
        games_per_round=args.games_per_round,
        max_rounds=args.max_rounds,
        seed=args.seed,
        log_path=args.log,
        render=args.render,
    )
    run_tournament(cfg, pinned_red=red, pinned_black=black)


if __name__ == "__main__":
    main()