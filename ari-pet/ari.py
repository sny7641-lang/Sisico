"""아리: 화면 아래쪽을 걸어 다니는 작은 주황색 데스크톱 펫.

- 다른 창들 위에서 작업표시줄 바로 위를 따라 걸어 다녀요.
- 마우스가 가까이 오면 멈춰서 마우스를 쳐다봐요.
- 왼쪽 클릭: 폴짝 뛰면서 응원 한마디.
- 오른쪽 클릭: '응원해 줘', '웃긴 말 해 줘', '안부 물어봐' 메뉴.
- 작업표시줄 트레이 아이콘: 숨기기/보이기, 종료.
"""
import math
import queue
import random
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont

from lines import CHECK_IN, CHEER, FUNNY

IS_WIN = sys.platform == "win32"
KEY = "#fe01fe"          # 이 색은 투명하게 처리돼요 (아리 몸에는 쓰지 않는 색)
ORANGE = "#ff8a2a"
ORANGE_DARK = "#e86a12"
ORANGE_LIGHT = "#ffb878"
INK = "#2b1a10"
CHEEK = "#ff6f6f"
FPS_MS = 33

if IS_WIN:
    try:  # 화면 배율이 높아도 흐릿하지 않게
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def work_area(root):
    """작업표시줄을 뺀 화면 영역 (왼쪽, 위, 오른쪽, 아래)."""
    if IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
            return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


class Bubble:
    """아리 머리 위에 뜨는 말풍선."""

    def __init__(self, root, scale):
        self.s = scale
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=KEY)
        if IS_WIN:
            self.win.attributes("-transparentcolor", KEY)
        self.cv = tk.Canvas(self.win, bg=KEY, highlightthickness=0, bd=0)
        self.cv.pack()
        self.font = tkfont.Font(family="Malgun Gothic" if IS_WIN else "Noto Sans CJK KR",
                                size=11)
        self.win.withdraw()
        self.visible = False
        self.size = (0, 0)
        self.hide_job = None
        self.cv.bind("<Button-1>", lambda e: self.hide())

    def show(self, text, seconds=None):
        s = self.s
        pad, tail = int(12 * s), int(12 * s)
        wrap = int(230 * s)
        self.cv.delete("all")
        tid = self.cv.create_text(0, 0, text=text, font=self.font, fill=INK,
                                  width=wrap, anchor="nw")
        x0, y0, x1, y1 = self.cv.bbox(tid)
        tw, th = x1 - x0, y1 - y0
        w, h = tw + pad * 2, th + pad * 2
        self.cv.config(width=w + 2, height=h + tail + 2)
        self._round_rect(1, 1, w, h, int(14 * s), fill="white", outline=ORANGE_DARK,
                         width=max(2, int(2 * s)))
        cx = w // 2
        self.cv.create_polygon(cx - 9 * s, h - 2, cx + 9 * s, h - 2, cx, h + tail - 1,
                               fill="white", outline=ORANGE_DARK, width=max(2, int(2 * s)))
        self.cv.create_line(cx - 8 * s, h - 1, cx + 8 * s, h - 1, fill="white",
                            width=max(3, int(3 * s)))
        self.cv.coords(tid, pad + 1, pad + 1)
        self.cv.tag_raise(tid)
        self.size = (w + 2, h + tail + 2)
        self.visible = True
        self.win.deiconify()
        self.win.lift()
        if self.hide_job:
            self.win.after_cancel(self.hide_job)
        seconds = seconds or min(8, 2.5 + len(text) * 0.09)
        self.hide_job = self.win.after(int(seconds * 1000), self.hide)

    def _round_rect(self, x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
               x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return self.cv.create_polygon(pts, smooth=True, **kw)

    def follow(self, pet_cx, pet_top, left, right):
        if not self.visible:
            return
        w, h = self.size
        x = int(min(max(pet_cx - w / 2, left + 4), right - w - 4))
        y = int(pet_top - h + 8 * self.s)
        self.win.geometry(f"+{x}+{y}")

    def hide(self):
        if self.hide_job:  # 예전 말풍선의 닫기 예약이 새 말풍선을 닫지 않게
            try:
                self.win.after_cancel(self.hide_job)
            except Exception:
                pass
        self.visible = False
        self.hide_job = None
        self.win.withdraw()


class Ari:
    W, H = 110, 104   # 기준 크기 (화면 배율에 맞춰 커져요)

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("아리")
        self.s = max(1.0, self.root.winfo_fpixels("1i") / 96)
        self.w, self.h = int(self.W * self.s), int(self.H * self.s)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=KEY)
        if IS_WIN:
            self.root.attributes("-transparentcolor", KEY)
        self.cv = tk.Canvas(self.root, width=self.w, height=self.h, bg=KEY,
                            highlightthickness=0, bd=0)
        self.cv.pack()
        self.bubble = Bubble(self.root, self.s)

        self.left, self.top, self.right, self.bottom = work_area(self.root)
        self.x = random.uniform(self.left, self.right - self.w)
        self.dir = random.choice([-1, 1])
        self.mode = "walk"            # walk / idle
        self.mode_until = 0
        self.t = 0                    # 프레임 수
        self.step = 0.0               # 걸음 박자
        self.jump_y, self.jump_v = 0.0, 0.0
        self.squash = 0.0             # 착지할 때 찌그러짐
        self.look = (0.0, 0.0)        # 눈동자 방향
        self.blink_until = 0
        self.next_blink = 60
        self.talk_until = 0
        self.hidden = False
        self.last_line = None

        self.menu = tk.Menu(self.root, tearoff=0, font=("Malgun Gothic", 10) if IS_WIN else None)
        self.menu.add_command(label="응원해 줘", command=lambda: self.say(CHEER, jump=True))
        self.menu.add_command(label="웃긴 말 해 줘", command=lambda: self.say(FUNNY))
        self.menu.add_command(label="안부 물어봐", command=lambda: self.say(CHECK_IN))

        self.cv.bind("<ButtonRelease-1>", lambda e: self.say(CHEER, jump=True))
        self.cv.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", self.open_menu)

        self.cmds = queue.Queue()
        self.tray = None
        self.start_tray()

        self.root.after(FPS_MS, self.tick)
        self.root.after(100, self.poll_cmds)
        self.root.after(3000, self.keep_on_top)
        self.root.after(900, lambda: self.say(["안녕! 나는 아리야. 눌러 보면 응원해 줄게!"]))

    # ---------- 말하기 ----------
    def say(self, pool, jump=False):
        if self.hidden:
            return
        choices = [p for p in pool if p != self.last_line] or pool
        line = random.choice(choices)
        self.last_line = line
        if jump and self.jump_y == 0:
            self.jump_v = -9.5 * self.s
        self.talk_until = self.t + int(min(8, 2.5 + len(line) * 0.09) * 1000 / FPS_MS)
        self.bubble.show(line)

    def open_menu(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    # ---------- 움직임 ----------
    def tick(self):
        self.t += 1
        s = self.s
        px, py = self.root.winfo_pointerxy()
        base_y = self.bottom - self.h
        cx = self.x + self.w / 2
        cy = base_y + self.jump_y + self.h * 0.55
        dx, dy = px - cx, py - cy
        dist = math.hypot(dx, dy)
        near = dist < 220 * s and not self.hidden
        talking = self.t < self.talk_until

        # 눈동자: 가까운 마우스 > 걷는 방향 > 정면
        if near:
            tx, ty = dx / max(dist, 1), dy / max(dist, 1)
            self.dir = 1 if dx > 0 else -1
        elif self.mode == "walk" and not talking:
            tx, ty = 0.6 * self.dir, 0.1
        else:
            tx, ty = 0.0, 0.15
        lx, ly = self.look
        self.look = (lx + (tx - lx) * 0.25, ly + (ty - ly) * 0.25)

        # 걷기 / 쉬기
        if self.t >= self.mode_until:
            if self.mode == "walk" and random.random() < 0.35:
                self.mode, secs = "idle", random.uniform(1.5, 4)
            else:
                self.mode, secs = "walk", random.uniform(3, 9)
                if random.random() < 0.3:
                    self.dir *= -1
            self.mode_until = self.t + int(secs * 1000 / FPS_MS)
        walking = self.mode == "walk" and not near and not talking and self.jump_y == 0
        if walking:
            self.x += 1.3 * s * self.dir
            self.step += 0.22
            if self.x <= self.left:
                self.x, self.dir = self.left, 1
            elif self.x >= self.right - self.w:
                self.x, self.dir = self.right - self.w, -1

        # 점프
        if self.jump_v or self.jump_y:
            self.jump_v += 0.65 * s
            self.jump_y += self.jump_v
            if self.jump_y >= 0:
                self.jump_y, self.jump_v = 0.0, 0.0
                self.squash = 1.0
        self.squash *= 0.82

        # 눈 깜빡임
        if self.t >= self.next_blink:
            self.blink_until = self.t + 4
            self.next_blink = self.t + random.randint(70, 200)

        self.draw(walking, talking)
        y = int(base_y + self.jump_y)
        self.root.geometry(f"{self.w}x{self.h}+{int(self.x)}+{y}")
        self.bubble.follow(self.x + self.w / 2, y + 6 * s, self.left, self.right)
        self.root.after(FPS_MS, self.tick)

    def draw(self, walking, talking):
        s, c = self.s, self.cv
        c.delete("all")
        cx = self.w / 2
        ground = self.h - 6 * s
        bob = abs(math.sin(self.step)) * 3 * s if walking else math.sin(self.t / 18) * 1.2 * s
        stretch = -self.jump_v / (9.5 * s) * 0.12 if self.jump_y else 0
        sq = self.squash * 0.18
        rx = 34 * s * (1 + sq - stretch * 0.6)
        ry = 29 * s * (1 - sq + stretch)
        bottom = ground - 5 * s
        cy = bottom - ry - bob * 0.3

        # 그림자 (공중에 뜨면 작아져요)
        if self.jump_y == 0:
            c.create_oval(cx - 30 * s, ground - 3 * s, cx + 30 * s, ground + 3 * s,
                          fill="#c9b8a8", outline="")

        # 발
        lift = math.sin(self.step) * 3 * s if walking else 0
        for side, ph in ((-1, lift), (1, -lift)):
            fx = cx + side * 15 * s
            fy = ground - max(0, ph)
            c.create_oval(fx - 9 * s, fy - 8 * s, fx + 9 * s, fy, fill=ORANGE_DARK, outline="")

        # 몸통: 아래가 살짝 납작한 둥근 덩어리
        pts = []
        wob = math.sin(self.t / 9) * 0.03
        for i in range(28):
            a = 2 * math.pi * i / 28
            r = 1 + wob * math.sin(3 * a)
            x = cx + rx * math.cos(a) * r
            sa = math.sin(a)
            y = cy + ry * (sa ** 0.55 if sa > 0 else sa) * r
            pts += [x, y]
        c.create_polygon(pts, smooth=True, fill=ORANGE, outline=ORANGE_DARK, width=max(2, 2 * s))
        # 반짝이
        c.create_oval(cx - rx * 0.62, cy - ry * 0.72, cx - rx * 0.28, cy - ry * 0.42,
                      fill=ORANGE_LIGHT, outline="")

        # 눈
        lx, ly = self.look
        ex_off = lx * 5 * s
        for side in (-1, 1):
            ex = cx + side * 12 * s + ex_off
            ey = cy - 5 * s + ly * 2 * s
            if self.t < self.blink_until:
                c.create_line(ex - 7 * s, ey, ex + 7 * s, ey, fill=INK, width=max(2, 2.5 * s),
                              capstyle="round")
                continue
            c.create_oval(ex - 8 * s, ey - 10 * s, ex + 8 * s, ey + 10 * s, fill="white",
                          outline=INK, width=max(1, 1.5 * s))
            pxx, pyy = ex + lx * 3.5 * s, ey + ly * 4.5 * s
            c.create_oval(pxx - 4.5 * s, pyy - 5.5 * s, pxx + 4.5 * s, pyy + 5.5 * s,
                          fill=INK, outline="")
            c.create_oval(pxx - 2.5 * s, pyy - 4 * s, pxx - 0.5 * s, pyy - 2 * s,
                          fill="white", outline="")

        # 볼
        for side in (-1, 1):
            bx = cx + side * 23 * s + ex_off * 0.6
            by = cy + 7 * s
            c.create_oval(bx - 6 * s, by - 3 * s, bx + 6 * s, by + 3 * s, fill=CHEEK, outline="")

        # 입
        mx, my = cx + ex_off * 0.7, cy + 9 * s
        if talking and (self.t // 4) % 2 == 0:
            c.create_oval(mx - 4 * s, my - 2 * s, mx + 4 * s, my + 5 * s, fill=INK, outline="")
        else:
            c.create_arc(mx - 5 * s, my - 4 * s, mx + 5 * s, my + 4 * s, start=200, extent=140,
                         style="arc", outline=INK, width=max(2, 2 * s))

    # ---------- 숨기기 / 트레이 ----------
    def keep_on_top(self):
        if not self.hidden:
            self.root.attributes("-topmost", True)
            self.root.lift()
            if self.bubble.visible:
                self.bubble.win.lift()
        self.root.after(3000, self.keep_on_top)

    def set_hidden(self, hidden):
        self.hidden = hidden
        if hidden:
            self.bubble.hide()
            self.root.withdraw()
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.say(["다시 왔어! 보고 싶었지?"], jump=True)
        if self.tray:
            try:
                self.tray.update_menu()
            except Exception:
                pass

    def poll_cmds(self):
        try:
            while True:
                cmd = self.cmds.get_nowait()
                if cmd == "toggle":
                    self.set_hidden(not self.hidden)
                elif cmd == "show":
                    self.set_hidden(False)
                elif cmd == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        self.root.after(100, self.poll_cmds)

    def start_tray(self):
        try:
            import pystray
        except Exception:
            print("트레이 아이콘을 쓰려면 pystray가 필요해요: pip install pystray pillow")
            return
        menu = pystray.Menu(
            pystray.MenuItem(lambda item: "아리 보이기" if self.hidden else "아리 숨기기",
                             lambda: self.cmds.put("toggle"), default=True),
            pystray.MenuItem("종료", lambda: self.cmds.put("quit")),
        )
        self.tray = pystray.Icon("ari", tray_image(), "아리", menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

    def quit(self):
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def tray_image(size=64):
    """트레이에 보일 작은 아리 그림."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((4, 10, 60, 60), fill=ORANGE, outline=ORANGE_DARK, width=3)
    for ex in (22, 42):
        d.ellipse((ex - 7, 22, ex + 7, 40), fill="white", outline=INK, width=2)
        d.ellipse((ex - 3, 28, ex + 4, 38), fill=INK)
    d.ellipse((10, 40, 20, 46), fill=CHEEK)
    d.ellipse((44, 40, 54, 46), fill=CHEEK)
    return img


if __name__ == "__main__":
    Ari().run()
