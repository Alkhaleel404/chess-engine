"""
Chess.py — core game logic (Parts 2-9 of the series).

No pygame / graphics dependency here, so the engine can be unit-tested
headlessly and reused by any UI.

Board representation: 8x8 list of strings.
  "--"        empty square
  "wp","wN"... white pawn/knight/... ; "bp","bN"... black
Coordinates: board[row][col], row 0 = rank 8 (top), col 0 = file a.
"""

# ---------------------------------------------------------------- moves ---

class Move:
    ranks_to_rows = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
    rows_to_ranks = {v: k for k, v in ranks_to_rows.items()}
    files_to_cols = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
    cols_to_files = {v: k for k, v in files_to_cols.items()}

    def __init__(self, start_sq, end_sq, board, is_enpassant=False,
                 is_castle=False, promotion=""):
        self.start_row, self.start_col = start_sq
        self.end_row, self.end_col = end_sq
        self.piece_moved = board[self.start_row][self.start_col]
        self.piece_captured = board[self.end_row][self.end_col]
        self.is_enpassant_move = is_enpassant
        self.is_castle_move = is_castle
        # Promotion piece letter (uppercase at generation); "" = not a promotion
        self.promotion = promotion
        if self.piece_moved == "--" and not is_enpassant:
            raise ValueError(f"No piece on start square {start_sq}")
        # En-passant captured pawn sits beside the moving pawn, not on end_sq
        self.enpassant_captured_pos = (self.start_row, self.end_col) if is_enpassant else None
        self.move_id = (self.start_row * 64 + self.start_col * 8 + self.end_row * 8
                        + self.end_col) * 8 + (ord(promotion) if promotion else 0)

    def __eq__(self, other):
        return isinstance(other, Move) and self.move_id == other.move_id

    def __hash__(self):
        return self.move_id

    def __repr__(self):
        return self.get_chess_notation()

    def get_chess_notation(self):
        """Simple algebraic-ish notation, e.g. 'e2e4', 'e7e8q', 'O-O', 'exd5'."""
        if self.is_castle_move:
            return "O-O" if self.end_col > self.start_col else "O-O-O"
        capture = "x" if (self.piece_captured != "--" or self.is_enpassant_move) else ""
        piece = "" if self.piece_moved[1] == "p" else self.piece_moved[1]
        promo = ("=" + self.promotion) if self.promotion else ""
        return (f"{piece}{self.get_rank_file(self.start_row, self.start_col)}{capture}"
                f"{self.get_rank_file(self.end_row, self.end_col)}{promo}")

    # Backwards-friendly aliases
    def getChessNotation(self):
        return self.get_chess_notation()

    @staticmethod
    def get_rank_file(r, c):
        return Move.cols_to_files[c] + Move.rows_to_ranks[r]

    @classmethod
    def from_notation(cls, notation, board):
        """Build a Move from 'e2e4' / 'e7e8q' notation against a board."""
        notation = notation.strip().lower()
        if notation in ("o-o", "0-0"):
            return cls((0, 4), (0, 6), board, is_castle=True) if board[0][4][0] == "b" \
                else cls((7, 4), (7, 6), board, is_castle=True)
        if notation in ("o-o-o", "0-0-0"):
            return cls((0, 4), (0, 2), board, is_castle=True) if board[0][4][0] == "b" \
                else cls((7, 4), (7, 2), board, is_castle=True)
        s = (cls.ranks_to_rows[notation[1]], cls.files_to_cols[notation[0]])
        e = (cls.ranks_to_rows[notation[3]], cls.files_to_cols[notation[2]])
        promo = notation[4].upper() if len(notation) > 4 else ""
        piece = board[s[0]][s[1]]
        is_ep = piece[1] == "p" and s[1] != e[1] and board[e[0]][e[1]] == "--"
        return cls(s, e, board, is_enpassant=is_ep,
                   is_castle=(piece[1] == "K" and abs(e[1] - s[1]) == 2),
                   promotion=promo)


# -------------------------------------------------------------- game state ---

class GameState:
    def __init__(self):
        # Part 1: board layout
        self.board = [
            ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
            ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
            ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"],
        ]
        self.move_log = []
        self.white_king_location = (7, 4)
        self.black_king_location = (0, 4)
        self.in_check = False
        self.checkmate = False
        self.stalemate = False
        self.white_to_move = True
        # Part 8: en-passant target square (the square *behind* a pawn that
        # just double-pushed), or None.
        self.enpassant_possible = None  # (row, col) capturable square
        # Part 9: castling rights [wKside, wQside, bKside, bQside]
        self.current_castling_right = [True, True, True, True]
        self.castling_right_log = [self.current_castling_right[:]]

    # ---------------------------------------------------------- basics ---

    def color(self):
        return "w" if self.white_to_move else "b"

    def reset(self):
        self.__init__()

    def set_position(self, board, white_to_move=True, enpassant_possible=None,
                     castling=(True, True, True, True)):
        """Load an arbitrary position (used by tests / FEN-lite tooling)."""
        self.board = [row[:] for row in board]
        self.white_to_move = white_to_move
        self.enpassant_possible = enpassant_possible
        self.current_castling_right = list(castling)
        self.castling_right_log = [self.current_castling_right[:]]
        self.move_log = []
        for r in range(8):
            for c in range(8):
                if self.board[r][c] == "wK":
                    self.white_king_location = (r, c)
                elif self.board[r][c] == "bK":
                    self.black_king_location = (r, c)
        self.in_check = self.checkmate = self.stalemate = False

    def copy(self):
        """Independent snapshot for AI search.

        The search makes/undoes thousands of trial moves. It must never run
        on the live GameState being drawn, or the UI would flicker through
        every candidate position ('pre-moves'). Search a copy instead.
        """
        clone = GameState.__new__(GameState)
        clone.board = [row[:] for row in self.board]
        clone.move_log = list(self.move_log)
        clone.white_king_location = self.white_king_location
        clone.black_king_location = self.black_king_location
        clone.in_check = self.in_check
        clone.checkmate = self.checkmate
        clone.stalemate = self.stalemate
        clone.white_to_move = self.white_to_move
        clone.enpassant_possible = self.enpassant_possible
        clone.current_castling_right = list(self.current_castling_right)
        clone.castling_right_log = [list(r) for r in self.castling_right_log]
        return clone

    # ---------------------------------------------------------- making moves ---

    def make_move(self, move):
        """Apply a move and update all game state (Parts 3, 8, 9)."""
        self.board[move.start_row][move.start_col] = "--"
        self.enpassant_possible = None  # only valid for one turn

        # Pawn promotion (Part 8)
        placed = move.piece_moved
        if move.promotion:
            placed = move.piece_moved[0] + move.promotion

        # En passant capture removes the pawn beside the mover (Part 8)
        if move.is_enpassant_move:
            self.board[move.enpassant_captured_pos[0]][move.enpassant_captured_pos[1]] = "--"

        self.board[move.end_row][move.end_col] = placed

        # King-square tracking
        if placed.endswith("K"):
            if placed[0] == "w":
                self.white_king_location = (move.end_row, move.end_col)
            else:
                self.black_king_location = (move.end_row, move.end_col)

        # Record a just-double-pushed pawn for next-turn en passant (Part 8)
        if move.piece_moved == "wp" and move.start_row == 6 and move.end_row == 4:
            self.enpassant_possible = (5, move.start_col)
        elif move.piece_moved == "bp" and move.start_row == 1 and move.end_row == 3:
            self.enpassant_possible = (2, move.start_col)

        # Castling: also move the rook (Part 9)
        if move.is_castle_move:
            r = move.start_row
            if move.end_col == 6:      # king side
                self.board[r][5], self.board[r][7] = self.board[r][7], "--"
            else:                      # queen side
                self.board[r][3], self.board[r][0] = self.board[r][0], "--"

        self._update_castling_rights(move)
        self.castling_right_log.append(self.current_castling_right[:])

        self.move_log.append(move)
        self.white_to_move = not self.white_to_move

    def undo_move(self):
        """Reverse the last move exactly (Part 3)."""
        if not self.move_log:
            return
        move = self.move_log.pop()
        self.castling_right_log.pop()  # drop the state after `move`
        self.current_castling_right = self.castling_right_log[-1][:]
        self.enpassant_possible = None  # recomputed below from previous move

        # Restore the moved piece (un-promote first)
        restored = move.piece_moved
        self.board[move.start_row][move.start_col] = restored
        self.board[move.end_row][move.end_col] = move.piece_captured

        if move.is_enpassant_move:
            self.board[move.end_row][move.end_col] = "--"
            enemy = "b" if restored[0] == "w" else "w"
            self.board[move.enpassant_captured_pos[0]][move.enpassant_captured_pos[1]] = enemy + "p"

        if restored.endswith("K"):
            if restored[0] == "w":
                self.white_king_location = (move.start_row, move.start_col)
            else:
                self.black_king_location = (move.start_row, move.start_col)

        if move.is_castle_move:
            r = move.start_row
            if move.end_col == 6:
                self.board[r][7], self.board[r][5] = self.board[r][5], "--"
            else:
                self.board[r][0], self.board[r][3] = self.board[r][3], "--"

        # En passant available again iff the move before this one double-pushed
        if self.move_log:
            prev = self.move_log[-1]
            if prev.piece_moved == "wp" and prev.start_row == 6 and prev.end_row == 4:
                self.enpassant_possible = (5, prev.start_col)
            elif prev.piece_moved == "bp" and prev.start_row == 1 and prev.end_row == 3:
                self.enpassant_possible = (2, prev.start_col)

        self.white_to_move = not self.white_to_move
        self.checkmate = self.stalemate = False

    def _update_castling_rights(self, move):
        """Invalidate rights when king/rook moves or a corner rook is captured."""
        def strip_if_moved(r, c, idx):
            if move.start_row == r and move.start_col == c:
                self.current_castling_right[idx] = False
        def strip_if_captured(r, c, idx):
            if move.end_row == r and move.end_col == c and move.piece_captured != "--":
                self.current_castling_right[idx] = False

        strip_if_moved(7, 4, 0); strip_if_moved(7, 0, 1)   # white K/Q
        strip_if_moved(0, 4, 2); strip_if_moved(0, 0, 3)   # black K/Q
        strip_if_moved(7, 7, 0); strip_if_moved(7, 0, 1)
        strip_if_moved(0, 7, 2); strip_if_moved(0, 0, 3)
        strip_if_captured(7, 7, 0); strip_if_captured(7, 0, 1)
        strip_if_captured(0, 7, 2); strip_if_captured(0, 0, 3)

    # ---------------------------------------------------------- move generation ---

    def get_pseudo_legal_moves(self):
        """All moves ignoring whether they leave the king in check (Part 5)."""
        moves = []
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece == "--" or piece[0] != self.color():
                    continue
                kind = piece[1]
                if kind == "p":
                    moves += self._pawn_moves(r, c)
                elif kind == "N":
                    moves += self._jump_moves(r, c, [(-2, -1), (-2, 1), (-1, -2), (-1, 2),
                                                      (1, -2), (1, 2), (2, -1), (2, 1)])
                elif kind == "B":
                    moves += self._slide_moves(r, c, [(-1, -1), (-1, 1), (1, -1), (1, 1)])
                elif kind == "R":
                    moves += self._slide_moves(r, c, [(-1, 0), (1, 0), (0, -1), (0, 1)])
                elif kind == "Q":
                    moves += self._slide_moves(r, c, [(-1, -1), (-1, 1), (1, -1), (1, 1),
                                                      (-1, 0), (1, 0), (0, -1), (0, 1)])
                elif kind == "K":
                    moves += self._jump_moves(r, c, [(-1, -1), (-1, 0), (-1, 1), (0, -1),
                                                      (0, 1), (1, -1), (1, 0), (1, 1)])
                    moves += self._castle_moves(r, c)
        return moves

    def get_all_legal_moves(self):
        """Legal moves = pseudo-legal moves that don't leave own king in check (Part 7)."""
        legal = []
        for move in self.get_pseudo_legal_moves():
            self.make_move(move)
            # opponent is now to move; check whether mover's king is attacked
            mover_white = not self.white_to_move
            if mover_white:
                if not self.square_attacked(*self.white_king_location, by_white=False):
                    legal.append(move)
            else:
                if not self.square_attacked(*self.black_king_location, by_white=True):
                    legal.append(move)
            self.undo_move()
        return legal

    # Backwards-compatible aliases used in the video series
    getValidMoves = get_all_legal_moves
    getPseudoLegalMoves = get_pseudo_legal_moves

    def _pawn_moves(self, r, c):
        moves = []
        white = self.board[r][c][0] == "w"
        step = -1 if white else 1
        start_row = 6 if white else 1
        promo_row = 0 if white else 7

        def add(er, ec, is_ep=False):
            if er == promo_row:
                for promo in ("Q", "R", "B", "N"):
                    moves.append(Move((r, c), (er, ec), self.board,
                                      is_enpassant=is_ep, promotion=promo))
            else:
                moves.append(Move((r, c), (er, ec), self.board, is_enpassant=is_ep))

        # Forward 1 (Part 4)
        if 0 <= r + step < 8 and self.board[r + step][c] == "--":
            add(r + step, c)
            # Forward 2 from starting rank (Part 4)
            if r == start_row and self.board[r + 2 * step][c] == "--":
                moves.append(Move((r, c), (r + 2 * step, c), self.board))

        # Captures + en passant (Parts 4, 8)
        enemy = "b" if white else "w"
        for dc in (-1, 1):
            er, ec = r + step, c + dc
            if not (0 <= er < 8 and 0 <= ec < 8):
                continue
            target = self.board[er][ec]
            if target != "--" and target[0] == enemy:
                add(er, ec)
            elif self.enpassant_possible == (er, ec):
                add(er, ec, is_ep=True)
        return moves

    def _jump_moves(self, r, c, offsets):
        moves = []
        ally = self.color()
        for dr, dc in offsets:
            er, ec = r + dr, c + dc
            if 0 <= er < 8 and 0 <= ec < 8 and self.board[er][ec][0] != ally:
                moves.append(Move((r, c), (er, ec), self.board))
        return moves

    def _slide_moves(self, r, c, directions):
        moves = []
        ally = self.color()
        enemy = "b" if ally == "w" else "w"
        for dr, dc in directions:
            for i in range(1, 8):
                er, ec = r + dr * i, c + dc * i
                if not (0 <= er < 8 and 0 <= ec < 8):
                    break
                sq = self.board[er][ec][0]
                if sq == ally:
                    break
                moves.append(Move((r, c), (er, ec), self.board))
                if sq == enemy:
                    break
        return moves

    def _castle_moves(self, r, c):
        """Castling (Part 9): rights intact, squares empty, king not in/through check."""
        moves = []
        white = self.board[r][c][0] == "w"
        if (white and (r, c) != (7, 4)) or (not white and (r, c) != (0, 4)):
            return moves
        base = 0 if white else 2  # index of king-side right
        enemy_white = not white
        if self.in_check:
            return moves
        # King side
        if (self.current_castling_right[base]
                and self.board[r][5] == self.board[r][6] == "--"
                and not self.square_attacked(r, 5, enemy_white)
                and not self.square_attacked(r, 6, enemy_white)):
            moves.append(Move((r, c), (r, 6), self.board, is_castle=True))
        # Queen side
        if (self.current_castling_right[base + 1]
                and self.board[r][3] == self.board[r][2] == self.board[r][1] == "--"
                and not self.square_attacked(r, 3, enemy_white)
                and not self.square_attacked(r, 2, enemy_white)):
            moves.append(Move((r, c), (r, 2), self.board, is_castle=True))
        return moves

    # ---------------------------------------------------------- check detection ---

    def in_check_now(self, white):
        r, c = self.white_king_location if white else self.black_king_location
        return self.square_attacked(r, c, by_white=not white)

    def square_attacked(self, r, c, by_white):
        """Part 7: is (r,c) attacked by the given colour?"""
        attacker = "w" if by_white else "b"

        # Pawns: a white pawn attacks from one row below the target.
        pawn_row = r + 1 if by_white else r - 1
        for dc in (-1, 1):
            cc = c + dc
            if 0 <= pawn_row < 8 and 0 <= cc < 8 and self.board[pawn_row][cc] == attacker + "p":
                return True

        # Knights
        for dr, dc in [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]:
            er, ec = r + dr, c + dc
            if 0 <= er < 8 and 0 <= ec < 8 and self.board[er][ec] == attacker + "N":
                return True

        # King
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == dc == 0:
                    continue
                er, ec = r + dr, c + dc
                if 0 <= er < 8 and 0 <= ec < 8 and self.board[er][ec] == attacker + "K":
                    return True

        # Sliding attackers (bishop/queen diagonals, rook/queen straights)
        for directions, kinds in (
                ([(-1, -1), (-1, 1), (1, -1), (1, 1)], ("B", "Q")),
                ([(-1, 0), (1, 0), (0, -1), (0, 1)], ("R", "Q"))):
            for dr, dc in directions:
                er, ec = r + dr, c + dc
                while 0 <= er < 8 and 0 <= ec < 8:
                    sq = self.board[er][ec]
                    if sq != "--":
                        if sq[0] == attacker and sq[1] in kinds:
                            return True
                        break
                    er += dr; ec += dc
        return False

    def update_game_status(self, legal_moves=None):
        """Part 6: recompute check / checkmate / stalemate for side to move."""
        if legal_moves is None:
            legal_moves = self.get_all_legal_moves()
        self.in_check = self.in_check_now(self.white_to_move)
        if not legal_moves:
            if self.in_check:
                self.checkmate = True
            else:
                self.stalemate = True
        else:
            self.checkmate = self.stalemate = False
        return legal_moves

    def game_over_message(self):
        if self.checkmate:
            winner = "Black" if self.white_to_move else "White"
            return f"Checkmate! {winner} wins."
        if self.stalemate:
            return "Stalemate — draw."
        return ""
