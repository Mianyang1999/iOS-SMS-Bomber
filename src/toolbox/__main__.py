from toolbox.app import main

if __name__ == "__main__":
    app = main()
    # briefcase 0.3.19 模板的委托类是 TogaAppDelegate（只为 0.3 系 toga 设计），
    # 不会调用 toga 0.4.8 的 PythonAppDelegate.create()，导致 _startup() 无人
    # 调用而黑屏。这里手动触发界面构建，再进入主循环。
    try:
        app._startup()
    except Exception:
        import os
        import traceback
        try:
            with open(os.path.expanduser("~/Documents/crash.log"), "a", encoding="utf-8") as f:
                f.write("[startup] " + traceback.format_exc() + "\n")
        except Exception:
            pass
        raise
    app.main_loop()
