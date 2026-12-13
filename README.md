# ChessEngine — Python Chess Game + AI with Pygame

A complete, playable chess game with a built-in AI, built following the
16-part "How to Make a Chess Game with Pygame in Python" series
(Eddie Woo / freeCodeCamp style tutorial).

## What it contains

### Parts 1–10: The chess game (`Chess.py`, `ChessMain.py`)
| # | Feature |
|---|---|
| 1 | Pygame board, piece images (PNG in `images/`, Unicode glyph fallback) |
| 2 | Click-to-select, click-to-move |
| 3 | Undo moves (`Z`), full game-state restoration |
| 4 | Pawn moves, double push, captures |
| 5 | Pseudo-legal move generation for every piece |
| 6 | Check / checkmate / stalemate detection + end-game overlay |
| 7 | Efficient attack-scanning check detection |
| 8 | Pawn promotion (promotes to Queen in UI) & en passant |
| 9 | Castling with full rights/through-check validation |
| 10 | Move highlighting, legal-move dots, resetting (`R`), board flip (`F`), animations |

### Parts 11–16: The AI (`SmartMoveFinder.py`)
| # | Feature |
|---|---|
| 11 | Random-move AI |
| 12 | Greedy 1-ply evaluator (material) + plain minimax |
| 13 | Recursive minimax search |
| 14 | Negamax with alpha-beta pruning + move ordering |
| 15 | Mate-distance scoring ("fastest mate wins") + on-screen move log |
| 16 | AI runs in a worker thread — UI never freezes |

Future upgrades suggested in the series: opening books, transposition
tables / Zobrist hashing, bitboards, quiescence search, iterative deepening.

## Quick start

```bash
pip install -r requirements.txt
python ChessMain.py
```

Controls: **click** a piece, **click** its destination · `Z` undo · `R` reset · `F` flip board.
Use the right-hand panel to switch between 2 Players, Random/Greedy AI, and the
negamax AI at depths 1–4.

Piece images (optional): drop transparent PNGs named `wp.png`, `wN.png`, …
into `images/` — see `images/README.md`.

## Tests

```bash
python tests/test_chess.py      # no pytest needed
# or: pip install pytest && python -m pytest tests -q
```

Covers the 20-legal-moves / perft-2 = 400 invariants, en passant,
promotion, castling rights, Fool's Mate, stalemate, undo integrity,
greedy capture, and mate-in-1 for the AI.

## Project layout

```
Chess.py            core rules engine (no graphics dependency)
SmartMoveFinder.py  AI: random, greedy, minimax, negamax + alpha-beta
ChesMain -> ChessMain.py   pygame UI, animations, threaded AI
images/             optional piece PNGs
tests/              headless rule + AI tests
```

## Publishing to GitHub

From the project folder (once `gh` is installed and you're logged in):

```bash
git init
git add .
git commit -m "ChessEngine: complete pygame chess game + negamax AI"
gh repo create chess-engine --public --source=. --push
```

Or: create an empty repo at github.com/new, then
`git remote add origin https://github.com/USERNAME/chess-engine.git && git push -u origin main`.

## License

MIT — see `LICENSE`.
