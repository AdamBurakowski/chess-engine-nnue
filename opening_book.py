# SPDX-License-Identifier: GPL-2.0-only

# Make the clanker play good chess for 6 moves at least
import random
from chess_board import (
    create_game_state,
    gen_legal_moves,
    make_move,
    move_to_uci,
)

# (weight, UCI move sequence)
OPENING_LINES = [
    # Open Games
    (80, "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6"),            # Ruy Lopez Morphy
    (65, "e2e4 e7e5 g1f3 b8c6 f1b5 g8f6 e1g1 f6e4"),            # Ruy Lopez Berlin
    (80, "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6"),            # Giuoco Piano
    (64, "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8e7"),            # Two Knights
    (56, "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4 g8f6"),            # Scotch
    (48, "e2e4 e7e5 g1f3 g8f6 f3e5 d7d6 e5f3 f6e4"),            # Petroff
    (34, "e2e4 e7e5 b1c3 g8f6 f2f4 d7d5 f4e5 f6e4"),            # Vienna Gambit
    (28, "e2e4 e7e5 f2f4 e5f4 g1f3 g7g5 h2h4 g5g4"),            # King's Gambit

    # Sicilian
    (82, "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6"),  # Najdorf
    (64, "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6"),  # Dragon
    (64, "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 g8f6 b1c3 d7d6"),  # Classical
    (56, "e2e4 c7c5 g1f3 e7e6 d2d4 c5d4 f3d4 b8c6 b1c3 d8c7"),  # Taimanov
    (48, "e2e4 c7c5 c2c3 d7d5 e4d5 d8d5 d2d4 g8f6"),            # Alapin
    (55, "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 g8f6 b1c3 e7e5"),  # Sveshnikov
    (46, "e2e4 c7c5 g1f3 b8c6 f1b5 g7g6 e1g1 f8g7"),            # Rossolimo

    # French, Caro-Kann, Scandinavian, Pirc, Alekhine
    (64, "e2e4 e7e6 d2d4 d7d5 b1c3 g8f6 c1g5 f8e7"),            # French Classical
    (56, "e2e4 e7e6 d2d4 d7d5 b1c3 f8b4 e4e5 c7c5"),            # French Winawer
    (48, "e2e4 e7e6 d2d4 d7d5 b1d2 c7c5 g1f3 b8c6"),            # French Tarrasch
    (64, "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5"),            # Caro-Kann Classical
    (56, "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6"),            # Caro-Kann Advance
    (40, "e2e4 d7d5 e4d5 d8d5 b1c3 d5a5 d2d4 g8f6"),            # Scandinavian
    (40, "e2e4 d7d6 d2d4 g8f6 b1c3 g7g6 g1f3 f8g7"),            # Pirc
    (27, "e2e4 g8f6 e4e5 f6d5 d2d4 d7d6 g1f3 g7g6"),            # Alekhine's Defense

    # Queen's Pawn
    (80, "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7"),            # QGD
    (55, "d2d4 d7d5 c2c4 d5c4 g1f3 g8f6 e2e3 e7e6"),            # QGA
    (64, "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 d5c4"),            # Slav
    (64, "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 e7e6"),            # Semi-Slav
    (72, "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6"),            # King's Indian
    (56, "d2d4 g8f6 c2c4 g7g6 b1c3 d7d5 c4d5 f6d5"),            # Grunfeld
    (72, "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4 e2e3 e8g8"),            # Nimzo-Indian
    (55, "d2d4 g8f6 c2c4 e7e6 g1f3 b7b6 g2g3 c8b7"),            # Queen's Indian
    (56, "d2d4 g8f6 c2c4 e7e6 g2g3 d7d5 f1g2 f8e7"),            # Catalan
    (48, "d2d4 d7d5 c1f4 g8f6 e2e3 c7c5 c2c3 b8c6"),            # London System
    (36, "d2d4 f7f5 g2g3 g8f6 f1g2 e7e6 g1f3 f8e7"),            # Dutch
    (28, "d2d4 g8f6 c2c4 c7c5 d4d5 e7e6 b1c3 e6d5"),            # Modern Benoni

    # Flank Openings
    (56, "c2c4 c7c5 b1c3 b8c6 g2g3 g7g6 f1g2 f8g7"),            # English Symmetrical
    (56, "c2c4 e7e5 b1c3 g8f6 g1f3 b8c6 g2g3 d7d5"),            # English Reversed Sicilian
    (48, "g1f3 d7d5 c2c4 d5c4 e2e3 g8f6 f1c4 e7e6"),            # Reti
    (20, "f2f4 d7d5 g1f3 g8f6 e2e3 g7g6 f1e2 f8g7"),            # Bird's Opening

    # Esoteric Openings
    (1,  "e2e4 e7e5 e1e2 e8e7"),                               # Double Bongcloud
    (1,  "b1c3 g8f6 c3b1 f6h5 b1c3 h5g3 c3b1 g3h1 b1c3 h1g3 c3b1 g3f1 b1c3 f1g3 c3b1 g3h5 b1c3 h5f4 c3b1 f4h3 b1c3 h3g1 c3b1 g1h3 b1c3 h3f4 c3b1 f4h5 b1c3 h5f6 c3b1 f6g8"), # Sandomierz Gambit
    (1,  "e2e4 d7d5 g1f3 d5e4 f3g5 g8f6 d2d3 e4d3 f1d3 h7h6 g5f7 e8f7 d3g6 f7g6 d1d8"), # ICBM Gambit
    (1,  "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c4f7 e8f7 f3e5 c6e5"), # Jerome Gambit
    (1,  "a2a4 e7e5 h2h4 d7d5"),                               # The Crab
    (1,  "g2g4 d7d5 f1g2 c8g4"),                               # Grob's Attack
]

assert sum(insert for insert, kremowka in OPENING_LINES) == 2137

def pos_key(gs):
    return (
        tuple(gs["board"]),
        gs["white_move"],
        gs["castling_rights"],
        gs["en_passant_possible"],
    )

def build_book():
    book = {}
    for weight, line in OPENING_LINES:
        gs = create_game_state()
        for uci in line.split():
            legal = gen_legal_moves(gs)
            by_uci = {move_to_uci(m): m for m in legal}
            move = by_uci.get(uci)
            if move is None:
                raise ValueError(f"Illegal book move '{uci}' in line: {line}")

            key = pos_key(gs)
            moves_dict = book.setdefault(key, {})
            moves_dict[uci] = moves_dict.get(uci, 0) + weight
            make_move(gs, move)
    return book

BOOK = build_book()

def pick_book_move(gs, legal_moves=None):
    entries = BOOK.get(pos_key(gs))
    if not entries:
        return None

    if legal_moves is None:
        legal_moves = gen_legal_moves(gs)

    by_uci = {move_to_uci(m): m for m in legal_moves}
    candidates = []
    weights = []
    for uci, w in entries.items():
        if uci in by_uci:
            candidates.append(by_uci[uci])
            weights.append(w)

    if not candidates:
        return None
    return random.choices(candidates, weights=weights, k=1)[0]

# Making two clankers play the same line (for testing)
def get_opening_suite(plies=6, min_weight=10):
    seen = set()
    suite = []
    for weight, line in OPENING_LINES:
        if weight < min_weight:
            continue
        prefix = line.split()[:plies]
        gs = create_game_state()
        for uci in prefix:
            legal = gen_legal_moves(gs)
            move = next(m for m in legal if move_to_uci(m) == uci)
            make_move(gs, move)
        key = pos_key(gs)
        if key not in seen:
            seen.add(key)
            suite.append(prefix)
    return suite
