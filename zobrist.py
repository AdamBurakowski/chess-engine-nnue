# SPDX-License-Identifier: GPL-2.0-only

# Zobrist hashing keys and standalone hash helpers

from defs import BKS, BQS, EMPTY, MASK_64, WKS, WQS, bP, wP

DEFAULT_SEED = 0xC0FFEE1234567890


def splitmix64(seed):
    state = seed & MASK_64
    while True:
        state = (state + 0x9E3779B97F4A7C15) & MASK_64
        z = state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK_64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK_64
        yield z ^ (z >> 31)

def generate_tables(seed=DEFAULT_SEED):
    rng = splitmix64(seed)

    pieces = tuple(
        tuple(next(rng) for _ in range(64))
        for _ in range(12)
    )
    side = next(rng)

    castle_base = tuple(next(rng) for _ in range(4))
    castling = tuple(
        (castle_base[0] if rights & WKS else 0)
        ^ (castle_base[1] if rights & BKS else 0)
        ^ (castle_base[2] if rights & WQS else 0)
        ^ (castle_base[3] if rights & BQS else 0)
        for rights in range(16)
    )

    ep = tuple(next(rng) for _ in range(8))
    return pieces, side, castling, ep

ZOBRIST_PIECES, ZOBRIST_SIDE, ZOBRIST_CASTLING, ZOBRIST_EP = generate_tables()

def adjacent_ep_file(board, white_move, ep_sq):
    """Fallback EP file check (adjacent enemy pawn, ignoring pins) for standalone calls."""
    if ep_sq == -1:
        return -1
    file_idx = ep_sq & 7
    rank = ep_sq >> 3
    if white_move:
        if rank != 2:
            return -1
        if (file_idx > 0 and board[ep_sq + 7] == wP) or (
            file_idx < 7 and board[ep_sq + 9] == wP
        ):
            return file_idx
    else:
        if rank != 5:
            return -1
        if (file_idx > 0 and board[ep_sq - 9] == bP) or (
            file_idx < 7 and board[ep_sq - 7] == bP
        ):
            return file_idx
    return -1

def compute_zobrist_hash(gs, ep_file=None):
    board = gs["board"]
    h = 0
    for sq, piece in enumerate(board):
        if piece != EMPTY:
            h ^= ZOBRIST_PIECES[piece][sq]
    if not gs["white_move"]:
        h ^= ZOBRIST_SIDE
    h ^= ZOBRIST_CASTLING[gs["castling_rights"]]
    if ep_file is None:
        ep_file = adjacent_ep_file(board, gs["white_move"], gs["en_passant_possible"])
    if ep_file != -1:
        h ^= ZOBRIST_EP[ep_file]
    return h

def compute_pawn_hash(gs):
    h = 0
    for sq, piece in enumerate(gs["board"]):
        if piece == wP or piece == bP:
            h ^= ZOBRIST_PIECES[piece][sq]
    return h

def verify_zobrist_tables():
    base_keys = [k for row in ZOBRIST_PIECES for k in row]
    base_keys.append(ZOBRIST_SIDE)
    base_keys.extend(ZOBRIST_CASTLING[b] for b in (WKS, BKS, WQS, BQS))
    base_keys.extend(ZOBRIST_EP)

    assert len(base_keys) == 781, f"Expected 781 base keys, got {len(base_keys)}"
    assert 0 not in base_keys, "Found zero Zobrist base key!"
    assert len(set(base_keys)) == 781, "Found duplicate Zobrist base key!"
    assert ZOBRIST_CASTLING[0] == 0, "ZOBRIST_CASTLING[0] should be 0!"
    assert len(set(ZOBRIST_CASTLING)) == 16, "Duplicate derived castling hash!"
    return base_keys


if __name__ == "__main__":
    keys = verify_zobrist_tables()
    avg_bits = sum(k.bit_count() for k in keys) / len(keys)
    print(f"Verified {len(keys)} base Zobrist keys | avg set bits: {avg_bits:.2f}/64")
