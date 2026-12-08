# 进程代理切换器

Windows x64 桌面工具。按应用选择本地 SOCKS5 或混合代理端口，保留原本的桌面、任务栏和开始菜单入口。界面可收至托盘，实际分流由 [ProxiFyre](https://github.com/wiresock/proxifyre) 服务执行。

## 使用

1. 启动自己的代理客户端，确认它在本机提供免认证 SOCKS5 端口。仅支持 HTTP 的端口不可用。
2. 启动切换器并同意管理员提示，输入端口，勾选应用。也可以添加 EXE 或能够解析为本地 EXE 的快捷方式。
3. 点击「应用勾选并开启分流」。服务重启时已有连接可能中断，必要时重新打开目标应用。
4. 在「已生效」展开查看运行中的匹配程序。「联网进程」仅在打开时采样 TCP，未核实的连接不能据此判断为直连。

应用规则作用于整台电脑。目录规则包含目录内其他程序，外部工具按路径匹配，同一路径被其他软件调用时也会生效。安装目录外的子进程不会自动继承。工具探测失败时可手动添加 EXE。切换器不替你关闭系统代理、环境变量或 TUN。

**已有 ProxiFyre 用户请先备份配置。** 应用操作会替换服务配置，并将服务设为自动启动。首次覆盖时会尝试在原配置旁保存一份 .original 文件。退出托盘后服务仍运行。停止使用时先点「暂停分流」，退出托盘后再卸载。独立的服务、驱动和用户配置需另行管理。

## 从源码构建

使用 Windows 10 1809 及以上或 Windows 11 x64、Python 3.11 x64（含 Tcl/Tk）、PowerShell 7 和 Inno Setup 6.7.3。用普通用户在仓库根目录运行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python check.py
.\build.ps1
```

安装程序生成于 `dist`。安装器检查 .NET Framework 4.7.2+、ProxiFyre 2.9+、VC++ 和 Windows Packet Filter。缺少依赖时联网下载并校验安装程序，可能需要重启。没有捆绑代理节点、账户或个人设置。构建默认不签名。

- [应用源码](app.pyw) · [打包配置](picker.spec) · [构建脚本](build.ps1) · [安装脚本](setup.iss)
- [Inno Setup 简体中文翻译](https://github.com/kira-96/Inno-Setup-Chinese-Simplified-Translation) 保留原作者说明。
- pystray 的许可证随项目提供。构建时由 notices.py 收集相关第三方声明和 pystray 源码。ProxiFyre 由官方安装程序单独提供。
