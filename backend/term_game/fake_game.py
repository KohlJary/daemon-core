"""A tiny NetHack-shaped game for tests: run in a pty, it draws an 80x24 screen.

The troll (T) is in the game from the start, 8 squares east of you, but it's drawn
only within 5 squares: a test checks that nothing out of view reaches a Situation.
Keys: l = step east, h = west, s = the troll hits you (3 HP), q = quit.
"""
import sys
import termios
import tty

W, H = 80, 24


def draw(x, hp, msg, troll_x):
    out = ["\x1b[2J\x1b[H"]
    rows = [" " * W for _ in range(H)]
    rows[0] = msg.ljust(W)
    rows[5] = (" " * 2 + "-" * 40).ljust(W)
    row = list((" " * 2 + "|" + "." * 38 + "|").ljust(W))
    if abs(troll_x - x) <= 5:
        row[troll_x] = "T"
    row[x] = "@"
    rows[6] = "".join(row)
    rows[7] = (" " * 2 + "-" * 40).ljust(W)
    rows[22] = "Fakeplayer the Tester    St:16 Dx:12 Co:14 In:9 Wi:10 Ch:8 Neutral".ljust(W)
    status = f"Dlvl:1 $:0 HP:{hp}(20) Pw:4(4) AC:6 Xp:1/0 T:1"
    if hp <= 10:
        status += " Hungry"
    rows[23] = status.ljust(W)
    for i, r in enumerate(rows):
        out.append(f"\x1b[{i + 1};1H{r}")
    out.append(f"\x1b[7;{x + 1}H")  # cursor on @
    sys.stdout.write("".join(out))
    sys.stdout.flush()


def main():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setraw(fd)
    x, hp, troll_x, msg = 6, 20, 14, "Welcome to the fake dungeon."
    try:
        draw(x, hp, msg, troll_x)
        while True:
            k = sys.stdin.read(1)
            msg = ""
            if k == "l" and x + 1 < troll_x:
                x += 1
            elif k == "h" and x > 3:
                x -= 1
            elif k == "s":
                hp -= 3
                msg = "The troll hits!"
            elif k == "q":
                sys.stdout.write("\x1b[2J\x1b[HGoodbye Fakeplayer...\r\n")
                sys.stdout.flush()
                return
            draw(x, hp, msg, troll_x)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


if __name__ == "__main__":
    main()
