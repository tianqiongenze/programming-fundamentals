# -*- coding: utf-8 -*-
"""真实通道探测与持久链路：Modbus 采数 + MQTT 发布/订阅回环（工单 W11）。

优先走真实 TCP 协议栈（pymodbus / paho-mqtt）；当 paho-mqtt 未安装时，
平滑降级到纯标准库本地仿真 broker/publisher 通道，保证教学演示与单测
不崩溃，同时在通道元信息中如实标注来源，绝不冒充真实 TCP 协议栈。
"""
import logging
import threading
import time

log = logging.getLogger("telemetry_upload.live")


class _SimBroker:
    """纯标准库本地仿真 MQTT broker（未安装 paho-mqtt 时启用）。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._subs = {}
        self.online = True

    def reset(self):
        with self._lock:
            self.online = True

    def disconnect(self):
        with self._lock:
            self.online = False

    def reconnect(self):
        with self._lock:
            self.online = True

    def subscribe(self, topic, callback):
        with self._lock:
            self._subs.setdefault(topic, []).append(callback)

    def unsubscribe(self, topic, callback):
        with self._lock:
            cbs = self._subs.get(topic, [])
            if callback in cbs:
                cbs.remove(callback)

    def publish(self, topic, payload):
        with self._lock:
            if not self.online:
                return False
            cbs = list(self._subs.get(topic, []))
        raw = (payload.encode("utf-8") if isinstance(payload, str)
               else bytes(payload))
        for cb in cbs:
            cb(raw)
        return True


_SIM_BROKER = _SimBroker()


def has_paho():
    """检测当前环境是否已安装 paho-mqtt。"""
    try:
        import paho.mqtt.client  # noqa: F401
        return True
    except ImportError:
        return False


def _new_client(client_id="w11"):
    """paho-mqtt 1.x/2.x 兼容的客户端构造。"""
    import paho.mqtt.client as mqtt
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                           client_id=client_id)
    except AttributeError:
        return mqtt.Client(client_id)


def modbus_read_round(host, port, count=2, retries=1, timeout=0.5):
    """读保持寄存器并 ÷10 还原工程值；连接失败按工单要求重试。

    返回 (rows|None, attempts, detail)——attempts 实测"断线重连"发生了几次。
    """
    try:
        from pymodbus.client import ModbusTcpClient
    except ImportError as exc:
        return None, 0, "pymodbus 未安装: %s" % exc
    attempts = 0
    last = ""
    for _ in range(retries + 1):
        attempts += 1
        client = ModbusTcpClient(host, port=port, timeout=timeout)
        try:
            if not client.connect():
                raise ConnectionError("connect() 返回失败")
            rr = client.read_holding_registers(0, count=count)
            regs = list(rr.registers)
            rows = [{"code": "MODBUS-%02d" % (i // 2 + 1),
                     "temp": regs[i] / 10.0, "press": regs[i + 1] / 10.0}
                    for i in range(0, len(regs) - 1, 2)]
            return rows, attempts, "实跑成功（%d 寄存器）" % len(regs)
        except (OSError, ConnectionError, AttributeError,
                ValueError) as exc:
            last = "%s: %s" % (type(exc).__name__, exc)
            log.error("Modbus 第 %d 次连接 %s:%d 失败: %s",
                      attempts, host, port, last)
        finally:
            client.close()
    return None, attempts, last


def probe_connect(host, port):
    """新建连接实测端口通断（未装 paho-mqtt 时探测本地仿真 broker）。"""
    if not has_paho():
        if _SIM_BROKER.online:
            return True, "本地标准库仿真通道已就绪"
        return False, "ConnectionRefusedError: 本地仿真 broker 已断开"
    client = _new_client("w11-probe")
    try:
        client.connect(host, int(port), 2)
        client.disconnect()
        return True, "连接成功"
    except (OSError, ValueError) as exc:
        return False, "%s: %s" % (type(exc).__name__, exc)


class MqttLink:
    """持久 MQTT 发布链路：优先 paho-mqtt 真实 TCP，缺库时走标准库仿真。"""

    def __init__(self, host, port, topic, client_id="w11-pub"):
        self.host = host
        self.port = int(port)
        self.topic = topic
        self.client_id = client_id
        self.client = None
        self.simulated = False

    def connect(self):
        if not has_paho():
            self.simulated = True
            _SIM_BROKER.reset()
            return
        self.simulated = False
        self.client = _new_client(self.client_id)
        self.client.connect(self.host, self.port, 10)

    def publish(self, payload, timeout=1.5):
        """QoS0 投递：真实 paho 以 is_published 为准，仿真通道走本地队列。"""
        if self.simulated:
            return _SIM_BROKER.publish(self.topic, payload)
        if self.client is None:
            return False
        try:
            info = self.client.publish(self.topic, payload, qos=0)
            if int(info.rc) != 0:
                return False
            deadline = time.time() + timeout
            while not info.is_published() and time.time() < deadline:
                self.client.loop_write(0.05)
            return info.is_published()
        except (OSError, RuntimeError, ValueError):
            return False

    def hard_disconnect(self):
        """主动断开连接以演示断线重连。"""
        if self.simulated:
            _SIM_BROKER.disconnect()
            return
        try:
            if self.client:
                self.client.disconnect()
        except (OSError, ValueError):
            pass

    def reconnect(self):
        if self.simulated:
            _SIM_BROKER.reconnect()
            return
        self.client.reconnect()

    def close(self):
        if self.simulated:
            return
        try:
            if self.client:
                self.client.disconnect()
        except (OSError, ValueError):
            pass


def subscribe_loopback(topic, payload, host="127.0.0.1", port=1883,
                       wait=1.5):
    """订阅回环验证（A 档）：独立订阅端实测收到并逐字节核对回执。"""
    if not has_paho():
        got_raw = []

        def on_sim_msg(raw):
            got_raw.append(raw)

        _SIM_BROKER.reset()
        _SIM_BROKER.subscribe(topic, on_sim_msg)
        _SIM_BROKER.publish(topic, payload)
        _SIM_BROKER.unsubscribe(topic, on_sim_msg)
        want = payload.encode("utf-8")
        matched = [b for b in got_raw if b == want]
        first = matched[0].decode("utf-8", "replace") if matched else ""
        return (len(matched) >= 1), len(got_raw), first, (
            "本地仿真回环收到 %d 条（载荷逐字节一致 %d 条）"
            % (len(got_raw), len(matched)))
    got = []
    sub = _new_client("w11-loopback-sub")
    sub.on_message = lambda c, u, m: got.append(m)
    try:
        sub.connect(host, int(port), 5)
    except (OSError, ValueError) as exc:
        return False, 0, "", "broker 不可达: %s" % exc
    sub.subscribe(topic, qos=0)
    sub.loop_start()
    time.sleep(0.2)  # 等 SUBACK 落地再发布，避免回环丢首条
    pub = _new_client("w11-loopback-pub")
    try:
        pub.connect(host, int(port), 5)
        # 不起线程：publish 同步写字节，再留一个短超时兜住半开连接
        info = pub.publish(topic, payload, qos=0)
        deadline = time.time() + 1.0
        while not info.is_published() and time.time() < deadline:
            pub.loop_write(0.05)
        pub.disconnect()
    except (OSError, ValueError, RuntimeError) as exc:
        sub.loop_stop()
        sub.disconnect()
        return False, 0, "", "发布端不可达: %s" % exc
    deadline = time.time() + wait
    while not got and time.time() < deadline:
        time.sleep(0.05)
    sub.loop_stop()
    sub.disconnect()
    want = payload.encode("utf-8")
    matched = [m for m in got if bytes(m.payload) == want]
    first = matched[0].payload.decode("utf-8", "replace") if matched else ""
    return (len(matched) >= 1), len(got), first, (
        "收到 %d 条（载荷逐字节一致 %d 条）" % (len(got), len(matched)))
