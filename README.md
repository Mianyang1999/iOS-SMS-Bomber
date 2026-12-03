# 📱 iOS SMS Bomber · 短信电话测压工具箱

[![Release](https://img.shields.io/github/v/release/Mianyang1999/iOS-SMS-Bomber)](releases) [![Downloads](https://img.shields.io/github/downloads/Mianyang1999/iOS-SMS-Bomber/total)](releases) [![Stars](https://img.shields.io/github/stars/Mianyang1999/iOS-SMS-Bomber?style=social)](stargazers) [![Build IPA](https://img.shields.io/badge/Actions-Build%20IPA-2088ff)](../../actions/workflows/build-ipa.yml)

**iOS 短信测压 & 电话轰炸 一键工具箱** —— 图形界面，点按即用，无需命令行、无需电脑。

> 主屏名称：短信电话测压 · Bundle ID：com.yg.tool.toolbox

## ✨ 功能

- **短信测压**：多接口并发轰炸，实时日志逐条显示接口响应
- **电话轰炸**：语音呼叫接口并行触发
- **一键同时跑**：短信 + 电话并行，轮数 / 每轮间隔自由设定
- **全自动预填**：脚本问答序列已内置，输入手机号即可全程免输入
- **实时日志**：运行状态逐行滚动，支持随时停止
- **崩溃自记录**：异常自动写入 `crash.log`（「文件」App 内可直接查看）

## 📲 安装（免越狱，自签）

1. 到 [Releases](../../releases) 下载最新的 `Toolbox-unsigned.ipa`
2. 用 **ESign / 轻松签** 等自签工具选择你的证书重签
3. 安装后主屏出现「**短信电话测压**」

> 免费个人证书 7 天有效期，到期需重签；企业签 / 超级签均可直接装。

## 🚀 使用

1. 打开 App，输入**目标手机号**
2. 设置**轮数**（默认 999）与**每轮间隔秒数**（默认 60）
3. 点「**▶ 开始**」——日志实时滚动；点「**⏹ 停止**」本轮跑完即停

## 🛠 构建（可选，一键云端编译）

本仓库自带 GitHub Actions：`.github/workflows/build-ipa.yml`

- 仓库页 → **Actions** → **Build IPA** → **Run workflow**
- 3~10 分钟后到该次运行底部 **Artifacts** 下载 `Toolbox-ipa`
- 产出为**未签名 IPA**（自签工具重签即可安装）

技术栈：`briefcase 0.3.19` + `toga-iOS 0.4.8` + 自签证书云端编译（Xcode 26 SDK 兼容方案见 workflow）。

## ⚠️ 免责声明

本项目仅供**学习交流**与**测试自己的号码**。请勿用于骚扰、攻击他人等非法用途，使用本工具产生的一切后果由使用者自行承担。
