#!/usr/bin/env python3
"""Pomodoro timer with large ASCII art display."""

import curses
import time

# ── Constants ─────────────────────────────────────────────────────────────────
WORK_DURATION        = 25 * 60
SHORT_BREAK_DURATION =  5 * 60
LONG_BREAK_DURATION  = 15 * 60
LONG_BREAK_INTERVAL  =  4          # work sessions between long breaks

CP_WORK        = 1   # red
CP_SHORT_BREAK = 2   # green
CP_LONG_BREAK  = 3   # cyan
CP_PROGRESS    = 4   # yellow
CP_UI          = 5   # white

# Block-character digits — 5 rows × 4 columns per glyph
DIGITS = {
    '0': ['▄██▄', '█  █', '█  █', '█  █', '▀██▀'],
    '1': [' ██ ', ' ██ ', ' ██ ', ' ██ ', ' ██ '],
    '2': ['▄██▄', '   █', '▄██▀', '█   ', '▀███'],
    '3': ['▄██▄', '   █', '▄██▄', '   █', '▀██▀'],
    '4': ['█  █', '█  █', '████', '   █', '   █'],
    '5': ['▄███', '█   ', '▀██▄', '   █', '▀██▀'],
    '6': ['▄██▄', '█   ', '███▄', '█  █', '▀██▀'],
    '7': ['▄███', '   █', '   █', '   █', '   █'],
    '8': ['▄██▄', '█  █', '▄██▄', '█  █', '▀██▀'],
    '9': ['▄██▄', '█  █', '▀███', '   █', '▀██▀'],
    ':': ['    ', ' ▄▄ ', '    ', ' ▄▄ ', '    '],
}
CHAR_W   = 4   # glyph width in columns
CHAR_H   = 5   # glyph height in rows
CHAR_GAP = 1   # gap between glyphs


# ── Timer state ───────────────────────────────────────────────────────────────
class PomodoroTimer:
    DURATIONS = {
        'work':        WORK_DURATION,
        'short_break': SHORT_BREAK_DURATION,
        'long_break':  LONG_BREAK_DURATION,
    }
    LABELS = {
        'work':        '[ 作業中 ]',
        'short_break': '[ 小休憩 ]',
        'long_break':  '[ 長休憩 ]',
    }
    COLORS = {
        'work':        CP_WORK,
        'short_break': CP_SHORT_BREAK,
        'long_break':  CP_LONG_BREAK,
    }

    def __init__(self):
        self.mode      = 'work'
        self.pomodoros = 0
        self.running   = False
        self._last     = None
        self.remaining = float(WORK_DURATION)

    @property
    def total(self) -> float:
        return float(self.DURATIONS[self.mode])

    @property
    def progress(self) -> float:
        """0.0 = just started, 1.0 = finished."""
        return 1.0 - self.remaining / self.total

    def toggle(self):
        self.running = not self.running
        self._last   = time.time() if self.running else None

    def reset(self):
        self.remaining = self.total
        self.running   = False
        self._last     = None

    def tick(self) -> bool:
        """Decrement timer by elapsed wall-clock time.
        Returns True exactly once when the session reaches zero."""
        if not self.running:
            return False
        now            = time.time()
        elapsed        = now - self._last
        self._last     = now
        self.remaining = max(0.0, self.remaining - elapsed)
        if self.remaining == 0.0:
            self.running = False
            return True
        return False

    def advance(self):
        """Move to the next session.
        Increments the pomodoro counter when leaving a work session."""
        if self.mode == 'work':
            self.pomodoros += 1
            self.mode = (
                'long_break'
                if self.pomodoros % LONG_BREAK_INTERVAL == 0
                else 'short_break'
            )
        else:
            self.mode = 'work'
        self.remaining = self.total
        self.running   = False
        self._last     = None


# ── Drawing helpers ───────────────────────────────────────────────────────────
def _addstr(win, y: int, x: int, text: str, attr: int = 0):
    """curses.addstr that silently ignores out-of-bounds errors."""
    try:
        h, w = win.getmaxyx()
        if 0 <= y < h and 0 <= x < w:
            win.addstr(y, x, text[: w - x], attr)
    except curses.error:
        pass


def draw_clock(win, y: int, x: int, time_str: str, attr: int):
    cx = x
    for ch in time_str:
        rows = DIGITS.get(ch, ['   '] * CHAR_H)
        for row_i, row_s in enumerate(rows):
            _addstr(win, y + row_i, cx, row_s, attr)
        cx += CHAR_W + CHAR_GAP


def draw_bar(win, y: int, x: int, width: int, progress: float, attr: int):
    filled = round(width * progress)
    bar    = '█' * filled + '░' * (width - filled)
    _addstr(win, y, x, f'[{bar}]', attr)


# ── Render ────────────────────────────────────────────────────────────────────
def render(win, timer: PomodoroTimer):
    win.erase()
    h, w = win.getmaxyx()

    cp        = timer.COLORS[timer.mode]
    mode_attr = curses.color_pair(cp) | curses.A_BOLD
    ui_attr   = curses.color_pair(CP_UI)
    prog_attr = curses.color_pair(CP_PROGRESS) | curses.A_BOLD

    # ── Title ─────────────────────────────────────────────────────────────
    title = 'ポモドーロタイマー'
    _addstr(win, 1, (w - len(title)) // 2, title, ui_attr | curses.A_BOLD)

    # ── Mode label ────────────────────────────────────────────────────────
    label = timer.LABELS[timer.mode]
    _addstr(win, 3, max(0, (w - len(label)) // 2), label, mode_attr)

    # ── Clock art ─────────────────────────────────────────────────────────
    mins = int(timer.remaining) // 60
    secs = int(timer.remaining) % 60
    ts   = f'{mins:02d}:{secs:02d}'
    # terminal width of rendered art: n*(CHAR_W+CHAR_GAP) - CHAR_GAP
    art_w = len(ts) * (CHAR_W + CHAR_GAP) - CHAR_GAP
    art_x = max(0, (w - art_w) // 2)
    art_y = 5
    draw_clock(win, art_y, art_x, ts, mode_attr)

    # ── Progress bar ──────────────────────────────────────────────────────
    bar_w = min(50, w - 4)
    bar_x = max(0, (w - bar_w - 2) // 2)
    draw_bar(win, art_y + 6, bar_x, bar_w, timer.progress, prog_attr)

    # ── Tomato counter ────────────────────────────────────────────────────
    n        = timer.pomodoros
    tomatoes = '🍅' * n
    prefix   = '完了: '
    body     = tomatoes if n > 0 else 'まだなし'
    suffix   = f' ({n})' if n > 0 else ''
    line     = prefix + body + suffix
    # Each 🍅 occupies 2 terminal columns; adjust centering accordingly
    term_w   = len(prefix) + (2 * n if n > 0 else len('まだなし')) + len(suffix)
    _addstr(win, art_y + 8, max(0, (w - term_w) // 2),
            line, curses.color_pair(CP_WORK) | curses.A_BOLD)

    # ── Status ────────────────────────────────────────────────────────────
    if timer.running:
        status = '> 実行中'
    elif timer.remaining < timer.total:
        status = '|| 一時停止中'
    else:
        status = '-- 待機中  (スペースで開始)'
    _addstr(win, art_y + 10, max(0, (w - len(status)) // 2), status, ui_attr)

    # ── Next session hint ─────────────────────────────────────────────────
    if timer.mode == 'work':
        remaining_in_cycle = LONG_BREAK_INTERVAL - timer.pomodoros % LONG_BREAK_INTERVAL
        if remaining_in_cycle == 1:
            next_hint = '次: このセッション後に長休憩！'
        else:
            next_hint = f'次: 小休憩  (長休憩まであと {remaining_in_cycle - 1} セッション)'
    else:
        next_hint = '次: 作業'
    _addstr(win, art_y + 11, max(0, (w - len(next_hint)) // 2), next_hint, ui_attr)

    # ── Controls ──────────────────────────────────────────────────────────
    hints = '[スペース] 開始/停止   [s] スキップ   [r] リセット   [q] 終了'
    _addstr(win, h - 2, max(0, (w - len(hints)) // 2), hints, ui_attr)

    win.refresh()


# ── Entry point ───────────────────────────────────────────────────────────────
def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)         # 100 ms poll interval

    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(CP_WORK,        curses.COLOR_RED,    -1)
    curses.init_pair(CP_SHORT_BREAK, curses.COLOR_GREEN,  -1)
    curses.init_pair(CP_LONG_BREAK,  curses.COLOR_CYAN,   -1)
    curses.init_pair(CP_PROGRESS,    curses.COLOR_YELLOW, -1)
    curses.init_pair(CP_UI,          curses.COLOR_WHITE,  -1)

    timer = PomodoroTimer()

    while True:
        key = stdscr.getch()
        if   key in (ord('q'), ord('Q')):
            break
        elif key == ord(' '):
            timer.toggle()
        elif key in (ord('s'), ord('S')):
            timer.advance()
        elif key in (ord('r'), ord('R')):
            timer.reset()

        if timer.tick():
            render(stdscr, timer)   # show 00:00 briefly
            curses.beep()
            curses.napms(600)       # wait 600 ms so user sees the finished state
            timer.advance()

        render(stdscr, timer)


if __name__ == '__main__':
    curses.wrapper(main)
