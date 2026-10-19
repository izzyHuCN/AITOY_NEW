"""Offline desktop acceptance tool. No serial, ASR, cloud, or flashing."""
from pathlib import Path
import os
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.packs import Bundle
from hybrid.router import Router


def load_router():
    public = serialization.load_pem_public_key((ROOT / 'demo/publisher.pub').read_bytes())
    return Router(Bundle(ROOT / 'demo/factory', public, 'rabbit_r26', 'zh'))


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox
    router = load_router()
    window = tk.Tk()
    window.title('中文兔子 · 本地问答框架测试')
    window.geometry('760x510')
    frame = ttk.Frame(window, padding=20)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='中文兔子本地问答', font=('Microsoft YaHei', 18)).pack(anchor='w')
    ttk.Label(frame, text='电脑文字测试｜不联网、不收费、不占用任何板子串口').pack(anchor='w', pady=8)
    question = tk.StringVar(value='你是谁')
    entry = ttk.Entry(frame, textvariable=question, font=('Microsoft YaHei', 12))
    entry.pack(fill='x', pady=8)
    output = tk.Text(frame, height=11, wrap='word', font=('Microsoft YaHei', 11))
    last = [None]

    def ask(*_):
        try:
            result = router.ask(question.get(), uuid.uuid4().hex)
            last[0] = result
            route = {'A_LOCAL': '本地命中', 'A_FALLBACK': '本地兜底'}.get(result.route, result.route)
            text = (f'结果：{route}（{result.route}）\n回答：{result.text}\n\n'
                    f'回答编号：{result.answer_id}\n录音编号：{result.audio_id}\n'
                    f'匹配分数：{result.score} / 1000\n\n'
                    '试听由电脑播放已有录音；这不代表板端麦克风或喇叭已经接入。')
            output.configure(state='normal')
            output.delete('1.0', 'end')
            output.insert('end', text)
            output.configure(state='disabled')
        except Exception as exc:
            messagebox.showerror('测试失败', str(exc))

    buttons = ttk.Frame(frame)
    buttons.pack(fill='x', pady=6)
    ttk.Button(buttons, text='测试这个问题', command=ask).pack(side='left')

    def play():
        if last[0] is None:
            ask()
        if last[0] is None:
            return
        try:
            data = router.bundle.audio(last[0].audio_id)
            path = ROOT / 'state/last-answer.ogg'
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            os.startfile(str(path))
        except Exception as exc:
            messagebox.showerror('试听失败', f'{exc}\n录音可从 state/last-answer.ogg 手动打开。')

    ttk.Button(buttons, text='在电脑上试听录音', command=play).pack(side='left', padx=12)
    samples = ttk.Frame(frame)
    samples.pack(fill='x', pady=8)
    for text in ('你是谁', '你的耳朵会发光吗', '为什么天空是蓝色的', '我不想知道你是谁'):
        def choose(value=text):
            question.set(value)
            ask()
        ttk.Button(samples, text=text, command=choose).pack(side='left', padx=2)
    output.pack(fill='both', expand=True, pady=8)
    ttk.Label(frame, text='样例仅含 7 个回答意图。兜底代表未答中，不算知识覆盖成功。').pack(anchor='w')
    entry.bind('<Return>', ask)
    entry.focus_set()
    ask()
    if '--smoke' in sys.argv:
        window.after(300, window.destroy)
    window.mainloop()


if __name__ == '__main__':
    main()
