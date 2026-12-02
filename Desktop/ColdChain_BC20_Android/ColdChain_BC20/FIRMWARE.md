# 原终端适配说明

## 原始工程实际依据

- `USER/STM32F103.uvprojx`：编译的是 `NET/device/BC20.c`、`USER/main.c`；`HARDWARE/BC20/BC20.c` 是另一份未被当前 Keil 配置使用的实现。
- `USER/main.c`：DHT11 温湿度、OLED、BC20 GNSS RMC、TCP 数据；USART2=115200。发送参数依次 latitude、longitude、TEMP、HUMI、ID、number。
- `NET/device/BC20.c`：通过 `AT+QIOPEN` TCP 到原 IP 的 1001 端口，通过 `AT+QISEND` 文本上报。没有原服务器代码。
- 原工程有其他驱动及 MQTT/OneNET 代码文件，但不能据此认定主程序已经使用 MQTT、加速度传感器或实现断网续传。当前主循环未实现持久化历史记录、业务 ACK 或补传。

## 发现的问题与修正

1. `BC20_Senddata((u8 *)lens,...)` 将整数转换为指针，而函数使用 `%s` 读取长度。改为 `sprintf(lenstr,"%d",n)` 后传字符串地址。
2. 当前使用的 BC20 初始化函数读取 CIMI 后仅打印，未填写 `BC20_Status.cardIMSI`。采用可配置的 `DEVICE_NUMBER` 代替，避免暴露 IMSI。每台终端配置不同 ID。
3. 原 `id` 没有递增，改为 `packet_id++`。重启仍归零，不能作为全局消息唯一键。
4. 原 RMC 使用固定偏移，且将度分格式拼接为类似小数的字符串，不能直接当十进制度。按逗号解析 RMC 字段，使用 `度 + 分/60`，南纬和西经取负。这里只检查 RMC 状态/格式及范围，没有计算 NMEA checksum。
5. 原 GPS 无效时发送不带设备号的字符串，无法继续监测温湿度；改为正常上报空经纬度。
6. 原 TCP 文本无帧边界，新增 `&end=1` 明确分隔，另加共享 `key`（私网测试用）。服务器不支持原无边界报文；必须更新终端或提供旧服务器的 API。
7. 原主程序未调用已有 DHT11 初始化函数且驱动校验失败仍可能返回成功。补充初始化并在校验失败时返回错误。
8. 清理发送前后串口缓冲、限制 AT 命令长度，失败时尝试重建连接以供后续采样；仍无业务 ACK 或持久化补传。

## 适配步骤

1. 复制你原始 STM32 工程作为备份；保留 Keil `.uvprojx`，不改硬件引脚配置。
2. 将 `firmware_patch` 下的三个文件按相对路径覆盖到**副本**中：
   - `USER/main.c`（ASCII）
   - `NET/device/BC20.c`（GB18030 原工程编码）
   - `HARDWARE/DHT11/dht11.c`（GB18030 原工程编码）
3. 修改 `NET/device/BC20.c` 的 `SERVERIP` 为你有权限使用且 BC20 可达的私网/专网服务器 IPv4（默认 `192.0.2.10` 是文档占位地址，不可直接运行）。`SERVERPORT` 默认 1001。
4. 修改 `USER/main.c` 的 `DEVICE_NUMBER` 和 `DEVICE_KEY`，与服务端一致；均限制为 1~48 字符的 ASCII 字母、数字、下划线、连字符。
5. 在 Keil 编译原工程副本，烧录到 STM32F103C8T6。原项目的芯片选择、启动文件、Flash 大小等需核对实际芯片和现有工程配置；本次未验证 Keil 构建。检查 DHT11 PA11、OLED 原有 I2C、USART2 与 BC20 接线、电平、供电和 GNSS 天线。
6. 在受控网络的服务器运行 `python server/run.py --host 0.0.0.0`，限制防火墙。观察 TCP 接收日志 `accepted device=CC_001 packet=...`，然后通过 Android 登录查看设备。BC20 的 SIM/APN、网络频段、运营商可达性和 AT 固件版本须实际测试。原工程使用 inline QISEND 语法，本次沿用，不能保证所有 BC20 固件均支持；请在串口执行 `AT+QISEND=?` 核对，并检查真实返回。

模块返回 OK 不是服务端写入数据库的业务确认。为避免对原工程未实现能力作不实承诺，适配版未加入完整 Flash 离线队列、跨重启序列号和业务 ACK。真实硬件可靠性需要进一步实现及测试。
