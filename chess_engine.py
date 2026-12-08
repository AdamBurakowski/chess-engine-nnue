# SPDX-License-Identifier: GPL-2.0-only

# Robot doing robot things
import time
import struct

from chess_board import (
    PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    WHITE, BLACK, TYPE_MASK,
    move_start, move_end, move_piece, move_captured,
    move_promo, move_is_castle, is_square_attacked,
    gen_pseudo_legal_moves, get_search_key, make_move, undo_move,
)
from opening_book import pick_book_move

USE_BOOK = True
nodes = 0

PHASE_WEIGHTS = (0, 0, 1, 1, 2, 4, 0)

piece_value = (0, 100, 320, 330, 500, 900, 0)

mg_pst = [(0,) * 128 for i in range(23)]
eg_pst = [(0,) * 128 for i in range(23)]

def load_weights(filepath, depth=6, max_q_depth=8):
    global DEPTH, MAX_Q_DEPTH
    DEPTH = depth
    MAX_Q_DEPTH = max_q_depth
    transposition_table.clear()

    with open(filepath, "rb") as f:
        raw = struct.unpack("<768h", f.read(1536))

    for ptype in range(1, 7):
        mg_64 = raw[(ptype - 1) * 64 : ptype * 64]
        eg_64 = raw[(5 + ptype) * 64 : (6 + ptype) * 64]

        mg_pst[WHITE | ptype] = to_0x88_pst(mg_64, flip=False)
        mg_pst[BLACK | ptype] = to_0x88_pst(mg_64, flip=True)
        eg_pst[WHITE | ptype] = to_0x88_pst(eg_64, flip=False)
        eg_pst[BLACK | ptype] = to_0x88_pst(eg_64, flip=True)

def to_0x88_pst(pst_64, flip=False):
    pst = [0] * 128
    for sq64, val in enumerate(pst_64):
        r, c = divmod(sq64, 8)
        if flip:
            r = 7 - r
        pst[(r << 4) | c] = val
    return tuple(pst)

CHECKMATE = 1_000_000
DEPTH = 4
MAX_Q_DEPTH = 8  # Cap quiescence

EXACT = 0
LOWER_BOUND = 1
UPPER_BOUND = 2

TT_MASK = (1 << 20) - 1
transposition_table = {}

def score_to_tt(score, ply):
    if score > CHECKMATE - 1000:
        return score + ply
    if score < -CHECKMATE + 1000:
        return score - ply
    return score


def score_from_tt(score, ply):
    if score > CHECKMATE - 1000:
        return score - ply
    if score < -CHECKMATE + 1000:
        return score + ply
    return score

def store_tt_entry(key, depth, score, flag, best_move, ply):
    old_entry = transposition_table.get(key)

    if old_entry is not None:
        if old_entry["depth"] > depth:
            return
        if (
            old_entry["depth"] == depth
            and old_entry["flag"] == EXACT
            and flag != EXACT
        ):
            return

    if len(transposition_table) > TT_MASK and key not in transposition_table:
        transposition_table.pop(next(iter(transposition_table)))

    transposition_table[key] = {
        "depth": depth,
        "score": score_to_tt(score, ply),
        "flag": flag,
        "best_move": best_move,
    }

def score_moves(moves, tt_move=None, pv_move=None):
    scores = []
    for move in moves:
        if move == tt_move:
            scores.append(2_000_000)
        elif move == pv_move:
            scores.append(1_500_000)
        else:
            scores.append(move_priority(move))
    return scores

def pick_next_move(moves, scores, start_idx):
    best_idx = start_idx
    best_score = scores[start_idx]
    for i in range(start_idx + 1, len(moves)):
        if scores[i] > best_score:
            best_score = scores[i]
            best_idx = i

    moves[start_idx], moves[best_idx] = moves[best_idx], moves[start_idx]
    scores[start_idx], scores[best_idx] = scores[best_idx], scores[start_idx]
    return moves[start_idx]

def find_best_move(gs, legal_moves=None, return_queue=None, use_book=None):
    global next_move, nodes, current_root_depth
    nodes = 0

    root_moves = list(legal_moves) if legal_moves is not None else gen_pseudo_legal_moves(gs)
    if not root_moves:
        return None

    book_enabled = USE_BOOK if use_book is None else use_book
    if book_enabled:
        book_move = pick_book_move(gs, root_moves)
        if book_move is not None:
            next_move = book_move
            if return_queue is not None:
                return_queue.put(next_move)
            return next_move

    next_move = root_moves[0]
    start = time.perf_counter()
    color_multiplier = 1 if gs["white_move"] else -1

    for depth in range(1, DEPTH + 1):
        current_root_depth = depth
        previous_nodes = nodes
        previous_best_move = next_move

        negamax(
            gs,
            depth,
            -CHECKMATE,
            CHECKMATE,
            color_multiplier,
            ply=0,
            pv_move=previous_best_move,
            root_moves=root_moves,
        )

        print(f"Depth {depth}: {nodes - previous_nodes:,} nodes")

    elapsed = time.perf_counter() - start
    print(f"Nodes: {nodes:,} | Time: {elapsed:.3f}s | NPS: {nodes / elapsed:,.0f}")
    if return_queue is not None:
        return_queue.put(next_move)
    return next_move

def negamax(
    gs, depth, alpha, beta, color_multiplier,
    ply=0, pv_move=None, root_moves=None
):
    global next_move, nodes
    nodes += 1

    original_alpha = alpha
    original_beta = beta

    if (ply > 0 and gs["repetition_counts"].get(gs["zobrist_hash"], 0) >= 2) or gs["half_move_clock"] >= 100:
        return 0

    position_key = get_search_key(gs)
    tt_entry = transposition_table.get(position_key)
    tt_move = tt_entry["best_move"] if tt_entry is not None else None

    if tt_entry is not None and ply > 0 and tt_entry["depth"] >= depth:
        tt_score = score_from_tt(tt_entry["score"], ply)

        if tt_entry["flag"] == EXACT:
            return tt_score
        elif tt_entry["flag"] == LOWER_BOUND:
            alpha = max(alpha, tt_score)
        elif tt_entry["flag"] == UPPER_BOUND:
            beta = min(beta, tt_score)

        if alpha >= beta:
            return tt_score

    moves = list(root_moves) if root_moves is not None else gen_pseudo_legal_moves(gs)

    if depth == 0:
        return quiescence(
            gs,
            alpha,
            beta,
            color_multiplier,
            ply=ply,
            q_depth=0
        )

    move_scores = score_moves(moves, tt_move=tt_move, pv_move=pv_move)

    max_score = -CHECKMATE
    best_move = None
    legal_moves_searched = 0

    for i in range(len(moves)):
        move = pick_next_move(moves, move_scores, i)

        if not make_move(gs, move):
            continue
        legal_moves_searched += 1

        score = -negamax(
            gs,
            depth - 1,
            -beta,
            -alpha,
            -color_multiplier,
            ply=ply + 1,
        )

        undo_move(gs)

        if score > max_score:
            max_score = score
            best_move = move
            if ply == 0:
                next_move = move

        alpha = max(alpha, max_score)
        if alpha >= beta:
            break

    if legal_moves_searched == 0:
        king_sq = gs["wk_pos"] if gs["white_move"] else gs["bk_pos"]
        enemy_color = BLACK if gs["white_move"] else WHITE
        if is_square_attacked(gs["board"], king_sq, enemy_color):
            return -(CHECKMATE - ply)
        return 0

    if max_score <= original_alpha:
        flag = UPPER_BOUND
    elif max_score >= original_beta:
        flag = LOWER_BOUND
    else:
        flag = EXACT

    if gs["half_move_clock"] < 90:
        store_tt_entry(position_key, depth, max_score, flag, best_move, ply)
    return max_score

def move_priority(move):
    score = 0
    captured = move_captured(move)
    piece_moved = move_piece(move)
    promo = move_promo(move)

    if captured:
        victim = piece_value[captured & TYPE_MASK]
        attacker = piece_value[piece_moved & TYPE_MASK]
        score += 100 * victim - attacker
    if promo:
        if promo == QUEEN:
            score += 900
        elif promo == KNIGHT:
            score += 300
        else:
            score += 100
    if not captured and not promo:
        piece_type = piece_moved & TYPE_MASK
        if piece_type != KING:
            pst = mg_pst[piece_moved]
            score += pst[move_end(move)] - pst[move_start(move)]
        if move_is_castle(move):  # Reward AI for castling
            score += 15

    return score

def quiescence(gs, alpha, beta, color_multiplier, ply=0, q_depth=0):
    global nodes
    nodes += 1

    if (ply > 0 and gs["repetition_counts"].get(gs["zobrist_hash"], 0) >= 2) or gs["half_move_clock"] >= 100:
        return 0

    king_sq = gs["wk_pos"] if gs["white_move"] else gs["bk_pos"]
    enemy_color = BLACK if gs["white_move"] else WHITE
    in_check = is_square_attacked(gs["board"], king_sq, enemy_color)

    if not in_check:
        stand_pat = color_multiplier * score_board(gs)

        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat
        if q_depth >= MAX_Q_DEPTH:
            return stand_pat

        moves = [
            m for m in gen_pseudo_legal_moves(gs)
            if move_captured(m) or move_promo(m)
        ]
    else:
        # Must search evasions when in check to avoid missing checkmate at MAX_Q_DEPTH
        moves = gen_pseudo_legal_moves(gs)

    scores = [move_priority(m) for m in moves]
    legal_moves_searched = 0

    for i in range(len(moves)):
        move = pick_next_move(moves, scores, i)

        # Delta pruning: skip captures that cannot possibly raise alpha
        if not in_check and not move_promo(move):
            captured_val = piece_value[move_captured(move) & TYPE_MASK]
            if stand_pat + captured_val + 150 < alpha:
                continue

        if not make_move(gs, move):
            continue
        legal_moves_searched += 1

        score = -quiescence(
            gs,
            -beta,
            -alpha,
            -color_multiplier,
            ply + 1,
            q_depth + 1
        )

        undo_move(gs)

        if score >= beta:
            return beta
        if score > alpha:
            alpha = score

    if in_check and legal_moves_searched == 0:
        return -(CHECKMATE - ply)

    return alpha

def score_board(gs):
    board = gs["board"]
    mg_score = 0
    eg_score = 0
    phase = 0

    for sq in gs["white_pieces"]:
        piece = board[sq]
        mg_score += mg_pst[piece][sq]
        eg_score += eg_pst[piece][sq]
        phase += PHASE_WEIGHTS[piece & TYPE_MASK]

    for sq in gs["black_pieces"]:
        piece = board[sq]
        mg_score -= mg_pst[piece][sq]
        eg_score -= eg_pst[piece][sq]
        phase += PHASE_WEIGHTS[piece & TYPE_MASK]

    if phase > 24:
        phase = 24
    return (mg_score * phase + eg_score * (24 - phase)) // 24
