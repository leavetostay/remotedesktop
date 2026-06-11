# 远程桌面核心原型

这是一个最小可用的远程桌面软件原型，包含：

- 中继服务：负责连接码和 WebSocket 消息转发
- 被控端：截图、编码、发送画面，并执行鼠标键盘输入
- 控制端：浏览器页面，支持连接、断开、帧率和分辨率切换

## 安装

```powershell
pip install -r requirements.txt
```

## 启动服务端

在作为中继的电脑上运行：

```powershell
.\start_server.ps1
```

Linux:

```bash
chmod +x ./start_linux.sh
./start_linux.sh server
```

Linux 脚本默认后台运行，日志写入 `run/server.log`，PID 写入 `run/server.pid`。

默认监听 `0.0.0.0:10000`。同一局域网内其他电脑可访问 `http://服务端IP:10000`。

## 启动被控端

在要被控制的电脑上运行：

```powershell
.\start_agent.ps1 -Server ws://服务端IP:10000
```

Linux:

```bash
./start_linux.sh agent ws://服务端IP:10000
```

Linux 脚本默认后台运行，日志写入 `run/agent.log`，PID 写入 `run/agent.pid`。

命令行会显示 6 位连接码。

PyAutoGUI 默认保留安全保护：鼠标移动到屏幕四角时会触发 fail-safe。当前程序会忽略这次输入并保持连接。若你在完全受信任环境中需要关闭它，可以直接运行：

```powershell
python .\agent.py --server ws://服务端IP:10000 --disable-failsafe
```

Linux:

```bash
./start_linux.sh agent-no-failsafe ws://服务端IP:10000
```

Linux 查看状态和停止：

```bash
./start_linux.sh status
./start_linux.sh stop-server
./start_linux.sh stop-agent
```

## 连接控制端

在控制电脑浏览器打开：

```text
http://服务端IP:10000
```

输入被控端显示的 6 位连接码即可连接。页面右上可以切换帧率和分辨率，也可以主动断开。

连接成功后点击控制端的“全屏”按钮，可以让远程画面进入浏览器全屏；按 `Esc` 或点击“退出全屏”即可退出。

## 说明

这个版本聚焦核心链路，没有做账号体系、端到端加密、文件传输、NAT 穿透、无人值守权限管理等生产功能。跨公网使用时，需要把服务端部署到公网机器，或给 `10000` 端口做端口映射，并自行处理防火墙放行。
