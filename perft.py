import sys
import time
from chess_board import (
    STARTING_FEN, create_game_state, gen_legal_moves,
    make_move, undo_move, verify_bitboards, verify_zobrist_hash
)

def perft(gs, depth, verify=False):
    if depth == 0:
        return 1
    moves = gen_legal_moves(gs)
    if depth == 1 and not verify:
        return len(moves)

    nodes = 0
    for move in moves:
            make_move(gs, move)
            if verify:
                verify_bitboards(gs)
                verify_zobrist_hash(gs)
            nodes += perft(gs, depth - 1, verify=verify)
            undo_move(gs)
            if verify:
                verify_bitboards(gs)
                verify_zobrist_hash(gs)
    return nodes

PERFT_SUITE = {
    "initialpos": (STARTING_FEN, {1: 20, 2: 400, 3: 8902, 4: 197281, 5: 4865609}),
    "kiwipete": ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -", {1: 48, 2: 2039, 3: 97862, 4: 4085603}),
    "pos3":     ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", {1: 14, 2: 191, 3: 2812, 4: 43238, 5: 674624}),
    "pos4":     ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", {1: 6, 2: 264, 3: 9467, 4: 422333}),
    "pos5":     ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", {1: 44, 2: 1486, 3: 62379, 4: 2103487}),
    "pos6":     ("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", {1: 46, 2: 2079, 3: 89890, 4: 3894594}),
}

def run_suite_entry(name, fen, expected_table, max_depth, verify):
    print(f"=== {name} ===")
    gs = create_game_state(fen)
    if verify:
        verify_bitboards(gs)
        verify_zobrist_hash(gs)

    for d in range(1, max_depth + 1):
        t0 = time.perf_counter()
        nodes = perft(gs, d, verify=verify)
        dt = time.perf_counter() - t0
        nps = nodes / max(dt, 1e-9)

        expected = expected_table.get(d)
        if expected is not None:
            expected_str = f"{expected:<10}"
            status = "MATCH" if nodes == expected else f"NO MATCH (diff: {nodes - expected:+d})"
        else:
            expected_str = f"{'N/A':<10}"
            status = "UNKNOWN"

        print(f"perft({d}) = {nodes:<10} | expected {expected_str} | {status:<24} | {dt:.3f}s ({nps:,.0f} NPS)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--verify"]
    verify_mode = "--verify" in sys.argv[1:]

    if not args or not args[0].isdigit() or int(args[0]) < 1:
        sys.exit("Usage: python3 perft.py <depth> [suite_name | all | fen] [--verify] (depth must be >= 1)")

    max_depth = int(args[0])
    target = args[1] if len(args) > 1 else "initialpos"

    if target == "all":
        for name, (fen, expected_table) in PERFT_SUITE.items():
            run_suite_entry(name, fen, expected_table, min(max_depth, max(expected_table)), verify_mode)
    elif target in PERFT_SUITE:
        fen, expected_table = PERFT_SUITE[target]
        run_suite_entry(target, fen, expected_table, max_depth, verify_mode)
    else:
        run_suite_entry("custom", target, {}, max_depth, verify_mode)
