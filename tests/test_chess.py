"""Headless tests for Parts 2-14. Run: python -m pytest tests -q  (or plain python)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import Chess
import SmartMoveFinder


def play(gs, notation):
    move = Chess.Move.from_notation(notation, gs.board)
    gs.make_move(move)
    return move


def empty():
    return [["--"] * 8 for _ in range(8)]


def test_starting_position_20_legal_moves():
    gs = Chess.GameState()
    assert len(gs.get_all_legal_moves()) == 20


def test_perft_depth2_is_400():
    gs = Chess.GameState()
    total = 0
    for m in gs.get_all_legal_moves():
        gs.make_move(m)
        total += len(gs.get_all_legal_moves())
        gs.undo_move()
    assert total == 400, total


def test_pawn_double_and_en_passant():
    gs = Chess.GameState()
    play(gs, "e2e4"); play(gs, "a7a6"); play(gs, "e4e5"); play(gs, "d7d5")
    legal = [m.get_chess_notation() for m in gs.get_all_legal_moves()]
    pos = Chess.Move.from_notation("e5d6", gs.board)
    assert any(m == pos for m in gs.get_all_legal_moves())
    gs.make_move(next(m for m in gs.get_all_legal_moves() if m == pos))
    assert gs.board[3][3] == "--" and gs.board[2][3] == "wp"  # captured pawn gone


def test_promotion_moves_generated():
    gs = Chess.GameState()
    b = empty(); b[1][0] = "wp"; b[7][4] = "wK"; b[0][7] = "bK"
    gs.set_position(b, white_to_move=True, castling=(False,) * 4)
    promos = [m for m in gs.get_all_legal_moves() if m.promotion]
    assert {m.promotion for m in promos} == {"Q", "R", "B", "N"}


def test_castling_and_rights_loss():
    gs = Chess.GameState()
    for n in ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"):
        play(gs, n)
    castle = Chess.Move.from_notation("e1g1", gs.board)
    assert any(m == castle for m in gs.get_all_legal_moves())
    play(gs, "f8c5"); play(gs, "e1g1")
    assert gs.board[7][6] == "wK" and gs.board[7][5] == "wR"
    assert gs.current_castling_right[0] is False
    gs.undo_move()
    assert gs.board[7][4] == "wK" and gs.board[7][7] == "wR"


def test_checkmate_fools_mate():
    gs = Chess.GameState()
    for n in ("f2f3", "e7e5", "g2g4", "d8h4"):
        play(gs, n)
    gs.update_game_status()
    assert gs.checkmate and "Black" in gs.game_over_message()


def test_stalemate_detection():
    gs = Chess.GameState()
    b = empty(); b[0][0] = "bK"; b[2][1] = "wQ"; b[7][7] = "wK"
    gs.set_position(b, white_to_move=False, castling=(False,) * 4)
    gs.update_game_status()
    assert gs.stalemate and not gs.checkmate


def test_undo_restores_board():
    gs = Chess.GameState()
    start = [r[:] for r in gs.board]
    for n in ("e2e4", "e7e5", "g1f3"):
        play(gs, n)
    for _ in range(3):
        gs.undo_move()
    assert gs.board == start and gs.white_to_move


def test_greedy_takes_free_queen():
    gs = Chess.GameState()
    b = empty(); b[7][4] = "wK"; b[4][4] = "wR"; b[0][4] = "bK"; b[4][0] = "bQ"
    gs.set_position(b, white_to_move=True, castling=(False,) * 4)
    move = SmartMoveFinder.find_greedy_move(gs)
    assert move.piece_captured == "bQ"


def test_negamax_finds_mate_in_1():
    gs = Chess.GameState()
    # Back-rank mate: Qd8# style. White Q on d7, black Kg8 boxed by own pawns.
    b = empty()
    b[0][6] = "bK"; b[1][5] = "bp"; b[1][6] = "bp"; b[1][7] = "bp"
    b[1][3] = "wQ"; b[7][4] = "wK"
    gs.set_position(b, white_to_move=True, castling=(False,) * 4)
    move = SmartMoveFinder.find_negamax_move(gs, depth=2)
    gs.make_move(move)
    gs.update_game_status()
    assert gs.checkmate, gs.game_over_message()


def test_ai_search_never_touches_live_board():
    """Regression: AI used to search the live board, so the UI flickered
    through every trial move. It must search a copy (GameState.copy)."""
    gs = Chess.GameState()
    play(gs, "e2e4")
    before = [r[:] for r in gs.board]
    log_before = list(gs.move_log)
    search_state = gs.copy()
    move = SmartMoveFinder.find_negamax_move(search_state, depth=2)
    assert move is not None
    assert gs.board == before, "live board changed during AI search!"
    assert gs.move_log == log_before


def run_all():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in tests:
        t0 = time.time()
        try:
            fn(); print(f"PASS {fn.__name__} ({time.time()-t0:.2f}s)")
        except Exception as e:
            failed += 1; print(f"FAIL {fn.__name__}: {e}")
    print(f"\n{len(tests)-failed}/{len(tests)} passed")
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if run_all() else 0)
