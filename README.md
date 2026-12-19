# Szachy z Marcinkiem

A from-scratch Python chess engine, Pygame GUI, and perft verifier. The project combines piece-centric bitboard and mailbox board representation for fast move generation and O(1) square lookup, iterative deepening alpha-beta search with LMR/NMP/SEE, a multiprocess Pygame frontend.

## Features

- **Magic Bitboard Engine (`defs.py`, `zobrist.py`, `chess_board.py`)**
  - Magic bitboards with dense piece indexing and 16-bit encoded moves.
  - Pin-aware legal move generation using `BETWEEN` and `LINE` tables, plus per-side threat maps.
  - `splitmix64`-seeded Zobrist hashing (including `ep_hash_file` and `pawn_hash`), threefold repetition tracking, and fifty-move rule detection.
  - `undo_move` state/leak checks in `perft.py`.
- **Search & Evaluation (`chess_engine.py`)**
  - Iterative deepening Negamax with alpha-beta pruning, transposition table, and quiescence search.
  - Move ordering with SEE, killer moves, LMR (late move reductions), and NMP (null-move pruning).
  - Tapered middlegame/endgame evaluation.
- **Pygame Frontend (`chess_main.py`)**
  - Supports **Human vs. Human**, **Human vs. AI**, and **AI vs. AI** modes.
  - Smooth animations, legal move / capture highlights, interactive pawn promotion, right-click arrows, FEN loading, and a scrollable move log.

## Requirements

- Python 3.10+
- `pygame-ce` (for `chess_main.py`)

```bash
pip install pygame-ce
```

## Usage

### Playing the Game

```bash
python3 chess_main.py
```

#### Controls

| Input | Action |
| :--- | :--- |
| **Left Click** | Select piece / make move / choose promotion piece |
| **Right Click / Drag** | Draw board arrows |
| **Mouse Wheel** (over right panel) | Scroll algebraic notation move log |
| **`Left Arrow`** | Undo last ply |
| **`SPACE`** | Pause / resume the engine |
| **`R`** | Reset the board |
| **`Esc`** | Cancel pending pawn promotion |
| **`E`** | Export PGN to the terminal |

### Tuning Piece-Square Tables

Tuner is a legacy feature only available on an outdated `test` branch.

### Perft & Verification

```bash
python3 perft.py <depth> [suite_name | all | fen] [--verify] (depth must be >= 1)
```

## Project Structure

```text
chess-engine-nnue/
├── chess_main.py
├── chess_board.py
├── chess_engine.py
├── defs.py
├── zobrist.py
├── perft.py
├── pieces/
│   ├── LICENSE
│   └── ...
├── LICENSE
└── README.md
```

## License

- Source code is licensed under the **GNU General Public License v2.0** (see `LICENSE`).
- Piece graphics in `pieces/` are dedicated to the public domain under **CC0 1.0 Universal** (see `pieces/LICENSE`).
