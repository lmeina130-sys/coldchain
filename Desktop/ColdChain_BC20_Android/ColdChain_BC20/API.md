# BC20 TCP 数据协议及 Android API

TCP 端口 1001。ASCII，字段名大小写敏感，`&end=1` 作为帧结束标记；不发送额外换行。接收端按字节流累积，支持拆包/粘包，最大帧 512 字节。示例：

```text
latitude=34.341568&longitude=108.939770&TEMP=4&HUMI=65&ID=12&number=CC_001&key=demo-device-key&end=1
```

`latitude/longitude`：十进制度 WGS84，必须同时为空或同时有效。`TEMP` 摄氏度，`HUMI` 相对湿度百分比，`ID` 非负 32 位包序号，`number` 设备唯一标识（不使用真实 IMSI），`key` 私网测试鉴权。无需 GNSS 定位时：`latitude=&longitude=...` 中 longitude 也为空。实际报文应为 `latitude=&longitude=&TEMP=4&HUMI=65&ID=13&number=CC_001&key=demo-device-key&end=1`。

服务器对每条接受帧生成 UUID 及服务端接收时间（epoch 毫秒），写入 SQLite。由于原固件没有持久化序列号和采样时间，无法可靠判断跨重启重传、历史补传和重复帧；TCP 帧不承诺去重。兼容的额外 HTTP ingest 支持调用方提供全局唯一 message_id，才具有幂等检查。默认 30 秒未收到新有效报文视为离线。

HTTP 端口 8000，JSON，登录后请求携带 `Authorization: Bearer <token>`。

| 方法 | 路径 | 功能 |
|---|---|---|
| GET | /health | 健康检查，无需鉴权 |
| POST | /api/login | username/password -> token |
| POST | /api/logout | 会话失效 |
| GET | /api/dashboard | devices、alarms、server_time |
| GET | /api/devices | 设备列表 |
| GET | /api/devices/{id}/history?limit=100 | 历史数据（最多500） |
| PUT | /api/devices/{id}/threshold | temp_min、temp_max、hum_min、hum_max |
| GET | /api/alarms | 预警列表 |
| PUT | /api/alarms/{id}/ack | 预警确认（不等于恢复） |

`devices` 含 id、temperature、humidity、latitude、longitude、packet_id、sample_time（TCP 为接收时间）、last_seen、online、stale、阈值。`alarms` 含 id、device_id、kind、detail、opened_at、closed_at、acknowledged。服务器使用迟滞恢复及活跃事件去重，未实现连续三次超限才触发。前台 APP 轮询 dashboard，网络断开时显示缓存及原快照时间。GPS 坐标不用于自动预警。
