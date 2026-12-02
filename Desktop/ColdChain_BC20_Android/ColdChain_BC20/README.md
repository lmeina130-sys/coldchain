# 冷链资产监测 · STM32F103C8T6 / BC20 专用版

原生 Android Java APP + Python 3 标准库服务端 + BC20 TCP 模拟终端 + 原 STM32 工程适配文件。**不是 ESP32/MQTT 方案**。本工程根据用户提供的 STM32F103C8T6-V2.0.zip 中实际 Keil 配置与代码制作。

## 1. 运行架构

```text
DHT11 + BC20 GNSS -> STM32 -> USART2 115200 -> BC20 NB-IoT
       -> TCP:1001 -> Python 接收/校验/SQLite/预警 -> HTTP:8000/JSON
       -> Android Java / Retrofit / ViewModel / LiveData / RecyclerView
```

APP：登录、多设备实时温湿度、包号、GNSS 坐标、外部地图跳转/复制坐标、历史列表及温度曲线、阈值设置、预警列表与确认、前台通知、离线快照。无定位仍能监测。服务器持续处理异常及离线状态。APP 登录成功后每次轮询完成约 3 秒再请求；页面离开时停止轮询。缓存为 SharedPreferences JSON 快照，**不是 Room**。地图调用手机已安装地图应用，不需要地图 SDK/Key；坐标为 WGS84，地图应用可能使用不同坐标系，不保证中国大陆地图坐标直接匹配。通知仅在 APP 前台获得预警时触发，不承诺后台推送。

## 2. 先运行纯软件（推荐 Windows）

- Python 3.10+；不需要 pip 安装。
- Android Studio（支持 AGP 8.7.3）、JDK 17、Android SDK Platform 35、Android 模拟器 API 26+（建议 34/35）、Gradle 8.9；第一次下载依赖需要网络。可用 Android Studio 自带的 JDK 17 或单独配置 JDK 17。
- 在 PowerShell 进入本项目根目录，例如 `cd D:\ColdChain_BC20`。

窗口 A：

```powershell
python server/run.py
```

浏览器打开 `http://127.0.0.1:8000/health`，应得到 `{"ok": true}`。终端 TCP 端口是 1001，不是 HTTP API 端口。服务器默认只绑定本机，数据自动写入 `server/coldchain_bc20.db`。

窗口 B：

```powershell
python terminal/simulator.py --device CC_001 --mode normal
```

窗口 C：

```powershell
python terminal/simulator.py --device CC_002 --mode alarm
```

可选第三台无定位设备：`python terminal/simulator.py --device CC_003 --mode no-gps`。`--mode cycle` 会在正常及异常之间切换。关闭一个模拟终端，超过 30 秒后可查看离线预警。模拟终端发送和固件适配版相同的 TCP 帧，不绕过网关。模拟终端自动重连，但不做历史数据持久化补传。

## 3. Android APP 安装与启动

1. 安装 Android Studio，SDK Manager 安装 Android SDK Platform 35；Device Manager 创建 Android 虚拟设备。
2. 配置 `JAVA_HOME` 指向 JDK 17，`java -version` 确认。PowerShell 进入 `android` 文件夹，执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup-gradle.ps1
```

脚本下载 Gradle 8.9、校验 SHA256、生成 Wrapper（本包不包含 Wrapper jar）。Linux/macOS 可使用 `bash setup-gradle.sh`（macOS 若无 sha256sum，需安装 coreutils 或手工生成 wrapper）。

3. Android Studio 打开 `android` 文件夹而不是外层目录，Gradle Sync，选择模拟器，Run。也可运行 ` .\gradlew.bat :app:assembleDebug`，APK 预期在 `app/build/outputs/apk/debug/app-debug.apk`。
4. 登录参数（本地测试）：
   - 地址 `http://10.0.2.2:8000/`（标准 Android Studio 模拟器访问宿主机回环地址）
   - 用户 `admin`，密码 `coldchain123`
5. 真机同一可信 Wi-Fi 调试：服务器用 `python server/run.py --host 0.0.0.0`，APP 地址改为 `http://电脑局域网IP:8000/`，仅允许可信网络的防火墙访问。或者连接 USB 后执行 `adb reverse tcp:8000 tcp:8000`，APP 使用 `http://127.0.0.1:8000/`，服务器无需改变绑定地址。
6. Android 13+ 同意通知权限；点击设备条目打开历史、阈值或位置。没有外部地图 APP 时可以复制坐标。

## 4. 连接你的真实 STM32 终端

见 FIRMWARE.md。必须先确认 BC20 SIM 可入网、模块固件支持原工程的 `AT+QISEND=<socket>,<length>,<data>` 文本模式、服务器地址从运营商网络可达。原始项目曾配置的外部服务器并未验证、不会被本工程访问。普通电脑内网地址通常不能直接被 NB-IoT SIM 访问。需要自己的可达服务器/运营商专用 APN 或可信专网，不能简单把 10.0.2.2 填到固件。原工程未提供服务器代码，因此使用本工程新建服务，不保证与原服务器 API 兼容。

本地示例使用明文 TCP/HTTP 和共享设备 key，**仅限本地或受控私网测试**。不要直接暴露在公网，不使用真实货运定位和默认账号部署生产；生产需 TLS、每设备独立认证、限流、访问控制、持久消息确认等。可以通过环境变量 `COLDCHAIN_DEVICE_KEY`、`COLDCHAIN_USER`、`COLDCHAIN_PASSWORD` 修改测试凭据，固件/模拟器 key 必须一致。固件宏值限制为字母、数字、下划线、连字符，1~48 字符。

## 5. 验证

```powershell
python -m unittest discover -s tests -v
```

8 项集成测试覆盖真实 TCP socket 到 HTTP API：拆包粘包、设备列表、GPS/无 GPS、非法数据/设备 key、预警与恢复、离线、阈值、登录鉴权、设备重启包号重复及多设备。另有可选 `python tests/test_rmc_host.py`（需 GCC），测试纯 C RMC 解析。见 TEST_RESULTS.txt。Android XML 做了静态解析；本环境无 Android SDK/Gradle/Keil/BC20 板卡，未编译 APK 和 MCU 固件，也没有真机验证。Android 首次构建如报错，应按实际 Gradle/SDK 日志修复，不宣称已验收。

## 6. 目录

- `android/` 完整 Android Studio 工程（Java + XML）
- `server/` Python API + TCP 网关
- `terminal/` 真实协议模拟器
- `firmware_patch/` 针对原工程的 3 个替换源文件，原 zip 不修改
- `tests/` 集成测试、可选 C 解析测试
- `API.md` 通信协议/API 说明
- `FIRMWARE.md` 原工程分析、适配步骤与限制

## 7. 验收建议

先实现软件流程：登录 -> 两台设备 -> 温度超限 -> 确认预警 -> 修改阈值 -> 恢复 -> 历史曲线 -> 停止终端 -> 离线 -> 重新启动 -> 恢复。再测试真实设备的串口与服务端日志。DHT11 不适合所有低温冷链应用；原驱动标注 0~50℃、20~90% RH，测试阈值只是演示配置，不是行业通用标准。收到的数据采用服务端接收时间，不等于终端采样时刻。不要将新增的参考代码或未测试功能当作原毕设已完成的功能。
