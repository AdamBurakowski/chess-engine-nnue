# SPDX-License-Identifier: GPL-2.0-only

# Robot doing robot things
from chess_board import (
    PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    WHITE, BLACK, COLOR_MASK,
    wP, bP, wB, bB, wR, bR, wQ, bQ, wK, bK,
    move_start, move_end, move_is_ep, move_captured,
    move_promo, move_is_castle, gen_legal_moves, gen_tactical_moves,
    make_move, undo_move, make_null_move, undo_null_move,
    has_non_pawn_material, is_pseudo_legal, is_legal,
    attackers_to, get_bishop_attacks, get_rook_attacks,
)
import time

nodes = 0

SEE_VALUES = (100, 320, 330, 500, 900, 20000, 0)

# Piece-Square Tables from Tomasz Michniewski's Simplified Evaluation Function
piece_value = [100, 320, 330, 500, 900, 0, 0]

white_pawn_pst = (
     0,   0,   0,   0,   0,   0,   0,   0,
    50,  50,  50,  50,  50,  50,  50,  50,
    10,  10,  20,  30,  30,  20,  10,  10,
     5,   5,  10,  25,  25,  10,   5,   5,
     0,   0,   0,  20,  20,   0,   0,   0,
     5,  -5, -10,   0,   0, -10,  -5,   5,
     5,  10,  10, -20, -20,  10,  10,   5,
     0,   0,   0,   0,   0,   0,   0,   0,
)

white_knight_pst = (
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
)

white_bishop_pst = (
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   5,   5,  10,  10,   5,   5, -10,
    -10,   0,  10,  10,  10,  10,   0, -10,
    -10,  10,  10,  10,  10,  10,  10, -10,
    -10,   5,   0,   0,   0,   0,   5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
)

white_rook_pst = (
     0,   0,   0,   0,   0,   0,   0,   0,
     5,  10,  10,  10,  10,  10,  10,   5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
     0,   0,   0,   5,   5,   0,   0,   0,
)

white_queen_pst = (
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
     -5,   0,   5,   5,   5,   5,   0,  -5,
      0,   0,   5,   5,   5,   5,   0,  -5,
    -10,   5,   5,   5,   5,   5,   0, -10,
    -10,   0,   5,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
)

white_king_mg_pst = (
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
     20,  20,   0,   0,   0,   0,  20,  20,
     20,  30,  10,   0,   0,  10,  30,  20,
)

white_king_eg_pst = (
    -50, -40, -30, -20, -20, -30, -40, -50,
    -30, -20, -10,   0,   0, -10, -20, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -30,   0,   0,   0,   0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
)

piece_position_scores = [None] * 12

pst_definitions = (
    (PAWN,   white_pawn_pst),
    (KNIGHT, white_knight_pst),
    (BISHOP, white_bishop_pst),
    (ROOK,   white_rook_pst),
    (QUEEN,  white_queen_pst),
    (KING,   white_king_mg_pst),
)

for ptype, grid_64 in pst_definitions:
    piece_position_scores[(ptype << 1) | WHITE] = grid_64
    piece_position_scores[(ptype << 1) | BLACK] = tuple(grid_64[sq ^ 56] for sq in range(64))

king_eg_position_scores = [None] * 12
king_eg_position_scores[wK] = white_king_eg_pst
king_eg_position_scores[bK] = tuple(white_king_eg_pst[sq ^ 56] for sq in range(64))

ENDGAME_MATERIAL_THRESHOLD = 2000
CHECKMATE = 1_000_000
MAX_PLY = 64
DEPTH = 8
MAX_Q_DEPTH = 8  # Cap quiescence

EXACT = 0
LOWER_BOUND = 1
UPPER_BOUND = 2

TT_MASK = (1 << 20) - 1
transposition_table = {}
killer_moves = [[0, 0] for _ in range(MAX_PLY)]

def store_killer(ply, move):
    if ply >= MAX_PLY or move_captured(move) or move_promo(move):
        return
    if killer_moves[ply][0] != move:
        killer_moves[ply][1] = killer_moves[ply][0]
        killer_moves[ply][0] = move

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

def score_moves(moves, gs, ply, tt_move=None, pv_move=None):
    k1, k2 = killer_moves[ply] if ply < MAX_PLY else (0, 0)
    scores = []
    for move in moves:
        if move == tt_move:
            scores.append(2_000_000)
        elif move == pv_move:
            scores.append(1_500_000)
        elif move_captured(move) or move_promo(move):
            base = move_priority(move, gs)
            scores.append((1_000_000 if see_ge(gs, move, 0) else -500_000) + base)
        elif move == k1:
            scores.append(900_000)
        elif move == k2:
            scores.append(850_000)
        else:
            scores.append(move_priority(move, gs))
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

def find_best_move(gs, legal_moves=None, return_queue=None):
    global next_move, nodes, current_root_depth
    nodes = 0

    root_moves = list(legal_moves) if legal_moves is not None else gen_legal_moves(gs)
    if not root_moves:
        return None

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
    print(f"Nodes: {nodes:,} | Time: {elapsed:.3f}s | NPS: {nodes / max(elapsed, 1e-9):,.0f}")
    if return_queue is not None:
        return_queue.put(next_move)
    return next_move

def negamax(
    gs, depth, alpha, beta, color_multiplier,
    ply=0, pv_move=None, root_moves=None, allow_null=True
):
    global next_move, nodes
    nodes += 1

    original_alpha = alpha
    original_beta = beta
    in_check = bool(gs["checkers"])

    if (ply > 0 and gs["repetition_counts"].get(gs["zobrist_hash"], 0) >= 2) or gs["half_move_clock"] >= 100:
        return 0

    position_key = gs["zobrist_hash"]
    tt_entry = transposition_table.get(position_key)
    tt_move = tt_entry["best_move"] if tt_entry is not None else None

    if (
        tt_entry is not None
        and ply > 0
        and tt_entry["depth"] >= depth
        and gs["half_move_clock"] < 90
    ):
        tt_score = score_from_tt(tt_entry["score"], ply)

        if tt_entry["flag"] == EXACT:
            return tt_score
        elif tt_entry["flag"] == LOWER_BOUND:
            alpha = max(alpha, tt_score)
        elif tt_entry["flag"] == UPPER_BOUND:
            beta = min(beta, tt_score)

        if alpha >= beta:
            return tt_score

    if depth <= 0:
        return quiescence(
            gs,
            alpha,
            beta,
            color_multiplier,
            ply=ply,
            q_depth=0
        )

    if (
        allow_null
        and ply > 0
        and depth >= 3
        and not in_check
        and has_non_pawn_material(gs, gs["white_move"])
    ):
        R = 2
        make_null_move(gs)
        null_score = -negamax(
            gs,
            depth - 1 - R,
            -beta,
            -beta + 1,
            -color_multiplier,
            ply=ply + 1,
            allow_null=False,
        )
        undo_null_move(gs)

        if null_score >= beta:
            return beta

    moves = list(root_moves) if root_moves is not None else gen_legal_moves(gs)
    if not moves:
        return -(CHECKMATE - ply) if in_check else 0

    move_scores = score_moves(moves, gs, ply, tt_move=tt_move, pv_move=pv_move)

    max_score = -CHECKMATE
    best_move = None

    for i in range(len(moves)):
        move = pick_next_move(moves, move_scores, i)
        is_tactical = bool(move_captured(move) or move_promo(move))

        make_move(gs, move)
        gives_check = bool(gs["checkers"])

        if i >= 4 and depth >= 3 and not in_check and not gives_check and not is_tactical:
            score = -negamax(
                gs,
                depth - 2,
                -alpha - 1,
                -alpha,
                -color_multiplier,
                ply=ply + 1,
                allow_null=True
            )
            if score > alpha:
                score = -negamax(
                gs,
                depth - 1,
                -beta,
                -alpha,
                -color_multiplier,
                ply=ply + 1,
                allow_null=True)
        else:
            score = -negamax(
                gs,
                depth - 1,
                -beta,
                -alpha,
                -color_multiplier,
                ply=ply + 1,
                allow_null=True
            )

        undo_move(gs)

        if score > max_score:
            max_score = score
            best_move = move
            if ply == 0:
                next_move = move

        alpha = max(alpha, max_score)
        if alpha >= beta:
            store_killer(ply, move)
            break

    if max_score <= original_alpha:
        flag = UPPER_BOUND
    elif max_score >= original_beta:
        flag = LOWER_BOUND
    else:
        flag = EXACT

    if gs["half_move_clock"] < 90:
        store_tt_entry(position_key, depth, max_score, flag, best_move, ply)
    return max_score

def move_priority(move, gs):
    board = gs["board"]
    score = 0
    captured = move_captured(move)
    start_sq = move_start(move)
    end_sq = move_end(move)
    piece_moved = board[start_sq]
    piece_type = piece_moved >> 1
    ally_color = piece_moved & COLOR_MASK
    enemy_color = ally_color ^ COLOR_MASK
    promo = move_promo(move)

    if captured:
        victim = piece_value[PAWN if move_is_ep(move) else (board[move_end(move)] >> 1)]
        attacker = piece_value[piece_moved >> 1]
        score += 100 * victim - attacker
    if promo:
        if promo == QUEEN:
            score += 900
        elif promo == KNIGHT:
            score += 300
        else:
            score += 100
    if not captured and not promo:
        piece_type = piece_moved >> 1
        if piece_type != KING:
            pst = piece_position_scores[piece_moved]
            score += pst[move_end(move)] - pst[move_start(move)]
        if move_is_castle(move):  # Reward AI for castling
            score += 15

    end_bit = 1 << end_sq
    enemy_threats_by = gs["threats_by"][enemy_color]
    for attacker_pt in range(piece_type):
        if enemy_threats_by[attacker_pt] & end_bit:
            score -= piece_value[piece_type] - piece_value[attacker_pt] // 2
            break


    return score

def quiescence(gs, alpha, beta, color_multiplier, ply=0, q_depth=0):
    global nodes
    nodes += 1

    if (ply > 0 and gs["repetition_counts"].get(gs["zobrist_hash"], 0) >= 2) or gs["half_move_clock"] >= 100:
        return 0

    if ply >= MAX_PLY:
        return color_multiplier * score_board(gs)

    in_check = bool(gs["checkers"])

    if not in_check:
        stand_pat = color_multiplier * score_board(gs)
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat
        if q_depth >= MAX_Q_DEPTH:
            return stand_pat

        moves = gen_tactical_moves(gs)
    else:
        # Must search evasions when in check to avoid missing checkmate at MAX_Q_DEPTH
        moves = gen_legal_moves(gs)
        if not moves:
            return -(CHECKMATE - ply)

    board = gs["board"]
    scores = [move_priority(m, gs) for m in moves]

    for i in range(len(moves)):
        move = pick_next_move(moves, scores, i)

        # Delta pruning: skip captures that cannot possibly raise alpha
        if not in_check and not move_promo(move):
            captured_val = piece_value[PAWN if move_is_ep(move) else (board[move_end(move)] >> 1)]
            if stand_pat + captured_val + 150 < alpha:
                continue
            if not see_ge(gs, move, 0):
                continue

        make_move(gs, move)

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

    return alpha

def score_board(gs):
    bitboards = gs["bitboards"]
    score = 0
    non_pawn_material = 0

    for ptype in (PAWN, KNIGHT, BISHOP, ROOK, QUEEN):
        val = piece_value[ptype]
        is_non_pawn = ptype != PAWN

        w_piece = (ptype << 1) | WHITE
        w_pst = piece_position_scores[w_piece]
        bb = bitboards[w_piece]
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            score += val + w_pst[sq]
            if is_non_pawn:
                non_pawn_material += val

        b_piece = (ptype << 1) | BLACK
        b_pst = piece_position_scores[b_piece]
        bb = bitboards[b_piece]
        while bb:
            lsb = bb & -bb
            sq = lsb.bit_length() - 1
            bb ^= lsb
            score -= val + b_pst[sq]
            if is_non_pawn:
                non_pawn_material += val

    mg_phase = min(non_pawn_material, 6400) / 6400.0
    eg_phase = 1.0 - mg_phase

    wk_score = (
        mg_phase * piece_position_scores[wK][gs["wk_pos"]]
        + eg_phase * king_eg_position_scores[wK][gs["wk_pos"]]
    )
    bk_score = (
        mg_phase * piece_position_scores[bK][gs["bk_pos"]]
        + eg_phase * king_eg_position_scores[bK][gs["bk_pos"]]
    )
    score += int(wk_score - bk_score)

    w_control = gs["threats"][WHITE].bit_count()
    b_control = gs["threats"][BLACK].bit_count()
    score += 2 * (w_control - b_control)

    return score

def see_ge(gs, move, threshold=0):
    if move_is_castle(move):
        return threshold <= 0

    board = gs["board"]
    bb = gs["bitboards"]
    start_sq = move_start(move)
    end_sq = move_end(move)
    promo = move_promo(move)
    is_ep = move_is_ep(move)

    victim = PAWN if is_ep else (board[end_sq] >> 1)
    promo_gain = (SEE_VALUES[promo] - SEE_VALUES[PAWN]) if promo else 0
    swap = SEE_VALUES[victim] + promo_gain - threshold
    if swap < 0:
        return False

    attacker = promo if promo else (board[start_sq] >> 1)
    swap = SEE_VALUES[attacker] - swap
    if swap <= 0:
        return True

    occ = gs["occ_all"] ^ (1 << start_sq) ^ (1 << end_sq)
    if is_ep:
        occ ^= 1 << ((start_sq & 56) | (end_sq & 7))

    attackers = attackers_to(gs, end_sq, occ)
    bq = bb[wB] | bb[bB] | bb[wQ] | bb[bQ]
    rq = bb[wR] | bb[bR] | bb[wQ] | bb[bQ]

    stm = (board[start_sq] & COLOR_MASK) ^ 1
    res = 1

    while True:
        attackers &= occ
        stm_attackers = attackers & gs["occ"][stm]
        if not stm_attackers:
            break

        res ^= 1

        for pt in range(PAWN, KING + 1):
            piece_bb = stm_attackers & bb[(pt << 1) | stm]
            if piece_bb:
                if pt == KING and (attackers & ~stm_attackers):
                    res ^= 1
                    return bool(res)
                lsb = piece_bb & -piece_bb
                occ ^= lsb
                if pt in (PAWN, BISHOP, QUEEN):
                    attackers |= get_bishop_attacks(end_sq, occ) & bq
                if pt in (ROOK, QUEEN):
                    attackers |= get_rook_attacks(end_sq, occ) & rq
                swap = SEE_VALUES[pt] - swap
                break

        if swap < res:
            break

        stm ^= 1

    return bool(res)
