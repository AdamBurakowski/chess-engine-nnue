# SPDX-License-Identifier: GPL-2.0-only

# Shared constants, piece codes, bitboard masks, and encoding flags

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
COLOR_MASK = 1

MASK_64 = 0xFFFFFFFFFFFFFFFF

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

GEN_ALL = 0
GEN_NOISY = 1
GEN_QUIET = 2

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

FEN_PIECE_MAP = {
    "P": wP, "N": wN, "B": wB, "R": wR, "Q": wQ, "K": wK,
    "p": bP, "n": bN, "b": bB, "r": bR, "q": bQ, "k": bK,
}

PROMO_CHAR_TO_PIECE = {
    "n": KNIGHT, "b": BISHOP, "r": ROOK, "q": QUEEN
}

SYMBOL_TO_PIECE = {
    "N": KNIGHT, "B": BISHOP, "R": ROOK, "Q": QUEEN, "K": KING
}

COLS_TO_FILES = ("a", "b", "c", "d", "e", "f", "g", "h")
ROWS_TO_RANKS = ("8", "7", "6", "5", "4", "3", "2", "1")

PIECE_SYMBOLS = {
    PAWN: "P", KNIGHT: "N", BISHOP: "B", ROOK: "R", QUEEN: "Q", KING: "K"
}
