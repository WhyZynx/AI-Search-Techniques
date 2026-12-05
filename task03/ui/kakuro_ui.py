import os
import sys

import pygame

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from kakuro_model import KakuroModel
from solver.backtracking import solve


ASSIGNMENT_GRID = [
    ["#", "#", {"down": 44}, {"down": 16}, {"down": 9}, "#",
     {"down": 15}, {"down": 44}, "#"],
    ["#", {"right": 22}, ".", ".", ".",
     {"right": 3, "down": 11}, ".", ".", {"down": 14}],
    ["#", {"right": 28, "down": 17}, ".", ".", ".", ".", ".", ".", "."],
    [{"right": 14}, ".", ".", "#", {"right": 20, "down": 12},
     ".", ".", ".", "."],
    [{"right": 17}, ".", ".", {"right": 22, "down": 29},
     ".", ".", ".", ".", {"down": 7}],
    ["#", {"right": 28, "down": 12}, ".", ".", ".", ".",
     {"right": 12}, ".", "."],
    [{"right": 14}, ".", ".", ".", ".", {"down": 7},
     {"right": 6, "down": 12}, ".", "."],
    [{"right": 39}, ".", ".", ".", ".", ".", ".", ".", "#"],
    ["#", {"right": 16}, ".", ".", {"right": 8}, ".", ".", ".", "#"],
]

EXAMPLE_GRID = [
    ["#", "#", {"down": 21}, {"down": 14}, "#"],
    ["#", {"right": 12, "down": 14}, ".", ".", {"down": 11}],
    [{"right": 21}, ".", ".", ".", "."],
    [{"right": 11}, ".", ".", ".", "."],
    ["#", {"right": 16}, ".", ".", "#"],
]

BACKTRACKING_DEMO_GRID = [[{"right": 3}, ".", "."]]
PUZZLES = [
    ("Assignment 9x9", ASSIGNMENT_GRID),
    ("Example 5x5", EXAMPLE_GRID),
    ("Backtracking demo", BACKTRACKING_DEMO_GRID),
]

WINDOW_SIZE = (1080, 750)
BOARD_ORIGIN = (65, 145)
BOARD_MAX_SIZE = 540

BG = (255, 255, 255)
BLACK_CELL = (210, 210, 210)
WHITE_CELL = (255, 255, 255)
TEXT = (25, 25, 25)
MUTED = (90, 90, 90)
BORDER = (25, 25, 25)
BLUE = (60, 110, 180)
GREEN = (210, 235, 210)
YELLOW = (255, 245, 190)
RED = (245, 205, 205)


class KakuroApp:
    """PyGame interface and interaction state for the Kakuro CSP solver."""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption("Kakuro AI Solver")
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("segoeui", 24)
        self.small_font = pygame.font.SysFont("segoeui", 17)
        self.tiny_font = pygame.font.SysFont("segoeui", 13)
        self.number_font = pygame.font.SysFont("segoeui", 30, bold=True)
        self.title_font = pygame.font.SysFont("segoeui", 34, bold=True)

        self.buttons = {
            "Solve": pygame.Rect(680, 175, 150, 48),
            "Reset": pygame.Rect(845, 175, 150, 48),
            "Previous": pygame.Rect(680, 235, 150, 48),
            "Next": pygame.Rect(845, 235, 150, 48),
            "Domains": pygame.Rect(680, 290, 315, 30),
            "Puzzle": pygame.Rect(680, 325, 315, 30),
        }

        self.puzzle_index = 0
        self.show_domains = False
        self.solution = None
        self.trace = []
        self.current_step = -1
        self.selected_cell = (1, 2)
        self.status = "Ready to solve"
        self._load_puzzle(0)

    @property
    def puzzle_name(self):
        return PUZZLES[self.puzzle_index][0]

    def _load_puzzle(self, index):
        self.puzzle_index = index % len(PUZZLES)
        _, self.grid = PUZZLES[self.puzzle_index]
        self.model = KakuroModel(self.grid)
        self.rows = len(self.grid)
        self.cols = max(len(row) for row in self.grid)
        self.cell_size = min(90, BOARD_MAX_SIZE // max(self.rows, self.cols))
        self.board_width = self.cols * self.cell_size
        self.board_height = self.rows * self.cell_size
        self.selected_cell = (0, 1) if self.puzzle_index == 2 else (1, 2)
        self.solution = None
        self.trace = []
        self.current_step = -1
        self.status = f"{self.puzzle_name} ready"

    def _current_event(self):
        if 0 <= self.current_step < len(self.trace):
            return self.trace[self.current_step]
        return None

    def _current_domains(self):
        if self.current_step < 0 or not self.trace:
            return {var: sorted(values) for var, values in self.model.domains.items()}
        return self.trace[self.current_step]["domains"]

    def _draw_text(self, text, x, y, color=TEXT, font=None):
        image = (font or self.font).render(str(text), True, color)
        self.screen.blit(image, (x, y))

    def _draw_clue(self, rect, clue):
        x, y, size = rect.x, rect.y, rect.width
        pygame.draw.line(self.screen, BORDER, (x, y), (x + size, y + size), 2)
        clue_font = pygame.font.SysFont("segoeui", max(12, int(size * 0.25)), bold=True)

        if "right" in clue:
            label = clue_font.render(str(clue["right"]), True, TEXT)
            self.screen.blit(label, label.get_rect(center=(x + int(size * .74),
                                                            y + int(size * .25))))
        if "down" in clue:
            label = clue_font.render(str(clue["down"]), True, TEXT)
            self.screen.blit(label, label.get_rect(center=(x + int(size * .26),
                                                            y + int(size * .75))))

    def _draw_board(self):
        domains = self._current_domains()
        event = self._current_event()
        active_cell = event.get("cell") if event else None
        board_x, board_y = BOARD_ORIGIN
        shadow = pygame.Rect(board_x - 8, board_y - 4,
                             self.board_width + 16, self.board_height + 16)
        pygame.draw.rect(self.screen, (203, 214, 227), shadow.move(0, 5),
                         border_radius=12)
        pygame.draw.rect(self.screen, BLACK_CELL, shadow, border_radius=12)

        event_colors = {"propagation": GREEN, "try": YELLOW, "backtrack": RED}
        for row, cells in enumerate(self.grid):
            for col, cell in enumerate(cells):
                x = board_x + col * self.cell_size
                y = board_y + row * self.cell_size
                rect = pygame.Rect(x, y, self.cell_size, self.cell_size)
                color = WHITE_CELL if cell == "." else BLACK_CELL
                if cell == "." and (row, col) == active_cell:
                    color = event_colors.get(event["type"], WHITE_CELL)
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, BORDER, rect, 2)

                if isinstance(cell, dict):
                    self._draw_clue(rect, cell)
                elif cell == "#":
                    self._draw_clue(rect, {})
                elif cell == ".":
                    values = domains.get((row, col), [])
                    if len(values) == 1:
                        label = self.number_font.render(str(values[0]), True, TEXT)
                        self.screen.blit(label, label.get_rect(center=rect.center))
                    elif self.show_domains:
                        for value in values:
                            mini_row, mini_col = divmod(value - 1, 3)
                            center = (x + (mini_col + .5) * self.cell_size / 3,
                                      y + (mini_row + .5) * self.cell_size / 3)
                            label = self.tiny_font.render(str(value), True, MUTED)
                            self.screen.blit(label, label.get_rect(center=center))

                if cell == "." and (row, col) == self.selected_cell:
                    pygame.draw.rect(self.screen, BLUE, rect, 3)

    def _draw_button(self, label, rect):
        color = (39, 102, 205) if rect.collidepoint(pygame.mouse.get_pos()) else BLUE
        pygame.draw.rect(self.screen, color, rect, border_radius=9)
        text = self.small_font.render(label, True, WHITE_CELL)
        self.screen.blit(text, text.get_rect(center=rect.center))

    def _draw_sidebar(self):
        pygame.draw.rect(self.screen, WHITE_CELL, pygame.Rect(650, 140, 380, 500),
                         border_radius=16)
        self._draw_button("Solve", self.buttons["Solve"])
        self._draw_button("Reset", self.buttons["Reset"])
        self._draw_button("Previous", self.buttons["Previous"])
        self._draw_button("Next", self.buttons["Next"])
        self._draw_button("Domains: " + ("ON" if self.show_domains else "OFF"),
                          self.buttons["Domains"])
        self._draw_button(f"Puzzle: {self.puzzle_name}", self.buttons["Puzzle"])

        total = len(self.trace)
        progress = self.current_step + 1 if total else 0
        self._draw_text(f"Step: {progress} / {total}", 680, 365)
        pygame.draw.rect(self.screen, (222, 230, 239), (680, 405, 315, 12),
                         border_radius=6)
        if total and progress:
            pygame.draw.rect(self.screen, BLUE,
                             (680, 405, int(315 * progress / total), 12),
                             border_radius=6)

        event = self._current_event()
        if event:
            event_type = event["type"]
            event_colors = {"propagation": (29, 150, 91), "try": (175, 125, 0),
                            "backtrack": (210, 65, 65), "solution": (29, 150, 91)}
            self._draw_text(f"Event: {event_type.upper()}", 680, 445,
                            event_colors.get(event_type, TEXT), self.small_font)
            if "cell" in event:
                self._draw_text(f"Cell: {event['cell']}", 680, 480, MUTED,
                                self.small_font)
            if event_type == "propagation":
                self._draw_text(f"Removed: {event['removed']}", 680, 510,
                                MUTED, self.small_font)
        else:
            self._draw_text(self.status, 680, 445, MUTED, self.small_font)

        self._draw_text(f"Selected cell: {self.selected_cell}", 680, 550,
                        TEXT, self.small_font)
        values = self._current_domains().get(self.selected_cell, [])
        self._draw_text("Domain:", 680, 582, MUTED, self.small_font)
        self._draw_text(values, 680, 610, (29, 150, 91), self.small_font)

    def _solve(self):
        self.solution, self.trace = solve(self.model, return_trace=True)
        self.current_step = -1
        self.status = "Solution found" if self.solution is not None else "No solution"

    def _handle_click(self, position):
        if self.buttons["Domains"].collidepoint(position):
            self.show_domains = not self.show_domains
        elif self.buttons["Puzzle"].collidepoint(position):
            self._load_puzzle(self.puzzle_index + 1)
        elif self.buttons["Solve"].collidepoint(position):
            self._solve()
        elif self.buttons["Reset"].collidepoint(position):
            self.solution = None
            self.trace = []
            self.current_step = -1
            self.status = f"{self.puzzle_name} ready"
        elif self.buttons["Next"].collidepoint(position):
            self.current_step = min(self.current_step + 1, len(self.trace) - 1)
        elif self.buttons["Previous"].collidepoint(position):
            self.current_step = max(self.current_step - 1, -1)
        else:
            board_x, board_y = BOARD_ORIGIN
            for row, cells in enumerate(self.grid):
                for col, cell in enumerate(cells):
                    if cell != ".":
                        continue
                    rect = pygame.Rect(board_x + col * self.cell_size,
                                       board_y + row * self.cell_size,
                                       self.cell_size, self.cell_size)
                    if rect.collidepoint(position):
                        self.selected_cell = (row, col)
                        return

    def _handle_event(self, event):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_click(event.pos)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RIGHT:
                self.current_step = min(self.current_step + 1, len(self.trace) - 1)
            elif event.key == pygame.K_LEFT:
                self.current_step = max(self.current_step - 1, -1)
        return True

    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                running = self._handle_event(event) and running
            self.screen.fill(BG)
            self._draw_text("KAKURO AI SOLVER", 65, 35, TEXT, self.title_font)
            self._draw_text("Constraint Satisfaction Problem Visualizer",
                            67, 87, MUTED, self.small_font)
            self._draw_board()
            self._draw_sidebar()
            pygame.display.flip()
            self.clock.tick(60)
        pygame.quit()


if __name__ == "__main__":
    KakuroApp().run()
