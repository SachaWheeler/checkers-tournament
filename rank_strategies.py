import argparse
import json
from collections import defaultdict


def iter_jsonl(path: str):
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                raise SystemExit(f"Invalid JSON on line {line_no}: {e}") from e


def main():
    ap = argparse.ArgumentParser(description="Rank checkers strategies from a tournament JSONL log.")
    ap.add_argument("log", help="Path to tournament_log.jsonl")
    ap.add_argument("--min-games", type=int, default=1, help="Ignore strategies with fewer than this many games.")
    ap.add_argument(
        "--metric",
        choices=["winrate", "rounds", "elo"],
        default="winrate",
        help="Ranking metric: winrate (by games), rounds (by rounds won), or elo (simple Elo from round results).",
    )
    ap.add_argument("--elo-k", type=float, default=24.0, help="Elo K-factor (only used with --metric elo).")
    args = ap.parse_args()

    # Aggregates
    games = defaultdict(lambda: {"wins": 0, "losses": 0, "draws": 0, "played": 0})
    rounds = defaultdict(lambda: {"round_wins": 0, "round_losses": 0, "rounds": 0})
    opponents = defaultdict(lambda: defaultdict(int))  # strat -> opponent -> number of rounds faced

    # For Elo (strategy-level, from round winner/loser)
    elo = defaultdict(lambda: 1500.0)

    for rec in iter_jsonl(args.log):
        red = rec.get("red_strategy")
        black = rec.get("black_strategy")
        if not red or not black:
            continue

        # Per-game results (preferred because it's richer than only round_winner)
        for g in rec.get("games", []):
            w = g.get("winner")
            if w == "r":
                games[red]["wins"] += 1
                games[black]["losses"] += 1
            elif w == "b":
                games[black]["wins"] += 1
                games[red]["losses"] += 1
            else:
                games[red]["draws"] += 1
                games[black]["draws"] += 1

            games[red]["played"] += 1
            games[black]["played"] += 1

        # Per-round results
        rw = rec.get("round_winner")
        if rw == "r":
            rounds[red]["round_wins"] += 1
            rounds[black]["round_losses"] += 1
        elif rw == "b":
            rounds[black]["round_wins"] += 1
            rounds[red]["round_losses"] += 1

        rounds[red]["rounds"] += 1
        rounds[black]["rounds"] += 1
        opponents[red][black] += 1
        opponents[black][red] += 1

        # Elo update using round outcome
        if args.metric == "elo" and rw in ("r", "b"):
            winner = red if rw == "r" else black
            loser = black if rw == "r" else red

            Ra = elo[winner]
            Rb = elo[loser]
            Ea = 1.0 / (1.0 + 10.0 ** ((Rb - Ra) / 400.0))
            Eb = 1.0 - Ea

            K = args.elo_k
            elo[winner] = Ra + K * (1.0 - Ea)
            elo[loser] = Rb + K * (0.0 - Eb)

    # Build rows
    rows = []
    all_strats = set(games.keys()) | set(rounds.keys()) | set(elo.keys())
    for s in sorted(all_strats):
        gp = games[s]["played"]
        if gp < args.min_games:
            continue

        w = games[s]["wins"]
        l = games[s]["losses"]
        d = games[s]["draws"]
        wr = (w / gp) if gp else 0.0

        rr = rounds[s]["rounds"]
        rwin = rounds[s]["round_wins"]
        rloss = rounds[s]["round_losses"]
        rwr = (rwin / rr) if rr else 0.0

        rows.append(
            {
                "strategy": s,
                "games": gp,
                "W": w,
                "L": l,
                "D": d,
                "winrate": wr,
                "rounds": rr,
                "roundW": rwin,
                "roundL": rloss,
                "round_winrate": rwr,
                "elo": elo[s],
                "unique_opponents": len(opponents[s]),
            }
        )

    # Sort
    if args.metric == "winrate":
        rows.sort(key=lambda r: (r["winrate"], r["games"]), reverse=True)
    elif args.metric == "rounds":
        rows.sort(key=lambda r: (r["roundW"], r["round_winrate"], r["rounds"]), reverse=True)
    else:  # elo
        rows.sort(key=lambda r: (r["elo"], r["games"]), reverse=True)

    # Print
    print(f"Ranking metric: {args.metric}")
    print(
        f"{'#':>3}  {'strategy':<22}  {'ELO':>7}  {'games':>6}  {'W-L-D':>11}  {'win%':>7}  "
        f"{'rounds':>6}  {'rW-rL':>9}  {'rWin%':>7}  {'opp':>4}"
    )
    print("-" * 96)
    for i, r in enumerate(rows, 1):
        print(
            f"{i:>3}  {r['strategy']:<22}  {r['elo']:>7.1f}  {r['games']:>6}  "
            f"{r['W']:>3}-{r['L']:<3}-{r['D']:<3}  {100*r['winrate']:>6.1f}%  "
            f"{r['rounds']:>6}  {r['roundW']:>3}-{r['roundL']:<3}  {100*r['round_winrate']:>6.1f}%  "
            f"{r['unique_opponents']:>4}"
        )


if __name__ == "__main__":
    main()