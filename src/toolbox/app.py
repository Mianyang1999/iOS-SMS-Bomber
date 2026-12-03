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

# iOS 上强制使用 iOS 后端（防止误装/误选 cocoa 后端导致闪退）
os.environ.setdefault("TOGA_BACKEND", "toga_iOS")

# ============ 固定配置（要改就改这里） ============
# 依据脚本明文证据（2026-12-03 解包核对）：
#   短信测压 input 顺序 = [请输入跳转选择, 请输入手机号]，跳转选择输非法值会
#   fallthrough 继续问手机号 → 第 1 个 {phone} 喂跳转、第 2 个喂手机号
SMS_ANSWERS = ["{phone}", "{phone}"]
#   滴滴电话 input 顺序 = [请输入手机号]（仅 1 个 input，无菜单）
DD_ANSWERS = ["{phone}"]
# ================================================

RES = os.path.dirname(os.path.abspath(__file__))
SMS = os.path.join(RES, "短信测压.py")
DD = os.path.join(RES, "滴滴电话.py")

RUNNING = {"v": False, "stop": False}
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
            import re as _re
            s = _re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", str(s))  # 剥 ANSI 颜色码
            for ln in s.rstrip("\n").split("\n"):
                if not ln.strip():
                    continue
                if "taxd520" in ln or "TG官方频道" in ln:  # 过滤 TG 频道广告
                    continue
                log(ln)
        return len(s)

    def flush(self):
        try:
            self.orig.flush()
        except Exception:
            pass

    def isatty(self):
        return False


try:
    sys.stdout = _Tee(sys.stdout)
except Exception:
    pass

try:
    os.system = lambda *a, **k: 0
except Exception:
    pass


# ---- 缺第三方库时的最小替身（requests / colorama） ----
def _install_fallbacks():
    import json as _json
    import urllib.parse as _up
    import urllib.request as _ur

    def make_requests():
        class _Resp:
            def __init__(self, resp, data):
                self.status_code = getattr(resp, "status", 200)
                self.text = data.decode("utf-8", "ignore")
                self.content = data
                self.headers = dict(getattr(resp, "headers", {}) or {})

            def json(self):
                return _json.loads(self.text)

            @property
            def ok(self):
                return 200 <= self.status_code < 300

            def raise_for_status(self):
                if not self.ok:
                    raise RuntimeError("HTTP %s" % self.status_code)

        class _Session:
            def __init__(self):
                self.headers = {}

            def request(self, method, url, data=None, json=None,
                        headers=None, params=None, timeout=15, **kw):
                try:
                    if params:
                        url += ("&" if "?" in url else "?") + _up.urlencode(params)
                    hdrs = dict(self.headers or {})
                    if headers:
                        hdrs.update(headers)
                    body = None
                    if json is not None:
                        body = _json.dumps(json).encode()
                        hdrs.setdefault("Content-Type", "application/json")
                    elif data is not None:
                        if isinstance(data, dict):
                            body = _up.urlencode(data).encode()
                            hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
                        elif isinstance(data, bytes):
                            body = data
                        else:
                            body = str(data).encode()
                    req = _ur.Request(url, data=body, headers=hdrs, method=method.upper())
                    with _ur.urlopen(req, timeout=timeout) as r:
                        return _Resp(r, r.read())
                except Exception as e:
                    raise RuntimeError(str(e))

            def get(self, url, **kw):
                return self.request("GET", url, **kw)

            def post(self, url, **kw):
                return self.request("POST", url, **kw)

            def close(self):
                pass

        class _Mini:
            Session = _Session

            @staticmethod
            def get(url, **kw):
                return _Session().get(url, **kw)

            @staticmethod
            def post(url, **kw):
                return _Session().post(url, **kw)

            @staticmethod
            def request(method, url, **kw):
                return _Session().request(method, url, **kw)

        class _exc:
            class RequestException(Exception):
                pass

            class Timeout(RequestException):
                pass

            class ConnectionError(RequestException):
                pass

        _Mini.exceptions = _exc
        _Mini.packages = _Mini  # 兼容老写法 requests.packages.urllib3
        return _Mini

    def make_colorama():
        class _C:
            def __getattr__(self, k):
                return ""

        class _M:
            Fore = _C()
            Style = _C()

            @staticmethod
            def init(*a, **k):
                return False

        return _M

    for name, factory in (("requests", make_requests), ("colorama", make_colorama)):
        try:
            __import__(name)
        except Exception:
            try:
                sys.modules[name] = factory()
            except Exception:
                pass


_install_fallbacks()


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
            log("本轮结束，等待 %.1f 秒 ..." % interval)
            for _ in range(int(interval * 2)):
                if RUNNING["stop"]:
                    break
                time.sleep(0.5)
    RUNNING["v"] = False
    RUNNING["stop"] = False
    log("[OK] 已停止/全部完成。")


class ToolboxApp(toga.App):
    def startup(self):
        # 该方法在 UIApplicationMain 之后由 PythonAppDelegate.didFinishLaunching
        # → create() → _startup() 调用；任何异常都落盘再抛出，确保 crash.log
        # 能记录 didFinishLaunching 阶段的问题（否则会被 rubicon 吞进 syslog）。
        try:
            self._build_ui()
        except Exception:
            import traceback
            try:
                with open(os.path.expanduser("~/Documents/crash.log"), "a", encoding="utf-8") as f:
                    f.write("[didFinishLaunching-startup] " + traceback.format_exc() + "\n")
            except Exception:
                pass
            raise

    def _build_ui(self):
        box = toga.Box(style=Pack(direction=COLUMN, padding_top=12, padding_bottom=12, padding_left=12, padding_right=12))

        self.phone = toga.TextInput(placeholder="目标手机号", style=Pack(padding_bottom=8))
        row = toga.Box(style=Pack(direction=ROW, padding_bottom=8))
        self.rounds = toga.TextInput(value="999", placeholder="轮数", style=Pack(flex=1, padding_right=8))
        self.interval = toga.TextInput(value="60", placeholder="间隔秒", style=Pack(flex=1))
        row.add(self.rounds)
        row.add(self.interval)

        btns = toga.Box(style=Pack(direction=ROW, padding_bottom=8))
        self.start_btn = toga.Button("▶ 开始", on_press=self.on_start, style=Pack(flex=1, padding_right=8))
        stop_btn = toga.Button("⏹ 停止", on_press=self.on_stop, style=Pack(flex=1))
        btns.add(self.start_btn)
        btns.add(stop_btn)

        self.out = toga.MultilineTextInput(readonly=True, placeholder="运行日志会显示在这里", style=Pack(flex=1))

        box.add(self.phone)
        box.add(row)
        box.add(btns)
        box.add(self.out)

        self.main_window = toga.MainWindow(title=self.formal_name)
        self.main_window.content = box
        self.main_window.show()

    def _flush(self):
        with _lock:
            pend = BUF[:]
            BUF.clear()
        if pend:
            cur = self.out.value or ""
            self.out.value = (cur + "\n".join(pend))[-50000:]

    def _kick_log_task(self):
        try:
            asyncio.ensure_future(self._log_loop())
        except Exception:
            self._start_timer()

    async def _log_loop(self):
        while True:
            await asyncio.sleep(0.6)
            self._flush()

    def _start_timer(self):
        t = threading.Timer(0.8, self._timer_tick)
        t.daemon = True
        t.start()

    def _timer_tick(self):
        try:
            self._flush()
        except Exception:
            pass
        self._start_timer()

    def on_start(self, widget):
        if RUNNING["v"]:
            log("[!] 已经在跑了")
            self._flush()
            return
        phone = (self.phone.value or "").strip()
        if not phone.isdigit():
            log("[!] 请先在顶部输入正确的手机号")
            self._flush()
            return
        try:
            rounds = int(self.rounds.value or "1")
            interval = float(self.interval.value or "0")
        except ValueError:
            rounds, interval = 1, 0
        RUNNING.update(v=True, stop=False)
        log("[*] 开始：手机号 %s，%d 轮，间隔 %s 秒" % (phone, rounds, interval))
        self._flush()
        threading.Thread(target=worker, args=(phone, rounds, interval), daemon=True).start()
        self._kick_log_task()

    def on_stop(self, widget):
        RUNNING["stop"] = True
        log("[*] 收到停止，本轮跑完即停。")
        self._flush()


def _install_crash_logger():
    """崩溃日志写进 ~/Documents/crash.log，「文件」App 里可直接看。"""
    import traceback

    def _write(text):
        try:
            p = os.path.expanduser("~/Documents/crash.log")
            with open(p, "a", encoding="utf-8") as f:
                f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
        except Exception:
            pass

    def _hook(t, v, b):
        _write("".join(traceback.format_exception(t, v, b)))

    try:
        sys.excepthook = _hook
        threading.excepthook = lambda a: _write(
            "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback))
        )
    except Exception:
        pass
    _write("app.py loaded, python=%s, toga=%s" % (
        sys.version.split()[0], getattr(toga, "__version__", "?")
    ))


_install_crash_logger()


def main():
    return ToolboxApp("Toolbox", "com.yg.tool")
