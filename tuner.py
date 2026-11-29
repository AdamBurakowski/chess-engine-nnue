# SPDX-License-Identifier: GPL-2.0-only

import sys
import json
import time
import numpy as np
import chess_board
import chess_engine
from chess_board import (
    EMPTY, PAWN, KING, WHITE, BLACK, TYPE_MASK,
    wP, wN, wB, wR, wQ, wK, bP, bN, bB, bR, bQ, bK,
    WKS, BKS, WQS, BQS, is_square_attacked,
)

import os
from datetime import datetime

PST_FEAT = 7 * 64
N_FEAT = PST_FEAT + 5
BATCH = 8192
ALPHA = 100
CP_SCALE = 400
K = np.log(10) / CP_SCALE
QUIET_DIFF = 50
MIN_DEPTH = 15
MAX_ITERS = 20
TOL = 1e-4

PIECE_MAP = {
    "P": wP, "N": wN, "B": wB, "R": wR, "Q": wQ, "K": wK,
    "p": bP, "n": bN, "b": bB, "r": bR, "q": bQ, "k": bK,
}

NAMES = (
    "white_pawn_pst",
    "white_knight_pst",
    "white_bishop_pst",
    "white_rook_pst",
    "white_queen_pst",
    "white_king_mg_pst",
    "white_king_eg_pst",
)

def sigmoid(z):
    z = np.clip(z, -40, 40)
    return 1 / (1 + np.exp(-z))

def load_fen(gs, fen):
    parts = fen.split()
    if len(parts) < 2 or parts[1] not in ("w", "b"):
        return False

    ranks = parts[0].split("/")
    if len(ranks) != 8:
        return False

    board = [EMPTY] * 128
    white_pieces = gs["white_pieces"]
    black_pieces = gs["black_pieces"]
    white_pieces.clear()
    black_pieces.clear()
    wk_pos = -1
    bk_pos = -1

    for r, rank in enumerate(ranks):
        c = 0
        for ch in rank:
            if ch.isdigit():
                c += int(ch)
            else:
                p = PIECE_MAP.get(ch)
                if p is None or c >= 8:
                    return False
                sq = (r << 4) | c
                board[sq] = p
                if p & WHITE:
                    white_pieces.add(sq)
                    if p == wK:
                        wk_pos = sq
                else:
                    black_pieces.add(sq)
                    if p == bK:
                        bk_pos = sq
                c += 1
        if c != 8:
            return False

    if wk_pos == -1 or bk_pos == -1:
        return False

    gs["board"] = board
    gs["wk_pos"] = wk_pos
    gs["bk_pos"] = bk_pos
    gs["white_move"] = (parts[1] == "w")

    castle = parts[2] if len(parts) > 2 else "-"
    gs["castling_rights"] = (
        (WKS if "K" in castle else 0)
        | (WQS if "Q" in castle else 0)
        | (BKS if "k" in castle else 0)
        | (BQS if "q" in castle else 0)
    )

    ep = parts[3] if len(parts) > 3 else "-"
    if len(ep) == 2 and "a" <= ep[0] <= "h" and ep[1] in ("3", "6"):
        c = ord(ep[0]) - ord("a")
        r = 8 - int(ep[1])
        gs["en_passant_possible"] = (r << 4) | c
    else:
        gs["en_passant_possible"] = -1

    gs["half_move_clock"] = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0
    gs["move_log"].clear()
    gs["san_log"].clear()
    gs["en_passant_possible_log"] = [gs["en_passant_possible"]]
    gs["castling_rights_log"] = [gs["castling_rights"]]
    gs["state_log"].clear()
    gs["checkmate"] = False
    gs["stalemate"] = False
    gs["in_check"] = False

    h = chess_board.compute_zobrist_hash(gs)
    gs["zobrist_hash"] = h
    gs["position_history"] = [h]
    gs["repetition_counts"] = {h: 1}
    gs["repetition_signature"] = chess_board.repetition_token(h, 1)
    return True

def is_quiet(gs):
    if gs["white_move"]:
        own_k, opp_k, ally, enemy, sign = gs["wk_pos"], gs["bk_pos"], WHITE, BLACK, 1
    else:
        own_k, opp_k, ally, enemy, sign = gs["bk_pos"], gs["wk_pos"], BLACK, WHITE, -1

    if is_square_attacked(gs["board"], opp_k, ally):
        return False
    if is_square_attacked(gs["board"], own_k, enemy):
        return False

    static = sign * chess_engine.score_board(gs)
    q = chess_engine.quiescence(gs, -chess_engine.CHECKMATE, chess_engine.CHECKMATE, sign)
    return abs(q - static) <= QUIET_DIFF

def extract(gs, x):
    x.fill(0.0)
    mat = 0.0
    npm = 0
    board = gs["board"]

    for sq in gs["white_pieces"]:
        pt = board[sq] & TYPE_MASK
        if pt != KING:
            sq64 = ((sq >> 4) << 3) | (sq & 7)
            x[(pt - 1) * 64 + sq64] += 1.0
            x[PST_FEAT + (pt - 1)] += 1
            v = chess_engine.piece_value[pt]
            mat += v
            if pt != PAWN:
                npm += v

    for sq in gs["black_pieces"]:
        pt = board[sq] & TYPE_MASK
        if pt != KING:
            sq64 = ((7 - (sq >> 4)) << 3) | (sq & 7)
            x[(pt - 1) * 64 + sq64] -= 1.0
            x[PST_FEAT + (pt - 1)] -= 1
            v = chess_engine.piece_value[pt]
            mat -= v
            if pt != PAWN:
                npm += v

    mg = min(npm, 6400) / 6400.0
    eg = 1.0 - mg

    wk64 = ((gs["wk_pos"] >> 4) << 3) | (gs["wk_pos"] & 7)
    bk64 = ((7 - (gs["bk_pos"] >> 4)) << 3) | (gs["bk_pos"] & 7)

    x[5 * 64 + wk64] += mg
    x[5 * 64 + bk64] -= mg
    x[6 * 64 + wk64] += eg
    x[6 * 64 + bk64] -= eg
    return mat

def extract_target(rec):
    evals = rec.get("evals")
    if not evals:
        return None

    best = max(evals, key=lambda e: e.get("depth", 0))
    if best.get("depth", 0) < MIN_DEPTH:
        return None

    pvs = best.get("pvs")
    if not pvs:
        return None

    pv0 = pvs[0]
    if "cp" in pv0:
        return float(sigmoid(K * pv0["cp"]))
    if "mate" in pv0:
        return 1 if pv0["mate"] > 0 else 0
    return None

def fit_sigmoid_irls(X, mat, y):
    n = len(y)
    w = np.zeros(N_FEAT, dtype=np.float64)
    reg = ALPHA * (K ** 2)
    eye = np.eye(N_FEAT, dtype=np.float64)
    fixed = list(range(0, 8)) + list(range(56, 64)) + [PST_FEAT]

    for it in range(1, MAX_ITERS + 1):
        grad = reg * w
        hess = reg * eye.copy()
        total_loss = 0

        for start in range(0, n, BATCH):
            end = min(start + BATCH, n)
            Xb = X[start:end].astype(np.float64)
            z = K * (mat[start:end] + Xb @ w)
            p = sigmoid(z)
            yb = y[start:end]

            eps = 1e-12
            total_loss -= np.sum(yb * np.log(p + eps) + (1 - yb) * np.log(1 - p + eps))

            diff = p - yb
            weight = p * (1 - p)
            grad += K * (Xb.T @ diff)
            hess += (K ** 2) * (Xb.T @ (weight[:, None] * Xb))

        grad[fixed] = 0
        hess[fixed, :] = 0
        hess[:, fixed] = 0
        hess[fixed, fixed] = 1

        step = np.linalg.solve(hess, grad)
        w -= step

        max_step = np.max(np.abs(step))
        avg_loss = (total_loss + 0.5 * reg * np.dot(w, w)) / n
        print(f"iter={it:2d}  bce_loss={avg_loss:.6f}  max_dw={max_step:.4f} cp")
        if max_step < TOL:
            break

    return w

def parse_limit(s):
    s = s.lower()
    if s in ("0", "all"):
        return 0
    if s.endswith("k"):
        return int(s[:-1]) * 1000
    if s.endswith("m"):
        return int(s[:-1]) * 1_000_000
    return int(s)

def main():
    path = sys.argv[2] if len(sys.argv) > 2 else "lichess_eval_subset.jsonl"
    limit = parse_limit(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    tag = f"_{sys.argv[3]}" if len(sys.argv) > 3 else ""

    gs = chess_board.create_game_state()
    cap = limit if limit > 0 else 65_536
    X = np.zeros((cap, N_FEAT), dtype=np.float32)
    mat_arr = np.zeros(cap, dtype=np.float64)
    y_arr = np.zeros(cap, dtype=np.float64)

    scanned = 0
    kept = 0
    t0 = time.perf_counter()

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if limit and kept >= limit:
                break
            scanned += 1
            if scanned % 25_000 == 0:
                dt = time.perf_counter() - t0
                print(f"scanned={scanned} kept={kept} ({scanned / dt:.0f} lines/s)")

            rec = json.loads(line)
            target = extract_target(rec)
            if target is None:
                continue

            fen = rec.get("fen")
            if not fen or not load_fen(gs, fen) or not is_quiet(gs):
                continue

            if kept == cap:
                cap *= 2
                X.resize((cap, N_FEAT), refcheck=False)
                mat_arr.resize(cap, refcheck=False)
                y_arr.resize(cap, refcheck=False)

            mat_arr[kept] = extract(gs, X[kept])
            y_arr[kept] = target
            kept += 1

    if kept == 0:
        sys.exit("Error: 0 quiet positions kept.")

    X = X[:kept]
    mat_arr = mat_arr[:kept]
    y_arr = y_arr[:kept]

    print(f"\nFitting sigmoid model on {kept} positions from {path}...")
    w = fit_sigmoid_irls(X, mat_arr, y_arr)

    tuned_piece_value = list(chess_engine.piece_value)

    for i in range(5):
        grid = w[i * 64 : (i + 1) * 64]
        if i == 0:
            mean_val = float(np.mean(grid[8:56]))
            grid[8:56] -= mean_val
        else:
            mean_val = float(np.mean(grid))
            grid -= mean_val
        tuned_piece_value[i + 1] = int(round(tuned_piece_value[i + 1] + w[PST_FEAT + i] + mean_val))

    tuned_piece_value = tuple(tuned_piece_value)

    os.makedirs("tuned_weights", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"weights_{timestamp}_kept{kept}_a{int(ALPHA)}_sig{tag}.py"
    history_path = os.path.join("tuned_weights", filename)

    header = (
        f"# timestamp={timestamp} kept={kept} "
        f"ALPHA={ALPHA} CP_SCALE={CP_SCALE} QUIET_DIFF={QUIET_DIFF} MIN_DEPTH={MIN_DEPTH}\n"
        f"piece_value = {tuned_piece_value}\n\n"
    )

    lines = [header]
    for i, name in enumerate(NAMES):
        grid = w[i * 64 : (i + 1) * 64]
        lines.append(f"{name} = (")
        for r in range(8):
            row = ", ".join(f"{int(round(grid[r * 8 + c])):4d}" for c in range(8))
            lines.append(f"    {row},")
        lines.append(")\n")

    out_text = "\n".join(lines)

    with open(history_path, "w", encoding="utf-8") as out:
        out.write(out_text)

    print(f"\nDone in {time.perf_counter() - t0:.1f}s (kept={kept})")
    print(f"Saved history to: {history_path}\n")
    print(out_text)

if __name__ == "__main__":
    main()
