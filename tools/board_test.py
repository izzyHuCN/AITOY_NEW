"""Only speak through user-authorized dedicated test boards. Never resets or flashes any device."""
from pathlib import Path
import argparse
import re
import time

ALLOWED = ('44B176A4A944', '68EE8F60770C')
PROTECTED = '68EE8F607738'
NAMES = {'44B176A4A944': 'A944', '68EE8F60770C': '70C'}


def mac_key(value):
    return re.sub('[^0-9A-F]', '', (value or '').upper())


def select_port_object(ports, target=None):
    wanted = mac_key(target) if target else None
    if wanted and wanted not in ALLOWED:
        raise RuntimeError(f'板子 {target} 不在授权测试清单内；拒绝打开。')
    matches = [p for p in ports if mac_key(p.serial_number) in ALLOWED]
    if wanted:
        matches = [p for p in matches if mac_key(p.serial_number) == wanted]
    if len(matches) != 1:
        found = ', '.join(f'{p.device}={p.serial_number}' for p in matches) or '无'
        raise RuntimeError(f'未找到唯一的授权测试板（目标 {target or "任一授权板"}，匹配 {found}）；不会尝试其他串口。')
    port = matches[0]
    if port.device.upper() == 'COM17' or mac_key(port.serial_number) == PROTECTED:
        raise RuntimeError('受保护的 Harness 端口，拒绝打开。请重新核对板子归属。')
    return port


def select_port(ports, target=None):
    return select_port_object(ports, target).device


def board_label(port, ports=None):
    return port


def exchange(serial_port, command, timeout=45):
    if len(command.encode('utf-8')) > 256 or '\n' in command or '\r' in command:
        raise ValueError('输入过长或含换行')
    serial_port.reset_input_buffer()
    serial_port.write((command + '\n').encode('utf-8'))
    serial_port.flush()
    deadline = time.monotonic() + timeout
    lines = []
    while time.monotonic() < deadline:
        text = serial_port.readline().decode('utf-8', errors='replace').strip()
        if text:
            print(text, flush=True)
            lines.append(text)
            if command == '@status' and 'STATUS version=' in text:
                return '\n'.join(lines)
            if command != '@status' and ('PLAY_END rc=' in text or 'playback unavailable' in text):
                return '\n'.join(lines)
    raise TimeoutError('未收到完整板端结果；请先关闭其他占用专用板的串口工具。')


def main():
    import serial
    from serial.tools import list_ports
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', help='Send one supported question or @status')
    parser.add_argument('--board', help='Authorized board MAC, e.g. 68EE8F60770C')
    args = parser.parse_args()
    port = select_port(list_ports.comports(), args.board)
    print(f'仅打开授权测试板 {port}（目标 {args.board or "唯一授权板"}）；不复位、不烧录。')
    connection = serial.Serial(port=None, baudrate=115200, timeout=0.2, write_timeout=2)
    connection.dtr = False
    connection.rts = False
    connection.port = port
    try:
        connection.open()
        status = exchange(connection, '@status', 5)
        if args.once == '@status':
            return
        if not any(v in status for v in ('version=0.2.0','version=0.2.1','version=0.3.0','version=0.3.1','version=0.3.2')) or 'playback=PCM_READY' not in status:
            raise RuntimeError('当前固件的喇叭播放尚未就绪，停止测试。')
        print('这是实物喇叭播放测试：问题从电脑串口输入，麦克风识别尚未接入。')
        if args.once:
            result = exchange(connection, args.once)
            if 'PLAY_END rc=ESP_OK' not in result:
                raise RuntimeError('播放驱动未报告完成')
            return
        choices = {'1':'你是谁', '2':'你的耳朵会发光吗', '3':'为什么天空是蓝色的',
                   '4':'我不想知道你是谁', '5':'@play:boot'}
        while True:
            print('\n1 自我介绍  2 耳朵  3 未收录问题  4 否定表达  5 重播介绍  0 退出')
            choice = input('选择后按回车：').strip()
            if choice == '0':
                break
            if choice not in choices:
                continue
            exchange(connection, choices[choice])
    finally:
        connection.close()


if __name__ == '__main__':
    main()