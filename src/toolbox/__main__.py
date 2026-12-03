from toolbox.app import main

if __name__ == "__main__":
    # main.c 时序（0.3.19 模板）：这里同步执行 → 返回后 main.c 调
    # UIApplicationMain(delegate="PythonAppDelegate") → didFinishLaunching
    # → App.app.create() → _startup()（界面构建，此时 sharedApplication 可用）。
    # main_loop() 在 toga 0.4.8 iOS 上是非阻塞的，只把 asyncio loop
    # 接入 iOS 事件循环，不要在这里手动调 _startup()。
    main().main_loop()
