"""
SmartMoveFinder.py — the AI brain (Parts 11-16).

  Part 11  random move AI
  Part 12  greedy 1-ply evaluator + plain minimax
  Part 13  recursive minimax
  Part 14  negamax with alpha-beta pruning (used by default)
  Part 15  bug fixes / move-log aware (score includes mate distance)
  Part 16  threaded search is handled in ChessMain.py; here the search is
           pure CPU so it is easy to call from a worker thread.

Evaluation: material + piece-square tables, from White's point of view.
Scores are from the side-to-move's point of view in negamax.
"""

import random

# ---------------------------------------------------------------- values ---

PIECE_SCORE = {"K": 0, "Q": 900, "R": 500, "B": 330, "N": 320, "p": 100}
CHECKMATE = 100000            # Part 15: prefer faster mates via depth bonus
STALEMATE = 0

# Piece-square tables (from White's perspective, row 0 = rank 8).
PAWN_TABLE = [
    [0, 0, 0, 0, 0, 0, 0, 0],
    [50, 50, 50, 50, 50, 50, 50, 50],
    [10, 10, 20, 30, 30, 20, 10, 10],
    [5, 5, 10, 25, 25, 10, 5, 5],
    [0, 0, 0, 20, 20, 0, 0, 0],
    [5, -5, -10, 0, 0, -10, -5, 5],
    [5, 10, 10, -20, -20, 10, 10, 5],
    [0, 0, 0, 0, 0, 0, 0, 0],
]
KNIGHT_TABLE = [
    [-50, -40, -30, -30, -30, -30, -40, -50],
    [-40, -20, 0, 0, 0, 0, -20, -40],
    [-30, 0, 10, 15, 15, 10, 0, -30],
    [-30, 5, 15, 20, 20, 15, 5, -30],
    [-30, 0, 15, 20, 20, 15, 0, -30],
    [-30, 5, 10, 15, 15, 10, 5, -30],
    [-40, -20, 0, 5, 5, 0, -20, -40],
    [-50, -40, -30, -30, -30, -30, -40, -50],
]
BISHOP_TABLE = [
    [-20, -10, -10, -10, -10, -10, -10, -20],
    [-10, 0, 0, 0, 0, 0, 0, -10],
    [-10, 0, 5, 10, 10, 5, 0, -10],
    [-10, 5, 5, 10, 10, 5, 5, -10],
    [-10, 0, 10, 10, 10, 10, 0, -10],
    [-10, 10, 10, 10, 10, 10, 10, -10],
    [-10, 5, 0, 0, 0, 0, 5, -10],
    [-20, -10, -10, -10, -10, -10, -10, -20],
]
ROOK_TABLE = [
    [0, 0, 0, 0, 0, 0, 0, 0],
    [5, 10, 10, 10, 10, 10, 10, 5],
    [-5, 0, 0, 0, 0, 0, 0, -5],
    [-5, 0, 0, 0, 0, 0, 0, -5],
    [-5, 0, 0, 0, 0, 0, 0, -5],
    [-5, 0, 0, 0, 0, 0, 0, -5],
    [-5, 0, 0, 0, 0, 0, 0, -5],
    [0, 0, 5, 10, 10, 5, 0, 0],
]
QUEEN_TABLE = [
    [-20, -10, -10, -5, -5, -10, -10, -20],
    [-10, 0, 0, 0, 0, 0, 0, -10],
    [-10, 0, 5, 5, 5, 5, 0, -10],
    [-5, 0, 5, 5, 5, 5, 0, -5],
    [0, 0, 5, 5, 5, 5, 0, -5],
    [-10, 5, 5, 5, 5, 5, 0, -10],
    [-10, 0, 5, 0, 0, 0, 0, -10],
    [-20, -10, -10, -5, -5, -10, -10, -20],
]
KING_MIDDLE_TABLE = [
    [-30, -40, -40, -50, -50, -40, -40, -30],
    [-30, -40, -40, -50, -50, -40, -40, -30],
    [-30, -40, -40, -50, -50, -40, -40, -30],
    [-30, -40, -40, -50, -50, -40, -40, -30],
    [-20, -30, -30, -40, -40, -30, -30, -20],
    [-10, -20, -20, -20, -20, -20, -20, -10],
    [20, 20, 0, 0, 0, 0, 20, 20],
    [20, 30, 10, 0, 0, 10, 30, 20],
]
PIECE_TABLES = {"p": PAWN_TABLE, "N": KNIGHT_TABLE, "B": BISHOP_TABLE,
                "R": ROOK_TABLE, "Q": QUEEN_TABLE, "K": KING_MIDDLE_TABLE}


def score_board(gs):
    """Static evaluation from White's point of view (Part 12)."""
    total = 0
    for r in range(8):
        for c in range(8):
            sq = gs.board[r][c]
            if sq == "--":
                continue
            kind = sq[1]
            table = PIECE_TABLES[kind]
            value = PIECE_SCORE[kind] + (table[r][c] if sq[0] == "w" else table[7 - r][c])
            total += value if sq[0] == "w" else -value
    return total


def score_from_side_to_move(gs):
    return score_board(gs) if gs.white_to_move else -score_board(gs)


# ------------------------------------------------------------ Part 11: random ---

def find_random_move(valid_moves):
    return random.choice(valid_moves) if valid_moves else None


# ------------------------------------------------------------ Part 12: greedy ---

def find_greedy_move(gs):
    """1-ply: pick the move whose resulting position scores best (Part 12)."""
    valid = gs.get_all_legal_moves()
    if not valid:
        return None
    turn_multiplier = 1 if gs.white_to_move else -1
    best_score = -CHECKMATE
    best = None
    for move in valid:
        gs.make_move(move)
        score = turn_multiplier * score_board(gs)
        gs.undo_move()
        if score > best_score:
            best_score, best = score, move
    return best


# ------------------------------------------------- Part 13: recursive minimax ---

def _minimax(gs, depth, white_to_move, legal_moves):
    legal_moves.sort(key=move_order_key)
    if digital_checkmate_or_stalemate(gs, legal_moves):
        return (-CHECKMATE + (10 - depth)) if gs.in_check else STALEMATE
    if depth == 0:
        return score_from_side_to_move(gs) if gs.white_to_move else -score_from_side_to_move(gs) \
            if False else score_board(gs) * (1 if white_to_move else -1)
    if white_to_move:
        best = -CHECKMATE
        for move in legal_moves:
            gs.make_move(move)
            best = max(best, _minimax(gs, depth - 1, False, gs.get_all_legal_moves()))
            gs.undo_move()
        return best
    best = CHECKMATE
    for move in legal_moves:
        gs.make_move(move)
        best = min(best, _minimax(gs, depth - 1, True, gs.get_all_legal_moves()))
        gs.undo_move()
    return best


def find_minimax_move(gs, depth=3):
    """Plain recursive minimax (Part 13). Kept for teaching/comparison."""
    valid = gs.get_all_legal_moves()
    if not valid:
        return None
    valid.sort(key=move_order_key)
    white_to_move = gs.white_to_move
    best_move, best_score = None, (-CHECKMATE if white_to_move else CHECKMATE)
    for move in valid:
        gs.make_move(move)
        score = _minimax(gs, depth - 1, not white_to_move, gs.get_all_legal_moves())
        gs.undo_move()
        if (white_to_move and score > best_score) or (not white_to_move and score < best_score):
            best_score, best_move = score, move
    return best_move


# --------------------------------------- Part 14: negamax + alpha-beta pruning ---

def move_order_key(move):
    """Move ordering (Part 14/16): captures & promotions first => more pruning."""
    score = 0
    if move.piece_captured != "--":
        score += 10 * PIECE_SCORE[move.piece_captured[1]] - PIECE_SCORE[move.piece_moved[1]] // 10
    if move.is_enpassant_move:
        score += 10 * PIECE_SCORE["p"]
    if move.promotion:
        score += PIECE_SCORE[move.promotion]
    return -score


def _negamax(gs, depth, alpha, beta):
    """Recursive negamax with alpha-beta pruning. Returns score for side to move."""
    legal = gs.get_all_legal_moves()
    if not legal:
        if gs.in_check_now(gs.white_to_move):
            return -CHECKMATE + (10 - depth)  # prefer the fastest mate (Part 15)
        return STALEMATE
    if depth == 0:
        return score_from_side_to_move(gs)

    legal.sort(key=move_order_key)
    best = -CHECKMATE - 1
    for move in legal:
        gs.make_move(move)
        score = -_negamax(gs, depth - 1, -beta, -alpha)
        gs.undo_move()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break  # beta cutoff
    return best


def find_negamax_move(gs, depth=3):
    """Best move by negamax + alpha-beta at `depth` (Part 14, used by the game)."""
    valid = gs.get_all_legal_moves()
    if not valid:
        return None
    valid.sort(key=move_order_key)
    best_move, best_score, alpha, beta = None, -CHECKMATE - 1, -CHECKMATE - 1, CHECKMATE + 1
    for move in valid:
        gs.make_move(move)
        score = -_negamax(gs, depth - 1, -beta, -alpha)
        gs.undo_move()
        if score > best_score:
            best_score, best_move = score, move
        if best_score > alpha:
            alpha = best_score
    return best_move


def digital_checkmate_or_stalemate(gs, legal_moves):
    """Part 15 helper: True if side to move has no legal moves (mate/stalemate)."""
    if legal_moves:
        return False
    gs.in_check = gs.in_check_now(gs.white_to_move)
    return True


# Default entry point used by ChessMain (Part 16 threading wraps this)
def find_best_move(gs, depth=3):
    return find_negamax_move(gs, depth)
