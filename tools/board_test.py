"""Only speak through the dedicated A944 board. Never resets or flashes any device."""
from pathlib import Path
import argparse
import re
import time

ALLOWED = '44B176A4A944'
PROTECTED = '68EE8F607738'


def mac_key(value):
    return re.sub('[^0-9A-F]', '', (value or '').upper())


def select_port(ports):
    matches = [p for p in ports if mac_key(p.serial_number) == ALLOWED]
    if len(matches) != 1:
        raise RuntimeError('未找到唯一的专用板 A944；不会尝试其他串口。')
    port = matches[0]
    if port.device.upper() == 'COM17' or mac_key(port.serial_number) == PROTECTED:
        raise RuntimeError('受保护的 Harness 端口，拒绝打开。请重新核对板子归属。')
    return port.device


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
    args = parser.parse_args()
    port = select_port(list_ports.comports())
    print(f'仅打开新方向专用板 {port} / 44:B1:76:A4:A9:44；不复位、不烧录。')
    connection = serial.Serial(port=None, baudrate=115200, timeout=0.2, write_timeout=2)
    connection.dtr = False
    connection.rts = False
    connection.port = port
    try:
        connection.open()
        status = exchange(connection, '@status', 5)
        if args.once == '@status':
            return
        if 'version=0.2.0' not in status or 'playback=PCM_READY' not in status:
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
