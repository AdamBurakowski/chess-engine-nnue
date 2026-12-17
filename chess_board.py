# SPDX-License-Identifier: GPL-2.0-only

# Backend Stuff
import random

# Deterministic keys: the same program run always uses the same Zobrist table.
zobrist_rng = random.Random(0xC0FFEE)

WHITE, BLACK = 0, 1
PAWN, KNIGHT, BISHOP, ROOK = 0, 1, 2, 3
QUEEN, KING, NO_TYPE = 4, 5, 6

wP, bP = 0, 1
wN, bN = 2, 3
wB, bB = 4, 5
wR, bR = 6, 7
wQ, bQ = 8, 9
wK, bK = 10, 11
EMPTY = 12
EM = EMPTY
COLOR_MASK = 1

PIECES = (wP, wR, wN, wB, wQ, wK, bP, bR, bN, bB, bQ, bK)

ZOBRIST_PIECES = [
    [zobrist_rng.getrandbits(64) for _ in range(64)] if p in PIECES else [0] * 64 for p in range(12)]
ZOBRIST_SIDE = zobrist_rng.getrandbits(64)
ZOBRIST_CASTLING = [zobrist_rng.getrandbits(64) for _ in range(16)]
ZOBRIST_EP = [zobrist_rng.getrandbits(64) for _ in range(8)]

PAWN_ATTACKS = [[0] * 64 for _ in range(2)]
KNIGHT_ATTACKS = [0] * 64
KING_ATTACKS = [0] * 64

MASK_64 = 0xFFFFFFFFFFFFFFFF

ROOK_MASKS = [0] * 64
BISHOP_MASKS = [0] * 64
ROOK_MAGICS = [0] * 64
BISHOP_MAGICS = [0] * 64
ROOK_SHIFTS = [0] * 64
BISHOP_SHIFTS = [0] * 64
ROOK_ATTACKS = [None] * 64
BISHOP_ATTACKS = [None] * 64

NOT_A_FILE = 0xFEFEFEFEFEFEFEFE
NOT_H_FILE = 0x7F7F7F7F7F7F7F7F
RANK_1 = 0xFF00000000000000
RANK_3 = 0x0000FF0000000000
RANK_6 = 0x0000000000FF0000
RANK_8 = 0x00000000000000FF

WKS = 1  # 0001
BKS = 2  # 0010
WQS = 4  # 0100
BQS = 8  # 1000

FLAG_QUIET       = 0x0
FLAG_DOUBLE_PUSH = 0x1
FLAG_KINGSIDE    = 0x2
FLAG_QUEENSIDE   = 0x3
FLAG_CAPTURE     = 0x4
FLAG_EP          = 0x5
FLAG_PROMO       = 0x8

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

FEN_PIECE_MAP = {
    "P": wP, "N": wN, "B": wB, "R": wR, "Q": wQ, "K": wK,
    "p": bP, "n": bN, "b": bB, "r": bR, "q": bQ, "k": bK,
}

PROMO_CHAR_TO_PIECE = {"n": KNIGHT, "b": BISHOP, "r": ROOK, "q": QUEEN}
SYMBOL_TO_PIECE = {"N": KNIGHT, "B": BISHOP, "R": ROOK, "Q": QUEEN, "K": KING}

BETWEEN = [[0] * 64 for _ in range(64)]
LINE = [[0] * 64 for _ in range(64)]


def init_between_line_tables():
    for sq1 in range(64):
        r1, c1 = sq1 >> 3, sq1 & 7
        for sq2 in range(64):
            if sq1 == sq2:
                continue
            r2, c2 = sq2 >> 3, sq2 & 7
            dr, dc = r2 - r1, c2 - c1
            if dr == 0 or dc == 0 or abs(dr) == abs(dc):
                sr = (dr > 0) - (dr < 0)
                sc = (dc > 0) - (dc < 0)

                r, c = r1 + sr, c1 + sc
                while (r, c) != (r2, c2):
                    BETWEEN[sq1][sq2] |= 1 << ((r << 3) | c)
                    r += sr
                    c += sc

                line = 0
                r, c = r1, c1
                while 0 <= r < 8 and 0 <= c < 8:
                    line |= 1 << ((r << 3) | c)
                    r += sr
                    c += sc
                r, c = r1 - sr, c1 - sc
                while 0 <= r < 8 and 0 <= c < 8:
                    line |= 1 << ((r << 3) | c)
                    r -= sr
                    c -= sc
                LINE[sq1][sq2] = line

init_between_line_tables()

def init_leaper_tables():
    knight_deltas = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
    king_deltas = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

    for r in range(8):
        for c in range(8):
            sq = (r << 3) | c

            for dc in (-1, 1):
                nc = c + dc
                if 0 <= nc < 8:
                    if r > 0:
                        PAWN_ATTACKS[WHITE][sq] |= 1 << (((r - 1) << 3) | nc)
                    if r < 7:
                        PAWN_ATTACKS[BLACK][sq] |= 1 << (((r + 1) << 3) | nc)

            for dr, dc in knight_deltas:
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    KNIGHT_ATTACKS[sq] |= 1 << ((nr << 3) | nc)

            for dr, dc in king_deltas:
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    KING_ATTACKS[sq] |= 1 << ((nr << 3) | nc)

init_leaper_tables()

def rook_mask(sq):
    r, c = sq >> 3, sq & 7
    mask = 0
    for nr in range(r + 1, 7):
        mask |= 1 << ((nr << 3) | c)
    for nr in range(r - 1, 0, -1):
        mask |= 1 << ((nr << 3) | c)
    for nc in range(c + 1, 7):
        mask |= 1 << ((r << 3) | nc)
    for nc in range(c - 1, 0, -1):
        mask |= 1 << ((r << 3) | nc)
    return mask

def bishop_mask(sq):
    r, c = sq >> 3, sq & 7
    mask = 0
    for dr, dc in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        nr, nc = r + dr, c + dc
        while 1 <= nr <= 6 and 1 <= nc <= 6:
            mask |= 1 << ((nr << 3) | nc)
            nr += dr
            nc += dc
    return mask

def rook_attacks_loop(sq, occ):
    r, c = sq >> 3, sq & 7
    attacks = 0
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nr, nc = r + dr, c + dc
        while 0 <= nr <= 7 and 0 <= nc <= 7:
            bit = 1 << ((nr << 3) | nc)
            attacks |= bit
            if occ & bit:
                break
            nr += dr
            nc += dc
    return attacks

def bishop_attacks_loop(sq, occ):
    r, c = sq >> 3, sq & 7
    attacks = 0
    for dr, dc in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        nr, nc = r + dr, c + dc
        while 0 <= nr <= 7 and 0 <= nc <= 7:
            bit = 1 << ((nr << 3) | nc)
            attacks |= bit
            if occ & bit:
                break
            nr += dr
            nc += dc
    return attacks

def find_magic(sq, mask, fly_fn, rng):
    bits = mask.bit_count()
    shift = 64 - bits
    table_size = 1 << bits

    occs = []
    attacks = []
    sub = 0
    while True:
        occs.append(sub)
        attacks.append(fly_fn(sq, sub))
        sub = (sub - mask) & mask
        if sub == 0:
            break

    while True:
        magic = rng.getrandbits(64) & rng.getrandbits(64) & rng.getrandbits(64)
        if ((mask * magic) & 0xFF00000000000000).bit_count() < 6:
            continue

        table = [None] * table_size
        fail = False
        for occ, att in zip(occs, attacks):
            idx = ((occ * magic) & MASK_64) >> shift
            existing = table[idx]
            if existing is None:
                table[idx] = att
            elif existing != att:
                fail = True
                break

        if not fail:
            return magic, shift, table

def init_magic_tables():
    magic_rng = random.Random(0x1337BEEF)
    for sq in range(64):
        rmask = rook_mask(sq)
        ROOK_MASKS[sq] = rmask
        ROOK_MAGICS[sq], ROOK_SHIFTS[sq], ROOK_ATTACKS[sq] = find_magic(
            sq, rmask, rook_attacks_loop, magic_rng
        )

        bmask = bishop_mask(sq)
        BISHOP_MASKS[sq] = bmask
        BISHOP_MAGICS[sq], BISHOP_SHIFTS[sq], BISHOP_ATTACKS[sq] = find_magic(
            sq, bmask, bishop_attacks_loop, magic_rng
        )

init_magic_tables()

def get_rook_attacks(sq, occ_all):
    return ROOK_ATTACKS[sq][
        (((occ_all & ROOK_MASKS[sq]) * ROOK_MAGICS[sq]) & MASK_64) >> ROOK_SHIFTS[sq]
    ]

def get_bishop_attacks(sq, occ_all):
    return BISHOP_ATTACKS[sq][
        (((occ_all & BISHOP_MASKS[sq]) * BISHOP_MAGICS[sq]) & MASK_64) >> BISHOP_SHIFTS[sq]
    ]

def get_queen_attacks(sq, occ_all):
    return get_rook_attacks(sq, occ_all) | get_bishop_attacks(sq, occ_all)

def get_knight_attacks(sq, occ_all=0):
    return KNIGHT_ATTACKS[sq]

def is_insufficient_material(gs):
    occ_all = gs["occ_all"]
    total = occ_all.bit_count()
    if total > 4:
        return False
    if total == 2:
        return True

    board = gs["board"]
    minors = []
    bb = occ_all
    while bb:
        lsb = bb & -bb
        sq = lsb.bit_length() - 1
        bb ^= lsb
        ptype = board[sq] >> 1
        if ptype in (PAWN, ROOK, QUEEN):
            return False
        if ptype in (BISHOP, KNIGHT):
            minors.append((ptype, sq))

    if len(minors) == 1:
        return True
    if len(minors) == 2 and minors[0][0] == BISHOP and minors[1][0] == BISHOP:
        sq1, sq2 = minors[0][1], minors[1][1]
        return (((sq1 >> 3) + (sq1 & 7)) & 1) == (((sq2 >> 3) + (sq2 & 7)) & 1)
    return False

def create_game_state(fen=STARTING_FEN):
    parts = fen.strip().split()
    if len(parts) < 2 or parts[1] not in ("w", "b"):
        raise ValueError(f"Invalid FEN side to move: {fen}")

    ranks = parts[0].split("/")
    if len(ranks) != 8:
        raise ValueError(f"Invalid FEN rank count: {fen}")

    board = [EMPTY] * 64
    wk_pos = -1
    bk_pos = -1

    for r, rank in enumerate(ranks):
        c = 0
        for ch in rank:
            if "1" <= ch <= "8":
                c += int(ch)
            else:
                piece = FEN_PIECE_MAP.get(ch)
                if piece is None or c >= 8:
                    raise ValueError(f"Invalid FEN piece placement: {fen}")
                sq = (r << 3) | c
                board[sq] = piece
                if piece == wK:
                    if wk_pos != -1:
                        raise ValueError(f"Multiple white kings in FEN: {fen}")
                    wk_pos = sq
                elif piece == bK:
                    if bk_pos != -1:
                        raise ValueError(f"Multiple black kings in FEN: {fen}")
                    bk_pos = sq
                c += 1
        if c != 8:
            raise ValueError(f"Invalid FEN rank width: {fen}")

    if wk_pos == -1 or bk_pos == -1:
        raise ValueError(f"Missing king in FEN: {fen}")

    castle = parts[2] if len(parts) > 2 else "-"
    if castle != "-" and (not castle or any(ch not in "KQkq" for ch in castle)):
        raise ValueError(f"Invalid FEN castling rights: {fen}")
    castling_rights = (
        (WKS if "K" in castle else 0)
        | (WQS if "Q" in castle else 0)
        | (BKS if "k" in castle else 0)
        | (BQS if "q" in castle else 0)
    )

    ep = parts[3] if len(parts) > 3 else "-"
    if ep == "-":
        en_passant_possible = -1
    elif len(ep) == 2 and "a" <= ep[0] <= "h" and ep[1] in ("3", "6"):
        c = ord(ep[0]) - ord("a")
        r = 8 - int(ep[1])
        en_passant_possible = (r << 3) | c
    else:
        raise ValueError(f"Invalid FEN en passant square: {fen}")

    if len(parts) > 4:
        if not parts[4].isdigit():
            raise ValueError(f"Invalid FEN halfmove clock: {fen}")
        half_move_clock = int(parts[4])
    else:
        half_move_clock = 0

    bitboards = [0] * 12
    occ = [0] * 2
    for sq, piece in enumerate(board):
        if piece != EMPTY:
            bit = 1 << sq
            bitboards[piece] |= bit
            occ[piece & COLOR_MASK] |= bit

    gs = {
        "board": board,
        "bitboards": bitboards,
        "occ": occ,
        "occ_all": occ[WHITE] | occ[BLACK],
        "threats": [0, 0],
        "threats_by": [[0] * 6, [0] * 6],
        "checkers": 0,
        "pinned": 0,
        "white_move": parts[1] == "w",
        "move_log": [],
        "san_log": [],
        "wk_pos": wk_pos,
        "bk_pos": bk_pos,
        "en_passant_possible": en_passant_possible,
        "castling_rights": castling_rights,
        "state_log": [],
        "half_move_clock": half_move_clock,
        "zobrist_hash": 0,
        "position_history": [],
        "repetition_counts": {},
    }

    # Zobrist Hash
    zobrist_hash = compute_zobrist_hash(gs)
    gs["zobrist_hash"] = zobrist_hash
    gs["position_history"] = [zobrist_hash]
    gs["repetition_counts"] = {zobrist_hash: 1}
    update_threats(gs)

    return gs

def verify_bitboards(gs):
    expected_bb = [0] * 12
    expected_occ = [0] * 2
    expected_wk = -1
    expected_bk = -1

    for sq, piece in enumerate(gs["board"]):
        if piece != EMPTY:
            bit = 1 << sq
            expected_bb[piece] |= bit
            expected_occ[piece & COLOR_MASK] |= bit
            if piece == wK:
                expected_wk = sq
            elif piece == bK:
                expected_bk = sq

    assert gs["bitboards"] == expected_bb, "Piece bitboard desync!"
    assert gs["occ"][WHITE] == expected_occ[WHITE], "occ_w desync!"
    assert gs["occ"][BLACK] == expected_occ[BLACK], "occ_b desync!"
    assert gs["occ_all"] == (expected_occ[WHITE] | expected_occ[BLACK]), "occ_all desync!"
    assert gs["wk_pos"] == expected_wk, "wk_pos desync!"
    assert gs["bk_pos"] == expected_bk, "bk_pos desync!"

    saved_tactical = (
        gs["threats"],
        list(gs["threats_by"]),
        gs["checkers"],
        gs["pinned"],
    )
    update_threats(gs)
    assert gs["threats"] == saved_tactical[0], "threats desync!"
    assert gs["threats_by"] == saved_tactical[1], "threats_by desync!"
    assert gs["checkers"] == saved_tactical[2], "checkers desync!"
    assert gs["pinned"] == saved_tactical[3], "pinned desync!"

    king_sq = gs["wk_pos"] if gs["white_move"] else gs["bk_pos"]
    enemy_color = BLACK if gs["white_move"] else WHITE
    assert bool(gs["checkers"]) == is_square_attacked(gs, king_sq, enemy_color), "checkers/attack oracle mismatch!"

def verify_zobrist_hash(gs):
    calculated = compute_zobrist_hash(gs)

    if calculated != gs["zobrist_hash"]:
        raise AssertionError(
            f"Zobrist mismatch: "
            f"stored={gs['zobrist_hash']:#018x}, "
            f"calculated={calculated:#018x}"
        )

def compute_zobrist_hash(gs):
    board = gs["board"]
    h = 0
    for sq, piece in enumerate(gs["board"]):
        if piece != EMPTY:
            h ^= ZOBRIST_PIECES[piece][sq]
    if not gs["white_move"]:
        h ^= ZOBRIST_SIDE
    h ^= ZOBRIST_CASTLING[gs["castling_rights"]]
    if gs["en_passant_possible"] != -1:
        h ^= ZOBRIST_EP[gs["en_passant_possible"] & 7]
    return h

def is_threefold_repetition(gs):
    return gs["repetition_counts"].get(gs["zobrist_hash"], 0) >= 3

def update_repetition_history(gs, position_hash):
    gs["repetition_counts"][position_hash] = gs["repetition_counts"].get(position_hash, 0) + 1

def get_game_outcome(gs, legal_moves):
    if not legal_moves:
        white_move = gs["white_move"]
        king_sq = gs["wk_pos"] if white_move else gs["bk_pos"]
        enemy_color = BLACK if white_move else WHITE
        if bool(gs["threats"][enemy_color] & (1 << king_sq)):
            return "Black wins by checkmate" if white_move else "White wins by checkmate"
        return "Draw by stalemate"
    if is_threefold_repetition(gs):
        return "Draw by threefold repetition"
    if gs["half_move_clock"] >= 100:
        return "Draw by fifty-move rule"
    if is_insufficient_material(gs):
        return "Draw by insufficient material"
    return None

def make_move(gs, move):
    board = gs["board"]
    bitboards = gs["bitboards"]
    occ = gs["occ"]

    start_sq = move & 0x3F
    end_sq = (move >> 6) & 0x3F
    promo = move_promo(move)
    is_ep = move_is_ep(move)
    is_castle = move_is_castle(move)

    piece_moved = board[start_sq]
    ally_color = piece_moved & COLOR_MASK
    enemy_color = ally_color ^ COLOR_MASK
    piece_captured = ((PAWN << 1) | enemy_color) if is_ep else board[end_sq]

    gs["state_log"].append((
        gs["zobrist_hash"],
        gs["half_move_clock"],
        gs["en_passant_possible"],
        gs["castling_rights"],
        gs["threats"],
        gs["threats_by"],
        gs["checkers"],
        gs["pinned"],
        piece_captured,
    ))

    old_castling_rights = gs["castling_rights"]
    old_enpassant = gs["en_passant_possible"]

    start_bit = 1 << start_sq
    end_bit = 1 << end_sq

    zobrist = gs["zobrist_hash"]
    zobrist ^= ZOBRIST_CASTLING[old_castling_rights]
    if old_enpassant != -1:
        zobrist ^= ZOBRIST_EP[old_enpassant & 7]

    # MOVE LOGIC
    final_piece = ((promo) << 1 | ally_color) if promo else piece_moved
    board[start_sq] = EMPTY
    board[end_sq] = final_piece

    bitboards[piece_moved] ^= start_bit
    bitboards[final_piece] ^= end_bit
    occ[ally_color] ^= start_bit | end_bit

    zobrist ^= ZOBRIST_PIECES[piece_moved][start_sq]
    zobrist ^= ZOBRIST_PIECES[final_piece][end_sq]

    if piece_captured != EMPTY:
        cp_sq = ((start_sq) & 56 | (end_sq & 7)) if is_ep else end_sq
        cp_bit = 1 << cp_sq

        if is_ep:
            board[cp_sq] = EMPTY
        bitboards[piece_captured] ^= cp_bit
        occ[enemy_color] ^= cp_bit
        zobrist ^= ZOBRIST_PIECES[piece_captured][cp_sq]

    gs["move_log"].append(move)

    if (piece_moved >> 1) == PAWN or piece_captured != EMPTY:
        gs["half_move_clock"] = 0
    else:
        gs["half_move_clock"] += 1

    gs["white_move"] = not gs["white_move"]
    zobrist ^= ZOBRIST_SIDE

    if piece_moved == wK:
        gs["wk_pos"] = end_sq
    elif piece_moved == bK:
        gs["bk_pos"] = end_sq

    if (piece_moved >> 1) == PAWN and abs(start_sq - end_sq) == 16:
        gs["en_passant_possible"] = (start_sq + end_sq) >> 1
        zobrist ^= ZOBRIST_EP[gs["en_passant_possible"] & 7]
    else:
        gs["en_passant_possible"] = -1

    if is_castle:
        if end_sq - start_sq == 2:
            # Kingside
            rook_start, rook_end = end_sq + 1, end_sq - 1
        else:
            # Queenside
            rook_start, rook_end = end_sq - 2, end_sq + 1

        rook = board[rook_start]
        rook_bits = (1 << rook_start) | (1 << rook_end)
        board[rook_end] = rook
        board[rook_start] = EMPTY
        bitboards[rook] ^= rook_bits
        occ[ally_color] ^= rook_bits
        zobrist ^= ZOBRIST_PIECES[rook][rook_start] ^ ZOBRIST_PIECES[rook][rook_end]

    gs["occ_all"] = occ[WHITE] | occ[BLACK]

    update_castling_rights(gs, start_sq, end_sq, piece_moved, piece_captured)
    zobrist ^= ZOBRIST_CASTLING[gs["castling_rights"]]

    gs["zobrist_hash"] = zobrist
    gs["position_history"].append(zobrist)
    update_repetition_history(gs, zobrist)

    update_threats(gs)

    return True

def make_null_move(gs):
    gs["state_log"].append((
        gs["zobrist_hash"],
        gs["half_move_clock"],
        gs["en_passant_possible"],
        gs["castling_rights"],
        gs["threats"],
        gs["threats_by"],
        gs["checkers"],
        gs["pinned"],
        EMPTY,
    ))

    zobrist = gs["zobrist_hash"] ^ ZOBRIST_SIDE
    old_ep = gs["en_passant_possible"]
    if old_ep != -1:
        zobrist ^= ZOBRIST_EP[old_ep & 7]

    gs["white_move"] = not gs["white_move"]
    gs["en_passant_possible"] = -1
    gs["half_move_clock"] += 1
    gs["zobrist_hash"] = zobrist

    update_threats(gs)

def update_castling_rights(gs, start_sq, end_sq, piece_moved, piece_captured):
    # If the king moves
    if piece_moved == wK:
        gs["castling_rights"] &= ~(WKS | WQS)
    elif piece_moved == bK:
        gs["castling_rights"] &= ~(BKS | BQS)
    # If a rook moves from its original square
    elif piece_moved == wR:
        if start_sq == 56:
            gs["castling_rights"] &= ~WQS
        elif start_sq == 63:
            gs["castling_rights"] &= ~WKS
    elif piece_moved == bR:
        if start_sq == 0:
            gs["castling_rights"] &= ~BQS
        elif start_sq == 7:
            gs["castling_rights"] &= ~BKS
    # If a rook is captured on its original square
    if piece_captured == wR:
        if end_sq == 56:
            gs["castling_rights"] &= ~WQS
        elif end_sq == 63:
            gs["castling_rights"] &= ~WKS
    elif piece_captured == bR:
        if end_sq == 0:
            gs["castling_rights"] &= ~BQS
        elif end_sq == 7:
            gs["castling_rights"] &= ~BKS

def undo_move(gs):
    if gs["move_log"]:
        board = gs["board"]
        bitboards = gs["bitboards"]
        occ = gs["occ"]

        move = gs["move_log"].pop()
        (
            prev_hash,
            prev_half_move,
            prev_ep,
            prev_castling,
            prev_threats,
            prev_threats_by,
            prev_checkers,
            prev_pinned,
            piece_captured,
        ) = gs["state_log"].pop()
        current_hash = gs["zobrist_hash"]
        rep_counts = gs["repetition_counts"]
        count = rep_counts[current_hash]

        if count == 1:
            del rep_counts[current_hash]
        else:
            rep_counts[current_hash] = count - 1

        gs["position_history"].pop()

        start_sq = move & 0x3F
        end_sq = (move >> 6) & 0x3F
        promo = move_promo(move)
        is_ep = move_is_ep(move)
        is_castle = move_is_castle(move)

        final_piece = board[end_sq]
        ally_color = final_piece & COLOR_MASK
        piece_moved = ((PAWN << 1) | ally_color) if promo else final_piece
        start_bit = 1 << start_sq
        end_bit = 1 << end_sq

        # Restore piece position sets
        board[start_sq] = piece_moved
        board[end_sq] = EMPTY if is_ep else piece_captured

        bitboards[final_piece] ^= end_bit
        bitboards[piece_moved] ^= start_bit
        occ[ally_color] ^= start_bit | end_bit

        # Restore captured piece
        if piece_captured != EMPTY:
            enemy_color = piece_captured & COLOR_MASK
            cp_sq = ((start_sq & 56) | (end_sq & 7)) if is_ep else end_sq
            cp_bit = 1 << cp_sq
            if is_ep:
                board[cp_sq] = piece_captured
            bitboards[piece_captured] ^= cp_bit
            occ[enemy_color] ^= cp_bit

        gs["white_move"] = not gs["white_move"]
        if piece_moved == wK:
            gs["wk_pos"] = start_sq
        elif piece_moved == bK:
            gs["bk_pos"] = start_sq

        # Undo castling move
        if is_castle:
            if end_sq - start_sq == 2:
                rook_start, rook_end = end_sq - 1, end_sq + 1
            else:
                rook_start, rook_end = end_sq + 1, end_sq - 2
            rook = board[rook_start]
            rook_bits = (1 << rook_start) | (1 << rook_end)
            board[rook_end] = rook
            board[rook_start] = EMPTY
            bitboards[rook] ^= rook_bits
            occ[ally_color] ^= rook_bits

        gs["occ_all"] = occ[WHITE] | occ[BLACK]
        gs["zobrist_hash"] = prev_hash
        gs["half_move_clock"] = prev_half_move
        gs["en_passant_possible"] = prev_ep
        gs["castling_rights"] = prev_castling
        gs["threats"] = prev_threats
        gs["threats_by"] = prev_threats_by
        gs["checkers"] = prev_checkers
        gs["pinned"] = prev_pinned

def undo_null_move(gs):
    (
        prev_hash,
        prev_half_move,
        prev_ep,
        prev_castling,
        prev_threats,
        prev_threats_by,
        prev_checkers,
        prev_pinned,
        _,
    ) = gs["state_log"].pop()

    gs["white_move"] = not gs["white_move"]
    gs["en_passant_possible"] = prev_ep
    gs["castling_rights"] = prev_castling
    gs["half_move_clock"] = prev_half_move
    gs["zobrist_hash"] = prev_hash
    gs["threats"] = prev_threats
    gs["threats_by"] = prev_threats_by
    gs["checkers"] = prev_checkers
    gs["pinned"] = prev_pinned

def is_pseudo_legal(gs, move):
    if move == 0:
        return False

    start_sq = move & 0x3F
    end_sq = (move >> 6) & 0x3F
    flags = (move >> 12) & 0xF

    # 676767!
    if flags in (6, 7):
        return False

    board = gs["board"]
    piece = board[start_sq]
    if piece == EMPTY:
        return False

    ally_color = WHITE if gs["white_move"] else BLACK
    if (piece & COLOR_MASK) != ally_color:
        return False

    enemy_color = ally_color ^ COLOR_MASK
    ptype = piece >> 1
    target = board[end_sq]

    if target != EMPTY:
        if (target & COLOR_MASK) == ally_color or (target >> 1) == KING:
            return False

    is_promo = bool(flags & FLAG_PROMO)
    is_capture_flag = bool(flags & FLAG_CAPTURE)
    is_ep = flags == FLAG_EP
    is_castle = flags in (FLAG_KINGSIDE, FLAG_QUEENSIDE)
    is_double = flags == FLAG_DOUBLE_PUSH

    if ptype != PAWN and (is_promo or is_ep or is_double):
        return False
    if ptype != KING and is_castle:
        return False

    if is_ep:
        if target != EMPTY or end_sq != gs["en_passant_possible"]:
            return False
    else:
        if (target != EMPTY) != is_capture_flag:
            return False

    occ_all = gs["occ_all"]
    end_bit = 1 << end_sq

    if ptype == PAWN:
        forward = -8 if ally_color == WHITE else 8
        start_rank = 6 if ally_color == WHITE else 1
        promo_rank = 0 if ally_color == WHITE else 7

        if is_promo != ((end_sq >> 3) == promo_rank):
            return False

        if is_ep:
            if not (PAWN_ATTACKS[ally_color][start_sq] & end_bit):
                return False
            cp_sq = (start_sq & 56) | (end_sq & 7)
            if board[cp_sq] != ((PAWN << 1) | enemy_color):
                return False
        elif is_capture_flag:
            if not (PAWN_ATTACKS[ally_color][start_sq] & end_bit):
                return False
        elif is_double:
            if (start_sq >> 3) != start_rank:
                return False
            if end_sq != start_sq + (forward << 1):
                return False
            if board[start_sq + forward] != EMPTY:
                return False
        else:
            if end_sq != start_sq + forward:
                return False

    elif ptype == KING:
        if is_castle:
            rights = gs["castling_rights"]
            threats = gs["threats"][enemy_color]
            if ally_color == WHITE:
                if flags == FLAG_KINGSIDE:
                    if not (rights & WKS) or start_sq != 60 or end_sq != 62:
                        return False
                    if (occ_all & ((1 << 61) | (1 << 62))) or (threats & ((1 << 60) | (1 << 61) | (1 << 62))):
                        return False
                else:
                    if not (rights & WQS) or start_sq != 60 or end_sq != 58:
                        return False
                    if (occ_all & ((1 << 57) | (1 << 58) | (1 << 59))) or (threats & ((1 << 60) | (1 << 59) | (1 << 58))):
                        return False
            else:
                if flags == FLAG_KINGSIDE:
                    if not (rights & BKS) or start_sq != 4 or end_sq != 6:
                        return False
                    if (occ_all & ((1 << 5) | (1 << 6))) or (threats & ((1 << 4) | (1 << 5) | (1 << 6))):
                        return False
                else:
                    if not (rights & BQS) or start_sq != 4 or end_sq != 2:
                        return False
                    if (occ_all & ((1 << 1) | (1 << 2) | (1 << 3))) or (threats & ((1 << 4) | (1 << 3) | (1 << 2))):
                        return False
        else:
            if not (KING_ATTACKS[start_sq] & end_bit):
                return False

    elif ptype == KNIGHT:
        if not (KNIGHT_ATTACKS[start_sq] & end_bit):
            return False
    elif ptype == BISHOP:
        if not (get_bishop_attacks(start_sq, occ_all) & end_bit):
            return False
    elif ptype == ROOK:
        if not (get_rook_attacks(start_sq, occ_all) & end_bit):
            return False
    elif ptype == QUEEN:
        if not (get_queen_attacks(start_sq, occ_all) & end_bit):
            return False

    checkers = gs["checkers"]
    if checkers and ptype != KING:
        if checkers & (checkers - 1):
            return False
        king_sq = gs["wk_pos"] if ally_color == WHITE else gs["bk_pos"]
        checker_sq = checkers.bit_length() - 1
        evasion_mask = BETWEEN[king_sq][checker_sq] | checkers
        if is_ep:
            cp_sq = (start_sq & 56) | (end_sq & 7)
            if not ((evasion_mask & end_bit) or (checkers == (1 << cp_sq))):
                return False
        elif not (evasion_mask & end_bit):
            return False

    return True

def is_legal(gs, move):
    start_sq = move & 0x3F
    end_sq = (move >> 6) & 0x3F
    ally_color = WHITE if gs["white_move"] else BLACK
    enemy_color = ally_color ^ COLOR_MASK
    king_sq = gs["wk_pos"] if ally_color == WHITE else gs["bk_pos"]

    if move_is_ep(move):
        cp_sq = (start_sq & 56) | (end_sq & 7)
        occ_after_ep = gs["occ_all"] ^ (1 << start_sq) ^ (1 << cp_sq) ^ (1 << end_sq)
        bitboards = gs["bitboards"]
        enemy_rq = bitboards[(ROOK << 1) | enemy_color] | bitboards[(QUEEN << 1) | enemy_color]
        enemy_bq = bitboards[(BISHOP << 1) | enemy_color] | bitboards[(QUEEN << 1) | enemy_color]
        return not (
            (get_rook_attacks(king_sq, occ_after_ep) & enemy_rq)
            or (get_bishop_attacks(king_sq, occ_after_ep) & enemy_bq)
        )

    if start_sq == king_sq:
        return not bool(gs["threats"][enemy_color] & (1 << end_sq))

    if gs["pinned"] & (1 << start_sq):
        return bool(LINE[king_sq][start_sq] & (1 << end_sq))

    return True

def gen_legal_moves(gs, quiet=True):
    moves = []
    board = gs["board"]
    white_move = gs["white_move"]
    bitboards = gs["bitboards"]
    occ = gs["occ"]
    occ_all = gs["occ_all"]
    checkers = gs["checkers"]
    pinned = gs["pinned"]

    ally_color, enemy_color = (WHITE, BLACK) if white_move else (BLACK, WHITE)
    king_sq = gs["wk_pos"] if white_move else gs["bk_pos"]
    valid_targets = occ[enemy_color] if not quiet else (~occ[ally_color] & MASK_64)

    gen_leaper_moves(
        board,
        1 << king_sq,
        valid_targets & ~gs["threats"][enemy_color],
        KING_ATTACKS,
        moves
    )

    if checkers & (checkers - 1):
        return moves

    if checkers:
        checker_sq = checkers.bit_length() - 1
        evasion_mask = BETWEEN[king_sq][checker_sq] | checkers
    else:
        evasion_mask = MASK_64
        if quiet:
            gen_castle_moves(gs, moves)

    non_king_targets = valid_targets & evasion_mask

    gen_pawn_moves(
        gs,
        moves,
        evasion_mask,
        quiet=quiet
    )

    gen_leaper_moves(
        board,
        bitboards[(KNIGHT << 1) | ally_color] & ~pinned,
        non_king_targets,
        KNIGHT_ATTACKS,
        moves
    )

    for ptype, attack_fn in (
        (BISHOP, get_bishop_attacks),
        (ROOK, get_rook_attacks),
        (QUEEN, get_queen_attacks),
    ):
        sliders = bitboards[(ptype << 1) | ally_color]
        gen_slider_moves(board, sliders & ~pinned, non_king_targets, attack_fn, occ_all, moves)
        gen_slider_moves(board, sliders & pinned, non_king_targets, attack_fn, occ_all, moves, king_sq, True)

    return moves

def gen_tactical_moves(gs):
    return gen_legal_moves(gs, quiet=False)

def threats_by_side(bitboards, side, king_sq, enemy_king_sq, occ_all):
    occ_no_enemy_king = occ_all ^ (1 << enemy_king_sq)

    if side == WHITE:
        pawns = bitboards[wP]
        pawn_threats = ((pawns & NOT_A_FILE) >> 9) | ((pawns & NOT_H_FILE) >> 7)
    else:
        pawns = bitboards[bP]
        pawn_threats = (((pawns & NOT_A_FILE) << 7) | ((pawns & NOT_H_FILE) << 9)) & MASK_64

    knight_threats = 0
    bb = bitboards[(KNIGHT << 1) | side]
    while bb:
        lsb = bb & -bb
        knight_threats |= KNIGHT_ATTACKS[lsb.bit_length() - 1]
        bb ^= lsb

    bishop_threats = 0
    bb = bitboards[(BISHOP << 1) | side]
    while bb:
        lsb = bb & -bb
        bishop_threats |= get_bishop_attacks(lsb.bit_length() - 1, occ_no_enemy_king)
        bb ^= lsb

    rook_threats = 0
    bb = bitboards[(ROOK << 1) | side]
    while bb:
        lsb = bb & -bb
        rook_threats |= get_rook_attacks(lsb.bit_length() - 1, occ_no_enemy_king)
        bb ^= lsb

    queen_threats = 0
    bb = bitboards[(QUEEN << 1) | side]
    while bb:
        lsb = bb & -bb
        queen_threats |= get_queen_attacks(lsb.bit_length() - 1, occ_no_enemy_king)
        bb ^= lsb

    king_threats = KING_ATTACKS[king_sq]

    by_piece = [
        pawn_threats,
        knight_threats,
        bishop_threats,
        rook_threats,
        queen_threats,
        king_threats,
    ]
    total = (
        pawn_threats
        | knight_threats
        | bishop_threats
        | rook_threats
        | queen_threats
        | king_threats
    )

    return by_piece, total

def update_threats(gs):
    bitboards = gs["bitboards"]
    occ = gs["occ"]
    occ_all = gs["occ_all"]
    wk_pos = gs["wk_pos"]
    bk_pos = gs["bk_pos"]

    w_by, w_total = threats_by_side(bitboards, WHITE, wk_pos, bk_pos, occ_all)
    b_by, b_total = threats_by_side(bitboards, BLACK, bk_pos, wk_pos, occ_all)

    gs["threats_by"] = [w_by, b_by]
    gs["threats"] = [w_total, b_total]

    if gs["white_move"]:
        ally_color, enemy_color, king_sq = WHITE, BLACK, wk_pos
    else:
        ally_color, enemy_color, king_sq = BLACK, WHITE, bk_pos

    enemy_pawns = bitboards[(PAWN << 1) | enemy_color]
    enemy_knights = bitboards[(KNIGHT << 1) | enemy_color]
    enemy_bq = bitboards[(BISHOP << 1) | enemy_color] | bitboards[(QUEEN << 1) | enemy_color]
    enemy_rq = bitboards[(ROOK << 1) | enemy_color] | bitboards[(QUEEN << 1) | enemy_color]

    gs["checkers"] = (
        (PAWN_ATTACKS[ally_color][king_sq] & enemy_pawns)
        | (KNIGHT_ATTACKS[king_sq] & enemy_knights)
        | (get_bishop_attacks(king_sq, occ_all) & enemy_bq)
        | (get_rook_attacks(king_sq, occ_all) & enemy_rq)
    )

    pinned = 0
    sliders = (get_rook_attacks(king_sq, 0) & enemy_rq) | (get_bishop_attacks(king_sq, 0) & enemy_bq)
    while sliders:
        lsb = sliders & -sliders
        slider_sq = lsb.bit_length() - 1
        sliders ^= lsb
        between = BETWEEN[king_sq][slider_sq] & occ_all
        if between and not (between & (between - 1)):
            pinned |= between & occ[ally_color]
    gs["pinned"] = pinned

def attackers_to(gs, sq, occ):
    bb = gs["bitboards"]
    return (
        (PAWN_ATTACKS[BLACK][sq] & bb[wP])
        | (PAWN_ATTACKS[WHITE][sq] & bb[bP])
        | (KNIGHT_ATTACKS[sq] & (bb[wN] | bb[bN]))
        | (KING_ATTACKS[sq] & (bb[wK] | bb[bK]))
        | (get_bishop_attacks(sq, occ) & (bb[wB] | bb[bB] | bb[wQ] | bb[bQ]))
        | (get_rook_attacks(sq, occ) & (bb[wR] | bb[bR] | bb[wQ] | bb[bQ]))
    )

def is_square_attacked(gs, sq, by_color):
    bitboards = gs["bitboards"]
    occ_all = gs["occ_all"]
    defender_color = BLACK if by_color == WHITE else WHITE

    # Leaper attacks
    if PAWN_ATTACKS[defender_color][sq] & bitboards[(PAWN << 1) | by_color]:
        return True
    if KNIGHT_ATTACKS[sq] & bitboards[(KNIGHT << 1) | by_color]:
        return True
    if KING_ATTACKS[sq] & bitboards[(KING << 1) | by_color]:
        return True

    # Orthogonal sliders
    rq = bitboards[(ROOK << 1) | by_color] | bitboards[(QUEEN << 1) | by_color]
    if get_rook_attacks(sq, occ_all) & rq:
        return True

    # Diagonal sliders
    bq = bitboards[(BISHOP << 1) | by_color] | bitboards[(QUEEN << 1) | by_color]
    if get_bishop_attacks(sq, occ_all) & bq:
        return True

    return False

def add_pawn_move(start_sq, end_sq, is_capture, is_promo, moves):
    cap_flag = FLAG_CAPTURE if is_capture else FLAG_QUIET
    if is_promo:
        for promo in (QUEEN, ROOK, BISHOP, KNIGHT):
            moves.append(encode_move(start_sq, end_sq, FLAG_PROMO | cap_flag | (promo - KNIGHT)))
    else:
        moves.append(encode_move(start_sq, end_sq, cap_flag))

def gen_pawn_moves(gs, moves, ev_mask, quiet=True):
    bitboards = gs["bitboards"]
    occ_all = gs["occ_all"]
    empty = ~occ_all & MASK_64
    ep_sq = gs["en_passant_possible"]
    white_move = gs["white_move"]
    checkers = gs["checkers"]
    pinned = gs["pinned"]

    if white_move:
        king_sq = gs["wk_pos"]
        pawns = gs["bitboards"][wP]
        enemy_occ = gs["occ"][BLACK]

        cp_left = ((pawns & NOT_A_FILE) >> 9) & enemy_occ & ev_mask
        while cp_left:
            lsb = cp_left & -cp_left
            end_sq = lsb.bit_length() - 1
            cp_left ^= lsb
            start_sq = end_sq + 9
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(start_sq, end_sq, True, bool(lsb & RANK_8), moves)

        cp_right = ((pawns & NOT_H_FILE) >> 7) & enemy_occ & ev_mask
        while cp_right:
            lsb = cp_right & -cp_right
            end_sq = lsb.bit_length() - 1
            cp_right ^= lsb
            start_sq = end_sq + 7
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(start_sq, end_sq, True, bool(lsb & RANK_8), moves)

        if ep_sq != -1:
            cp_sq = ep_sq + 8
            ep_bit = 1 << ep_sq
            if not checkers or (ev_mask & ep_bit) or (checkers == (1 << cp_sq)):
                enemy_rq = bitboards[bR] | bitboards[bQ]
                enemy_bq = bitboards[bB] | bitboards[bQ]
                ep_attackers = PAWN_ATTACKS[BLACK][ep_sq] & pawns
                while ep_attackers:
                    lsb = ep_attackers & -ep_attackers
                    start_sq = lsb.bit_length() - 1
                    ep_attackers ^= lsb
                    occ_after_ep = occ_all ^ (1 << start_sq) ^ (1 << cp_sq) ^ ep_bit
                    if not (
                        (get_rook_attacks(king_sq, occ_after_ep) & enemy_rq)
                        or (get_bishop_attacks(king_sq, occ_after_ep) & enemy_bq)
                    ):
                        moves.append(encode_move(start_sq, ep_sq, FLAG_EP))

        single_push = (pawns >> 8) & empty
        pushes = ((single_push & RANK_8) if not quiet else single_push) & ev_mask
        while pushes:
            lsb = pushes & -pushes
            end_sq = lsb.bit_length() - 1
            pushes ^= lsb
            start_sq = end_sq + 8
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(end_sq + 8, end_sq, False, bool(lsb & RANK_8), moves)

        if quiet:
            double_push = (((single_push & RANK_3) >> 8) & empty) & ev_mask
            while double_push:
                lsb = double_push & -double_push
                end_sq = lsb.bit_length() - 1
                double_push ^= lsb
                start_sq = end_sq + 16
                if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                    continue
                moves.append(encode_move(end_sq + 16, end_sq, FLAG_DOUBLE_PUSH))
    else:
        king_sq = gs["bk_pos"]
        pawns = gs["bitboards"][bP]
        enemy_occ = gs["occ"][WHITE]

        cp_left = ((pawns & NOT_A_FILE) << 7) & enemy_occ & ev_mask
        while cp_left:
            lsb = cp_left & -cp_left
            end_sq = lsb.bit_length() - 1
            cp_left ^= lsb
            start_sq = end_sq - 7
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(start_sq, end_sq, True, bool(lsb & RANK_1), moves)

        cp_right = ((pawns & NOT_H_FILE) << 9) & enemy_occ & ev_mask
        while cp_right:
            lsb = cp_right & -cp_right
            end_sq = lsb.bit_length() - 1
            cp_right ^= lsb
            start_sq = end_sq - 9
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(start_sq, end_sq, True, bool(lsb & RANK_1), moves)

        if ep_sq != -1:
            cp_sq = ep_sq - 8
            ep_bit = 1 << ep_sq
            if not checkers or (ev_mask & ep_bit) or (checkers == (1 << cp_sq)):
                enemy_rq = bitboards[wR] | bitboards[wQ]
                enemy_bq = bitboards[wB] | bitboards[wQ]
                ep_attackers = PAWN_ATTACKS[WHITE][ep_sq] & pawns
                while ep_attackers:
                    lsb = ep_attackers & -ep_attackers
                    start_sq = lsb.bit_length() - 1
                    ep_attackers ^= lsb
                    occ_after_ep = occ_all ^ (1 << start_sq) ^ (1 << cp_sq) ^ ep_bit
                    if not (
                        (get_rook_attacks(king_sq, occ_after_ep) & enemy_rq)
                        or (get_bishop_attacks(king_sq, occ_after_ep) & enemy_bq)
                    ):
                        moves.append(encode_move(start_sq, ep_sq, FLAG_EP))

        single_push = (pawns << 8) & empty
        pushes = ((single_push & RANK_1) if not quiet else single_push) & ev_mask
        while pushes:
            lsb = pushes & -pushes
            end_sq = lsb.bit_length() - 1
            pushes ^= lsb
            start_sq = end_sq - 8
            if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                continue
            add_pawn_move(start_sq, end_sq, False, bool(lsb & RANK_1), moves)

        if quiet:
            double_push = ((single_push & RANK_6) << 8) & empty & ev_mask
            while double_push:
                lsb = double_push & -double_push
                end_sq = lsb.bit_length() - 1
                double_push ^= lsb
                start_sq = end_sq - 16
                if (pinned & (1 << start_sq)) and not (lsb & LINE[king_sq][start_sq]):
                    continue
                moves.append(encode_move(start_sq, end_sq, FLAG_DOUBLE_PUSH))

def has_non_pawn_material(gs, white):
    bb = gs["bitboards"]
    if white:
        return bool(gs["occ"][WHITE] & ~(bb[wP] | bb[wK]))
    return bool(gs["occ"][BLACK] & ~(bb[bP] | bb[bK]))

def serialize_moves(board, start_sq, targets, moves):
    while targets:
        lsb = targets & -targets
        end_sq = lsb.bit_length() -1
        targets ^= lsb
        flags = FLAG_CAPTURE if board[end_sq] != EMPTY else FLAG_QUIET
        moves.append(encode_move(start_sq, end_sq, flags))

def gen_leaper_moves(board, bb, valid_targets, attack_table, moves):
    while bb:
        lsb = bb & -bb
        sq = lsb.bit_length() - 1
        bb ^= lsb
        serialize_moves(board, sq, attack_table[sq] & valid_targets, moves)

def gen_slider_moves(board, bb, valid_targets, attack_fn, occ_all, moves, king_sq=None, pinned=False):
    while bb:
        lsb = bb & -bb
        sq = lsb.bit_length() - 1
        bb ^= lsb
        if not pinned:
            targets = attack_fn(sq, occ_all) & valid_targets
        else:
            targets = attack_fn(sq, occ_all) & valid_targets & LINE[king_sq][sq]
        serialize_moves(board, sq, targets, moves)

def gen_castle_moves(gs, moves):
    white_move = gs["white_move"]
    threats = gs["threats"][BLACK if white_move else WHITE]
    occ_all = gs["occ_all"]
    rights = gs["castling_rights"]


    if white_move:
        if (rights & WKS) and not (occ_all & ((1 << 61) | (1 << 62))):
            if not (threats & ((1 << 60) | (1 << 61) | (1 << 62))):
                moves.append(encode_move(60, 62, FLAG_KINGSIDE))
        if (rights & WQS) and not (occ_all & ((1 << 57) | (1 << 58) | (1 << 59))):
            if not (threats & ((1 << 60) | (1 << 59) | (1 << 58))):
                moves.append(encode_move(60, 58, FLAG_QUEENSIDE))
    else:
        if (rights & BKS) and not (occ_all & ((1 << 5) | (1 << 6))):
            if not (threats & ((1 << 4) | (1 << 5) | (1 << 6))):
                moves.append(encode_move(4, 6, FLAG_KINGSIDE))
        if (rights & BQS) and not (occ_all & ((1 << 1) | (1 << 2) | (1 << 3))):
            if not (threats & ((1 << 4) | (1 << 3) | (1 << 2))):
                moves.append(encode_move(4, 2, FLAG_QUEENSIDE))

COLS_TO_FILES = ("a", "b", "c", "d", "e", "f", "g", "h")
ROWS_TO_RANKS = ("8", "7", "6", "5", "4", "3", "2", "1")
PIECE_SYMBOLS = {PAWN: "P", KNIGHT: "N", BISHOP: "B", ROOK: "R", QUEEN: "Q", KING: "K"}

#     MOVE ENCODING / DECODING
# BITS   0-5: start_sq      (0x3F)
# BITS  6-11: end_sq        (0x3F)
# BITS 12-15: flags         (0x0F)

def encode_move(start_sq, end_sq, flags=FLAG_QUIET):
    return start_sq | (end_sq << 6) | (flags << 12)

def move_start(move): return move & 0x3F
def move_end(move): return (move >> 6) & 0x3F
def move_flags(move): return (move >> 12) & 0xF
def move_captured(move): return (move >> 14) & 1
def move_is_promo(move): return (move >> 15) & 1
def move_promo(move): return (((move >> 12) & 0x3) + KNIGHT) if (move & 0x8000) else 0
def move_is_ep(move): return (move & 0xF000) == (FLAG_EP << 12)
def move_is_castle(move): return (move & 0xE000) == (FLAG_KINGSIDE << 12)

def sq_to_algebraic(sq):
    return COLS_TO_FILES[sq & 7] + ROWS_TO_RANKS[sq >> 3]

def move_to_uci(move):
    promo = PIECE_SYMBOLS[move_promo(move)].lower() if move_promo(move) else ""
    return sq_to_algebraic(move_start(move)) + sq_to_algebraic(move_end(move)) + promo

def uci_to_move(gs, uci_str, legal_moves=None):
    uci = uci_str.strip().lower()
    if len(uci) not in (4, 5):
        raise ValueError(f"Invalid UCI move: {uci_str}")

    start_sq = algebraic_to_sq(uci[0:2])
    end_sq = algebraic_to_sq(uci[2:4])
    promo = 0
    if len(uci) == 5:
        promo = PROMO_CHAR_TO_PIECE.get(uci[4], -1)
        if promo == -1:
            raise ValueError(f"Invalid UCI promotion piece: {uci_str}")

    if legal_moves is None:
        legal_moves = gen_legal_moves(gs)

    for move in legal_moves:
        if (
            move_start(move) == start_sq
            and move_end(move) == end_sq
            and move_promo(move) == promo
        ):
            return move

    raise ValueError(f"Illegal or unrecognized UCI move: {uci_str}")

def move_to_san(gs, move, legal_moves=None):
    if legal_moves is None:
        legal_moves = gen_legal_moves(gs)

    start_sq = move_start(move)
    end_sq = move_end(move)
    piece_moved = gs["board"][start_sq]
    ptype = piece_moved >> 1
    captured = move_captured(move)
    promo = move_promo(move)

    if move_is_castle(move):
        san = "O-O" if (end_sq & 7) == 6 else "O-O-O"
    elif ptype == PAWN:
        end_square = sq_to_algebraic(end_sq)
        promo_str = f"={PIECE_SYMBOLS[promo]}" if promo else ""
        if captured:
            san = f"{COLS_TO_FILES[start_sq & 7]}x{end_square}{promo_str}"
        else:
            san = f"{end_square}{promo_str}"
    else:
        disambig = ""
        if ptype != KING:
            same_dest_starts = [
                move_start(m)
                for m in legal_moves
                if m != move
                and move_end(m) == end_sq
                and (gs["board"][move_start(m)] >> 1) == ptype
            ]
            if same_dest_starts:
                start_file = start_sq & 7
                start_rank = start_sq >> 3
                same_file = any((sq & 7) == start_file for sq in same_dest_starts)
                same_rank = any((sq >> 3) == start_rank for sq in same_dest_starts)

                if not same_file:
                    disambig = COLS_TO_FILES[start_file]
                elif not same_rank:
                    disambig = ROWS_TO_RANKS[start_rank]
                else:
                    disambig = sq_to_algebraic(start_sq)

        capture_str = "x" if captured else ""
        san = f"{PIECE_SYMBOLS[ptype]}{disambig}{capture_str}{sq_to_algebraic(end_sq)}"

    make_move(gs, move)
    if gs["checkers"]:
        san += "+" if gen_legal_moves(gs) else "#"
    undo_move(gs)

    return san

def algebraic_to_sq(alg):
    if len(alg) != 2 or not ("a" <= alg[0] <= "h") or not ("1" <= alg[1] <= "8"):
        raise ValueError(f"Invalid algebraic square: {alg}")
    c = ord(alg[0]) - ord("a")
    r = 8 - int(alg[1])
    return (r << 3) | c

def san_to_move(gs, san_str, legal_moves=None):
    if legal_moves is None:
        legal_moves = gen_legal_moves(gs)

    token = san_str.strip().rstrip("+#!?")
    if not token:
        raise ValueError(f"Empty SAN move: {san_str}")

    # Some write castle as 0-0-0 and others as O-O-O
    normalized_castle = token.replace("0", "O").upper()
    if normalized_castle in ("O-O", "O-O-O"):
        target_file = 6 if normalized_castle == "O-O" else 2
        for move in legal_moves:
            if move_is_castle(move) and (move_end(move) & 7) == target_file:
                return move
        raise ValueError(f"Illegal castling move: {san_str}")

    promo = 0
    if "=" in token:
        token, promo_part = token.split("=", 1)
        if len(promo_part) != 1 or promo_part.lower() not in PROMO_CHAR_TO_PIECE:
            raise ValueError(f"Invalid SAN promotion: {san_str}")
        promo = PROMO_CHAR_TO_PIECE[promo_part.lower()]
    elif token[-1] in ("Q", "R", "B", "N") and len(token) >= 3 and token[-2].isdigit():
        promo = PROMO_CHAR_TO_PIECE[token[-1].lower()]
        token = token[:-1]

    if len(token) < 2:
        raise ValueError(f"Malformed SAN move: {san_str}")

    end_sq = algebraic_to_sq(token[-2:])
    prefix = token[:-2]

    if prefix and prefix[0] in SYMBOL_TO_PIECE:
        ptype = SYMBOL_TO_PIECE[prefix[0]]
        disambig = prefix[1:].replace("x", "")
    else:
        ptype = PAWN
        disambig = prefix.replace("x", "")

    disambig_file = None
    disambig_rank = None
    for ch in disambig:
        if "a" <= ch <= "h":
            disambig_file = ord(ch) - ord("a")
        elif "1" <= ch <= "8":
            disambig_rank = 8 - int(ch)
        else:
            raise ValueError(f"Invalid disambiguation in SAN move: {san_str}")

    board = gs["board"]
    matches = []
    for move in legal_moves:
        if move_is_castle(move):
            continue
        if move_end(move) != end_sq or move_promo(move) != promo:
            continue
        start_sq = move_start(move)
        if (board[start_sq] >> 1) != ptype:
            continue
        if disambig_file is not None and (start_sq & 7) != disambig_file:
            continue
        if disambig_rank is not None and (start_sq >> 3) != disambig_rank:
            continue
        matches.append(move)

    if len(matches) != 1:
        raise ValueError(f"SAN move '{san_str}' matched {len(matches)} legal moves")

    return matches[0]
