import asyncio
import io
import os
import runpy
import sys
import threading
import time

import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

# ============ 固定配置（按需修改这里） ============
# 短信测压启动时要依次回答的内容；{phone} 会被替换成输入框里的手机号
SMS_ANSWERS = ["{phone}"]
# 滴滴电话启动时要依次回答的内容（第 1 项是广告菜单的选择数字）
DD_ANSWERS = ["1", "{phone}"]
# =================================================

RES = os.path.dirname(os.path.abspath(__file__))
SMS = os.path.join(RES, "短信测压.py")
DD = os.path.join(RES, "滴滴电话.py")

RUNNING = {"v": False, "stop": False, "round": 0, "total": 0}
BUF = []
_lock = threading.Lock()


def log(msg):
    with _lock:
        BUF.append("[%s] %s" % (time.strftime("%H:%M:%S"), msg))


_local = threading.local()


class _FakeStdin:
    def readline(self, *a, **k):
        buf = getattr(_local, "buf", None)
        if buf is None:
            return "\n"
        line = buf.readline(*a, **k)
        return line if line else "\n"


_FAKE = _FakeStdin()


class _Tee:
    def __init__(self, orig):
        self.orig = orig

    def write(self, s):
        if s and s.strip():
            for ln in str(s).rstrip("\n").split("\n"):
                if ln.strip():
                    log(ln)
        return len(s)

    def flush(self):
        pass


sys.stdout = _Tee(sys.stdout)


def run_script(path, name, prefill):
    _local.buf = io.StringIO(prefill)
    old = sys.stdin
    sys.stdin = _FAKE
    try:
        runpy.run_path(path, run_name="__main__")
        log("[*] %s 执行完毕。" % name)
    except SystemExit:
        log("[*] %s 执行完毕。" % name)
    except Exception as e:
        log("[!] %s 出错：%s" % (name, e))
    finally:
        sys.stdin = old
        _local.buf = None


def worker(phone, rounds, interval):
    def pf(answers):
        return "".join(
            (a.replace("{phone}", phone) if isinstance(a, str) else str(a)) + "\n"
            for a in answers
        ) + "\n" * 5

    targets = [
        ("短信测压", SMS, pf(SMS_ANSWERS)),
        ("滴滴电话", DD, pf(DD_ANSWERS)),
    ]
    for i in range(1, rounds + 1):
        if RUNNING["stop"]:
            break
        RUNNING["round"] = i
        log("===== 第 %d/%d 轮 =====" % (i, rounds))
        threads = []
        for name, p, pre in targets:
            if not os.path.isfile(p):
                log("[!] 找不到 %s" % p)
                continue
            log("[*] 启动 %s ..." % name)
            th = threading.Thread(target=run_script, args=(p, name, pre))
            th.start()
            threads.append(th)
        for th in threads:
            th.join()
        if RUNNING["stop"]:
            break
        if i < rounds and interval > 0:
            log("等待 %.1f 秒 ..." % interval)
            for _ in range(int(interval * 2)):
                if RUNNING["stop"]:
                    break
                time.sleep(0.5)
    RUNNING["v"] = False
    RUNNING["stop"] = False
    log("[OK] 已停止/全部完成。")


class ToolboxApp(toga.App):
    def startup(self):
        box = toga.Box(style=Pack(direction=COLUMN, margin=12))

        self.phone = toga.TextInput(placeholder="目标手机号", style=Pack(margin_bottom=8, font_size=16))
        row = toga.Box(style=Pack(direction=ROW, margin_bottom=8))
        self.rounds = toga.TextInput(value="999", placeholder="轮数", style=Pack(flex=1, margin_right=8))
        self.interval = toga.TextInput(value="60", placeholder="间隔秒", style=Pack(flex=1))
        row.add(self.rounds)
        row.add(self.interval)

        btns = toga.Box(style=Pack(direction=ROW, margin_bottom=8))
        self.start_btn = toga.Button("▶ 开始", on_press=self.on_start, style=Pack(flex=1, margin_right=8, font_size=16))
        stop_btn = toga.Button("⏹ 停止", on_press=self.on_stop, style=Pack(flex=1, font_size=16))
        btns.add(self.start_btn)
        btns.add(stop_btn)

        self.out = toga.MultilineTextInput(readonly=True, placeholder="运行日志会显示在这里", style=Pack(flex=1, font_size=11))

        box.add(self.phone)
        box.add(row)
        box.add(btns)
        box.add(self.out)
        self.main_window = toga.MainWindow(title=self.formal_name, size=(400, 700))
        self.main_window.content = box
        self.main_window.show()

        self.loop.call_later(0.6, self._tick)

    def _tick(self):
        with _lock:
            pend = BUF[:]
            BUF.clear()
        if pend:
            cur = self.out.value or ""
            self.out.value = (cur + "\n".join(pend))[-60000:]
            self.out.scroll_to_bottom()
        self.loop.call_later(0.6, self._tick)

    def on_start(self, widget):
        if RUNNING["v"]:
            log("[!] 已经在跑了")
            return
        phone = (self.phone.value or "").strip()
        if not phone.isdigit():
            log("[!] 请先在顶部输入正确的手机号")
            return
        try:
            rounds = int(self.rounds.value or "1")
            interval = float(self.interval.value or "0")
        except ValueError:
            rounds, interval = 1, 0
        RUNNING.update(v=True, stop=False, round=0, total=rounds)
        log("[*] 开始：手机号 %s，%d 轮，间隔 %s 秒" % (phone, rounds, interval))
        threading.Thread(target=worker, args=(phone, rounds, interval), daemon=True).start()

    def on_stop(self, widget):
        RUNNING["stop"] = True
        log("[*] 收到停止，本轮跑完即停。")


def main():
    return ToolboxApp("Toolbox", "com.yg.tool")
