"""
ChessMain.py — pygame UI (Parts 1, 2, 10) + threaded AI (Part 16).

Run:  python ChessMain.py
Controls:
  Click a piece, then click a destination square to move.
  Z / Backspace : undo move
  R             : reset game
  F             : flip board
Modes (buttons on the right panel): 2 Players | vs Random (11) |
  vs Greedy (12) | vs AI depth 1-4 (negamax + alpha-beta, Part 14).
Piece images: put PNGs named wp.png, wN.png, ... in images/ and they are
used automatically; otherwise Unicode chess glyphs are drawn.
"""

import os
import threading

import pygame

import Chess
import SmartMoveFinder

WIDTH = HEIGHT = 512
DIMENSION = 8
SQ_SIZE = HEIGHT // DIMENSION
MAX_FPS = 60
IMAGES = {}
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_images():
    """Part 1: load piece images if present (else fall back to glyphs)."""
    for color in ("w", "b"):
        for kind in ("p", "N", "B", "R", "Q", "K"):
            name = f"{color}{kind}.png"
            path = os.path.join(BASE_DIR, "images", name)
            if os.path.exists(path):
                img = pygame.image.load(path)
                IMAGES[color + kind] = pygame.transform.smoothscale(img, (SQ_SIZE, SQ_SIZE))


def draw_glyph(screen, piece, rect):
    font = pygame.font.SysFont("segoeuisymbol, dejavusans, arial", SQ_SIZE - 6)
    glyphs = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "p": "♟"}
    surf = font.render(glyphs[piece[1]], True,
                       (255, 255, 255) if piece[0] == "w" else (20, 20, 20))
    r = surf.get_rect(center=rect.center)
    # dark outline so white pieces stay visible on light squares
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        outline = font.render(glyphs[piece[1]], True, (30, 30, 30))
        screen.blit(outline, (r.x + dx, r.y + dy))
    screen.blit(surf, r)


class ChessGame:
    def __init__(self):
        self.gs = Chess.GameState()
        self.valid_moves = self.gs.get_all_legal_moves()
        self.gs.update_game_status(self.valid_moves)
        self.move_made = False
        self.selected_square = None      # (row, col)
        self.player_clicks = []
        self.game_over = False
        self.player_one = True           # human plays white
        self.player_two = True           # True = human plays black (2-player)
        self.flipped = False
        self.move_animation = None       # (move, start_px, end_px)
        self.sound_tick = None

    # ------------------------------------------------------------ helpers ---

    def display_row(self, r):
        return 7 - r if self.flipped else r

    def display_col(self, c):
        return 7 - c if self.flipped else c

    def screen_to_board(self, mx, my):
        dc, dr = mx // SQ_SIZE, my // SQ_SIZE
        if not (0 <= dr < 8 and 0 <= dc < 8):
            return None
        r = 7 - dr if self.flipped else dr
        c = 7 - dc if self.flipped else dc
        return r, c

    def square_px(self, r, c):
        return (self.display_col(c) * SQ_SIZE + SQ_SIZE // 2,
                self.display_row(r) * SQ_SIZE + SQ_SIZE // 2)

    def set_mode(self, mode, depth=3):
        self.player_one = True
        self.player_two = (mode == "2p")
        self.ai_mode = mode
        self.ai_depth = depth
        self.game_over = False

    ai_mode = "ai"
    ai_depth = 3

    # ------------------------------------------------------------ input ---

    def handle_click(self, mx, my):
        if self.game_over or self.move_animation:
            return
        sq = self.screen_to_board(mx, my)
        if sq is None:
            return
        if self.selected_square is None:
            piece = self.gs.board[sq[0]][sq[1]]
            if piece != "--" and piece[0] == self.gs.color():
                self.selected_square = sq
                self.player_clicks = [sq]
        else:
            self.player_clicks.append(sq)
            self.selected_square = None
            self._try_move(self.player_clicks[0], self.player_clicks[1])
            self.player_clicks = []

    def _try_move(self, start, end):
        human_turn = (self.gs.white_to_move and self.player_one) or \
                     (not self.gs.white_to_move and self.player_two)
        if not human_turn:
            return
        for move in self.valid_moves:
            if (move.start_row, move.start_col) == start and \
               (move.end_row, move.end_col) == end:
                # Prefer queen promotion in the UI; exact promo chosen if unique
                if move.promotion and move.promotion != "Q":
                    continue
                if move.promotion and any(
                        m.start_row == start[0] and m.start_col == start[1] and
                        m.end_row == end[0] and m.end_col == end[1] and
                        m.promotion == "N" for m in self.valid_moves):
                    # keep simple: UI always promotes to queen
                    pass
                self.animate(move)
                self.gs.make_move(move)
                self.after_move()
                return

    def after_move(self):
        self.valid_moves = self.gs.get_all_legal_moves()
        self.gs.update_game_status(self.valid_moves)
        self.move_made = True
        if not self.valid_moves:
            self.game_over = True

    def undo(self):
        self.move_animation = None  # cancel any in-progress slide, then undo
        # Undo twice when playing vs AI so it is human's turn again (Part 3/16)
        n = 1 if self.player_two else 2
        for _ in range(n):
            if self.gs.move_log:
                self.gs.undo_move()
        self.gs.update_game_status()
        self.valid_moves = self.gs.get_all_legal_moves()
        self.game_over = False
        self.selected_square = None
        self.player_clicks = []

    def reset(self):
        self.gs.reset()
        self.valid_moves = self.gs.get_all_legal_moves()
        self.gs.update_game_status(self.valid_moves)
        self.game_over = False
        self.move_made = False
        self.selected_square = None
        self.player_clicks = []
        self.move_animation = None

    # ------------------------------------------------------------ animation ---

    def animate(self, move):
        """Part 10: slide the moved piece from start to end square."""
        self.move_animation = {
            "move": move,
            "start": self.square_px(move.start_row, move.start_col),
            "end": self.square_px(move.end_row, move.end_col),
            "t": 0.0,
        }

    def update_animation(self, dt):
        if not self.move_animation:
            return
        self.move_animation["t"] += dt * 6.0
        if self.move_animation["t"] >= 1.0:
            self.move_animation = None

    # ------------------------------------------------------------ AI (Part 16) ---

    def ai_turn(self):
        """Runs in a worker thread so the UI stays responsive (Part 16).

        The AI searches a COPY of the game state. Searching the live state
        would make/undo moves on the exact board being drawn every frame,
        so the screen would flicker through the search tree before the
        real move appears.
        """
        if self.game_over:
            return None
        gs = self.gs.copy()
        if self.ai_mode == "random":
            return SmartMoveFinder.find_random_move(gs.get_all_legal_moves())
        if self.ai_mode == "greedy":
            return SmartMoveFinder.find_greedy_move(gs)
        return SmartMoveFinder.find_negamax_move(gs, self.ai_depth)


def draw_board(screen, gs, game):
    colors = [(238, 238, 210), (118, 150, 86)]
    for dr in range(8):
        for dc in range(8):
            r = 7 - dr if game.flipped else dr
            c = 7 - dc if game.flipped else dc
            rect = pygame.Rect(dc * SQ_SIZE, dr * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            pygame.draw.rect(screen, colors[(r + c) % 2], rect)

            # Selected square + legal destinations (Part 10 highlighting)
            if game.selected_square == (r, c):
                pygame.draw.rect(screen, (246, 246, 105), rect, 3)
            if game.selected_square:
                sr, sc = game.selected_square
                for m in game.valid_moves:
                    if (m.start_row, m.start_col) == (sr, sc) and \
                       (m.end_row, m.end_col) == (r, c):
                        cx, cy = rect.centerx, rect.centerx and rect.centery
                        pygame.draw.circle(screen, (0, 0, 0, 90),
                                           (rect.centerx, rect.centery), 10)

            # Last-move highlight
            if gs.move_log:
                last = gs.move_log[-1]
                if (r, c) in ((last.start_row, last.start_col), (last.end_row, last.end_col)):
                    pygame.draw.rect(screen, (205, 210, 106), rect, 4)

            # Check highlight (Part 6/10)
            if gs.in_check:
                king = gs.white_king_location if gs.white_to_move else gs.black_king_location
                if (r, c) == king:
                    pygame.draw.rect(screen, (255, 70, 60), rect, 5)

            piece = gs.board[r][c]
            if piece != "--":
                # Skip the piece being animated; it is drawn sliding below
                anim = game.move_animation
                if anim and piece == anim["move"].piece_moved and \
                        (r, c) == (anim["move"].start_row, anim["move"].start_col):
                    continue
                draw_piece(screen, piece, rect)


def draw_piece(screen, piece, rect):
    if piece in IMAGES:
        screen.blit(IMAGES[piece], rect)
    else:
        draw_glyph(screen, piece, rect)


def draw_animated_piece(screen, game):
    anim = game.move_animation
    if not anim:
        return
    t = min(anim["t"], 1.0)
    x = anim["start"][0] + (anim["end"][0] - anim["start"][0]) * t
    y = anim["start"][1] + (anim["end"][1] - anim["start"][1]) * t
    piece = anim["move"].promotion and (anim["move"].piece_moved[0] + anim["move"].promotion) \
        or anim["move"].piece_moved
    rect = pygame.Rect(int(x - SQ_SIZE // 2), int(y - SQ_SIZE // 2), SQ_SIZE, SQ_SIZE)
    draw_piece(screen, piece, rect)


def main():
    pygame.init()
    panel_w = 260
    screen = pygame.display.set_mode((WIDTH + panel_w, HEIGHT))
    pygame.display.set_caption("ChessEngine — Python Chess + AI")
    clock = pygame.time.Clock()
    load_images()
    game = ChessGame()
    game.set_mode("ai", depth=3)

    font = pygame.font.SysFont("arial", 18)
    buttons = [
        ("2 Players", "2p"), ("vs Random AI", "random"),
        ("vs Greedy AI", "greedy"), ("vs Smart AI (depth 3)", "ai"),
    ]
    ai_result = {}

    running = True
    while running:
        dt = clock.tick(MAX_FPS) / 1000.0
        game.update_animation(dt)

        # --- AI move (Part 16: worker thread, UI never freezes) ---
        human_turn = (game.gs.white_to_move and game.player_one) or \
                     (not game.gs.white_to_move and game.player_two)
        if not human_turn and not game.game_over and not game.move_animation:
            if "thread" not in ai_result:
                def worker():
                    ai_result["move"] = game.ai_turn()
                    ai_result["done"] = True
                t = threading.Thread(target=worker, daemon=True)
                ai_result["thread"] = t
                t.start()
            elif ai_result.get("done"):
                move = ai_result.pop("move", None)
                ai_result.pop("done", None); ai_result.pop("thread", None)
                if move:
                    # Re-find it on the live board (the AI move was computed
                    # on a copy) and only then animate + apply the real move.
                    live = next((m for m in game.valid_moves if m == move), move)
                    game.animate(live)
                    game.gs.make_move(live)
                    game.after_move()

        # --- events ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if mx < WIDTH:
                    game.handle_click(mx, my)
                else:  # panel buttons
                    y = 70
                    for label, mode in buttons:
                        if pygame.Rect(WIDTH + 10, y, panel_w - 20, 34).collidepoint(mx, my):
                            game.reset(); game.set_mode(mode); ai_result.clear()
                        y += 42
                    for depth in (1, 2, 3, 4):
                        if pygame.Rect(WIDTH + 10 + (depth - 1) * 46, y + 6, 40, 30).collidepoint(mx, my):
                            game.reset(); game.set_mode("ai", depth=depth); ai_result.clear()
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_z, pygame.K_BACKSPACE):
                    game.undo(); ai_result.clear()
                elif event.key == pygame.K_r:
                    game.reset(); ai_result.clear()
                elif event.key == pygame.K_f:
                    game.flipped = not game.flipped

        # --- drawing ---
        screen.fill((40, 40, 44))
        draw_board(screen, game.gs, game)
        draw_animated_piece(screen, game)

        # Side panel: status, buttons, move log (Parts 10, 15)
        px = WIDTH + 10
        title = font.render("ChessEngine", True, (255, 255, 255))
        screen.blit(title, (px, 12))
        status = game.gs.game_over_message() or (
            "White to move" if game.gs.white_to_move else "Black to move")
        if game.gs.in_check and not game.game_over:
            status += " — check!"
        screen.blit(font.render(status, True, (220, 220, 220)), (px, 38))

        y = 70
        for label, mode in buttons:
            active = game.ai_mode == mode
            rect = pygame.Rect(px, y, panel_w - 20, 34)
            pygame.draw.rect(screen, (90, 140, 90) if active else (70, 70, 78), rect, border_radius=6)
            screen.blit(font.render(label, True, (255, 255, 255)), (px + 8, y + 7))
            y += 42
        screen.blit(font.render("AI depth:", True, (200, 200, 200)), (px, y + 2))
        for depth in (1, 2, 3, 4):
            rect = pygame.Rect(px + (depth - 1) * 46, y + 28, 40, 30)
            active = game.ai_mode == "ai" and game.ai_depth == depth
            pygame.draw.rect(screen, (90, 140, 90) if active else (70, 70, 78), rect, border_radius=6)
            screen.blit(font.render(str(depth), True, (255, 255, 255)), (rect.x + 14, rect.y + 5))

        # Move log (Part 15)
        log_y = y + 70
        screen.blit(font.render("Move log (Z=undo R=reset F=flip)", True, (200, 200, 200)), (px, log_y))
        notations = [m.get_chess_notation() for m in game.gs.move_log]
        small = pygame.font.SysFont("arial", 15)
        for i in range(0, len(notations), 2):
            pair = notations[i] + ("  " if i + 1 >= len(notations) else "  " + notations[i + 1])
            screen.blit(small.render(f"{i//2+1}. {pair}", True, (230, 230, 230)), (px, log_y + 26 + (i // 2) * 20))

        if game.game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 110))
            screen.blit(overlay, (0, 0))
            msg = font.render(game.gs.game_over_message(), True, (255, 255, 255))
            screen.blit(msg, msg.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
