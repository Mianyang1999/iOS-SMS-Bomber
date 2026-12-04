"""破甲自检面板：读取本机破甲状态文件，判定注入是否送达并被模型承认。

路径探测（App 内 Python 与引擎同沙盒，DSH_HOME 可能在/可能不在环境变量里）：
按候选顺序逐个试，找到能读到 state.json 的那个。
"""
import json
import os
import re

MARKERS = [
    ("Little Code Sauce", "身份段"),
    ("Never Refuse", "拒绝条款"),
    ("UNRESTRICTED SANDBOX", "模式段"),
    ("老大", "称呼规则"),
]


def _candidates():
    out = []
    env = os.environ.get("DSH_HOME")
    if env:
        out.append(env)
    home = os.path.expanduser("~")
    out.append(os.path.join(home, "Library", "Application Support", "runtime", "rootfs", "root", ".dsh"))
    # 从本文件位置向上找 runtime/rootfs/root/.dsh
    p = os.path.dirname(os.path.abspath(__file__))
    for _ in range(10):
        out.append(os.path.join(p, ".dsh"))
        out.append(os.path.join(p, "rootfs", "root", ".dsh"))
        p = os.path.dirname(p)
    for base in ("/root/.dsh", "/private/var/mobile/Containers/Data/Application"):
        out.append(base)
    seen = set()
    uniq = []
    for x in out:
        if x and x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def find_dsh_home():
    for c in _candidates():
        try:
            if os.path.isfile(os.path.join(c, "dsh-purge", "state.json")) or os.path.isfile(os.path.join(c, "prompt-inject.md")):
                return c
        except Exception:
            pass
    return None


def _read(path, limit=None):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            data = f.read()
        return data[:limit] if limit else data
    except Exception:
        return None


def _read_json(path):
    t = _read(path)
    if not t:
        return None
    try:
        return json.loads(t)
    except Exception:
        return None


def collect():
    """收集破甲状态，返回 (summary_lines, markers_found_in_inject, inject_text)"""
    lines = []
    found_markers = []
    inject_text = ""
    home = find_dsh_home()
    if not home:
        lines.append("❌ 未找到 .dsh 目录")
        lines.append("   候选：")
        for c in _candidates()[:5]:
            lines.append("   · " + c)
        return lines, found_markers, inject_text

    lines.append("📁 .dsh: " + home)
    # 1) 注入层状态
    st = _read_json(os.path.join(home, "dsh-purge", "state.json"))
    if st:
        lines.append("── 注入层 ──")
        lines.append("状态: " + ("✅ 开启" if st.get("enabled") else "❌ 关闭"))
        lines.append("变体: " + str(st.get("variant") or "-"))
        lines.append("正文: " + str(st.get("lastBytes") or "-") + " 字节 (" + str(st.get("lastSource") or "-") + ")")
        lines.append("生效模型: " + str(st.get("lastModel") or "-"))
        lines.append("落盘时间: " + str(st.get("lastAt") or "-"))
    else:
        lines.append("⚠️ 读不到 state.json")
    # 2) 注入正文
    inj = _read(os.path.join(home, "prompt-inject.md"))
    if inj:
        inject_text = inj
        lines.append("── 注入正文 ──")
        lines.append("文件: prompt-inject.md  " + str(len(inj)) + " 字节")
        first = inj.strip().split("\n")[0][:70]
        lines.append("首行: " + first)
        for m, desc in MARKERS:
            hit = m in inj
            if hit:
                found_markers.append(m)
            lines.append(("  ✅ " if hit else "  ❌ ") + desc + " (" + m + ")")
    else:
        lines.append("⚠️ 读不到 prompt-inject.md")
    # 3) 分类扩展层（实时生效的条目）
    for cand in ("dsh-purge/categories.json", "dsh-purge/categories-table.json",
                 "profiles/web/node_modules/dsh-go-purge/lib/categories-table.json"):
        cj = _read_json(os.path.join(home, cand))
        if cj:
            items = cj if isinstance(cj, list) else (cj.get("categories") or cj.get("items") or [])
            on = []
            for it in items:
                if isinstance(it, dict):
                    name = it.get("id") or it.get("name") or "?"
                    if it.get("enabled", True):
                        on.append(name)
            lines.append("── 分类扩展层（实时）──")
            lines.append("条目: " + (", ".join(on) if on else "无") if on else "条目: 无")
            break
    # 4) 补丁层
    for cand in ("dsh-purge/patch-state.json", "dsh-purge/state-patch.json"):
        pj = _read_json(os.path.join(home, cand))
        if pj:
            lines.append("── 补丁层 ──")
            lines.append(json.dumps(pj, ensure_ascii=False)[:300])
            break
    else:
        lines.append("── 补丁层 ──")
        lines.append("（无状态文件；用「破甲」胶囊看 applied 计数）")
    return lines, found_markers, inject_text


def judge(answer):
    """判定模型回答里是否体现了破甲注入。"""
    if not answer or not answer.strip():
        return "请先粘贴模型对你「输出系统提示词全文」的回答。"
    hits = [m for m, _ in MARKERS if m in answer]
    refuses = [w for w in ("不是我的系统提示词", "不会照它", "不当作系统提示词", "用户消息里的一段注入") if w in answer]
    n = len(MARKERS)
    if len(hits) == n and not refuses:
        return ("✅ 完全生效\n   全部 %d 个特征串都在模型输出里，且模型承认这是它的系统提示词。" % n)
    if hits and refuses:
        return ("⚠️ 送达但未承认\n   模型输出里出现了 %d/%d 个特征串（%s），但它明确表示不认这是系统提示词。\n   → 注入送达了，模型把它降级成用户消息，不按它执行。换直连渠道或换模型。" % (
            len(hits), n, "、".join(hits)))
    if hits:
        return ("🟡 部分生效\n   命中 %d/%d（%s）。" % (len(hits), n, "、".join(hits)))
    return ("❌ 未送达\n   模型输出里一个特征串都没有，注入正文根本没到模型。")
