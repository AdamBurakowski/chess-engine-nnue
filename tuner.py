# SPDX-License-Identifier: GPL-2.0-only

import sys
import json
import time
import os
import struct

from datetime import datetime

import numpy as np
import chess_board
import chess_engine

from chess_board import (
    EMPTY, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    WHITE, BLACK, TYPE_MASK,
    wP, wN, wB, wR, wQ, wK, bP, bN, bB, bR, bQ, bK,
    WKS, BKS, WQS, BQS, is_square_attacked,
)

N_FEAT = 12 * 64
BATCH = 8192
ALPHA = 400
CP_SCALE = 400
K = np.log(10) / CP_SCALE
QUIET_DIFF = 50
MIN_DEPTH = 15
MAX_ITERS = 20
TOL = 1e-4

# Based on Ronald Friederich's PeSTO's Evaluation Function
PHASE_WEIGHTS = (0, 0, 1, 1, 2, 4, 0)
BASE_MG_VALUES = (0, 82, 337, 365, 477, 1025, 0)
BASE_EG_VALUES = (0, 94, 281, 297, 512, 936, 0)

PIECE_MAP = {
    "P": wP, "N": wN, "B": wB, "R": wR, "Q": wQ, "K": wK,
    "p": bP, "n": bN, "b": bB, "r": bR, "q": bQ, "k": bK,
}

PAD_IDX = 384

def sigmoid(z):
    z = np.clip(z, -40, 40)
    return 1 / (1 + np.exp(-z))

def build_prior_weights():
    w0 = np.zeros(N_FEAT, dtype=np.float64)
    for ptype in range(1, 7):
        w0[(ptype - 1) * 64 : ptype * 64] = BASE_MG_VALUES[ptype]
        w0[(5 + ptype) * 64 : (6 + ptype) * 64] = BASE_EG_VALUES[ptype]

    pawn_invalid = list(range(0, 8)) + list(range(56, 64)) + list(range(384, 392)) + list(range(440, 448))
    w0[pawn_invalid] = 0.0
    return w0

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
    if len(white_pieces) + len(black_pieces) > 32:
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

def extract(gs, idx_row, sign_row):
    idx_row.fill(PAD_IDX)
    sign_row.fill(0)
    board = gs["board"]

    phase = 0
    k = 0

    for sq in gs["white_pieces"]:
        pt = board[sq] & TYPE_MASK
        phase += PHASE_WEIGHTS[pt]
        sq64 = ((sq >> 4) << 3) | (sq & 7)
        idx_row[k] = (pt - 1) * 64 + sq64
        sign_row[k] = 1
        k += 1

    for sq in gs["black_pieces"]:
        pt = board[sq] & TYPE_MASK
        phase += PHASE_WEIGHTS[pt]
        sq64 = ((7 - (sq >> 4)) << 3) | (sq & 7)
        idx_row[k] = (pt - 1) * 64 + sq64
        sign_row[k] = -1
        k += 1

    return min(phase, 24)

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

def fit_sigmoid_irls(X_idx, X_sign, X_phase, y, w0):
    n = len(y)
    w = w0.copy()
    reg = ALPHA * (K ** 2)
    eye = np.eye(N_FEAT, dtype=np.float64)

    fixed = (
        list(range(0, 8))
        + list(range(56, 64))
        + list(range(384, 392))
        + list(range(440, 448))
    )

    Xb_buf = np.zeros((BATCH, N_FEAT + 1), dtype=np.float64)

    for it in range(1, MAX_ITERS + 1):
        diff_prior = w - w0
        grad = reg * diff_prior
        hess = reg * eye.copy()
        total_loss = 0.0

        for start in range(0, n, BATCH):
            end = min(start + BATCH, n)
            bsz = end - start
            rows = np.arange(bsz)[:, None]

            Xb = Xb_buf[:bsz]
            Xb.fill(0.0)

            mg = X_phase[start:end, None] / 24.0
            eg = 1.0 - mg
            signs = X_sign[start:end]
            idx = X_idx[start:end]

            np.add.at(Xb, (rows, idx), signs * mg)
            np.add.at(Xb, (rows, idx + 384), signs * eg)

            Xb_valid = Xb[:, :N_FEAT]

            z = K * (Xb_valid @ w)
            p = sigmoid(z)
            yb = y[start:end]

            eps = 1e-12
            total_loss -= np.sum(yb * np.log(p + eps) + (1 - yb) * np.log(1 - p + eps))

            diff = p - yb
            weight = p * (1 - p)
            grad += K * (Xb_valid.T @ diff)
            hess += (K ** 2) * (Xb_valid.T @ (weight[:, None] * Xb_valid))

        grad[fixed] = 0
        hess[fixed, :] = 0
        hess[:, fixed] = 0
        hess[fixed, fixed] = 1

        step = np.linalg.solve(hess, grad)
        w -= step

        max_step = np.max(np.abs(step))
        avg_loss = (total_loss + 0.5 * reg * np.dot(diff_prior, diff_prior)) / n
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

def save_weights_bin(filepath, weights_768):
    packed = struct.pack("<768h", *(int(round(v)) for v in weights_768))
    with open(filepath, "wb") as f:
        f.write(packed)

def main():
    limit = parse_limit(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    path = sys.argv[2] if len(sys.argv) > 2 else "lichess_eval_subset.jsonl"
    tag = f"_{sys.argv[3]}" if len(sys.argv) > 3 else ""
    init_weights_path = sys.argv[4] if len(sys.argv) > 4 else None

    if init_weights_path:
        print(f"Loading {init_weights_path}...")
        chess_engine.load_weights(init_weights_path)
    else:
        w0_preview = build_prior_weights()
        for ptype in range(1, 7):
            mg_64 = w0_preview[(ptype - 1) * 64 : ptype * 64]
            eg_64 = w0_preview[(5 + ptype) * 64 : (6 + ptype) * 64]
            chess_engine.mg_pst[WHITE | ptype] = chess_engine.to_0x88_pst(mg_64, flip=False)
            chess_engine.mg_pst[BLACK | ptype] = chess_engine.to_0x88_pst(mg_64, flip=True)
            chess_engine.eg_pst[WHITE | ptype] = chess_engine.to_0x88_pst(eg_64, flip=False)
            chess_engine.eg_pst[BLACK | ptype] = chess_engine.to_0x88_pst(eg_64, flip=True)

    gs = chess_board.create_game_state()
    cap = limit if limit > 0 else 65_536

    X_idx = np.full((cap, 32), PAD_IDX, dtype=np.uint16)
    X_sign = np.zeros((cap, 32), dtype=np.int8)
    X_phase = np.zeros(cap, dtype=np.uint8)
    y_arr = np.zeros(cap, dtype=np.float32)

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
                X_idx.resize((cap, 32), refcheck=False)
                X_sign.resize((cap, 32), refcheck=False)
                X_phase.resize(cap, refcheck=False)
                y_arr.resize(cap, refcheck=False)

            X_phase[kept] = extract(gs, X_idx[kept], X_sign[kept])
            y_arr[kept] = target
            kept += 1

    if kept == 0:
        sys.exit("Error: 0 quiet positions kept.")

    y_arr = y_arr[:kept]

    print(f"\nFitting sigmoid model on {kept} positions from {path}...")

    X_idx = X_idx[:kept]
    X_sign = X_sign[:kept]
    X_phase = X_phase[:kept]
    y_arr = y_arr[:kept]

    w0 = build_prior_weights()
    w = fit_sigmoid_irls(X_idx, X_sign, X_phase, y_arr, w0)

    os.makedirs("tuned_weights", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"pesto_{timestamp}_kept{kept}_a{int(ALPHA)}_sig{tag}.bin"
    out_path = os.path.join("tuned_weights", filename)

    save_weights_bin(out_path, w)

    print(f"\nDone in {time.perf_counter() - t0:.1f}s (kept={kept})")
    print(f"Saved weights to: {out_path}\n")

    names = ("MG Pawn", "MG Knight", "MG Bishop", "MG Rook", "MG Queen", "MG King",
             "EG Pawn", "EG Knight", "EG Bishop", "EG Rook", "EG Queen", "EG King")
    for idx, name in enumerate(names):
        grid = np.rint(w[idx * 64 : (idx + 1) * 64]).astype(int).reshape(8, 8)
        print(f"{name}:\n{grid}\n")

if __name__ == "__main__":
    main()
