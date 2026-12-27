# ba_meta require api 9
"""Chat Buttons 11: eleven command buttons beside the party chat window."""

from __future__ import annotations

import weakref
from functools import partial

import babase
import bauiv1 as bui
import bascenev1 as bs
import bauiv1lib.party

CONFIG_KEY = 'Chat Buttons 11'

# (icon, button name, default command sent to the server)
BUTTONS = [
    ('🔮', 'Sh', 'sh'),
    ('⚡️', 'Sp', 'sp'),
    ('❄️', 'Fr', 'fr'),
    ('💧', 'U', 'u'),
    ('♻️', 'H', 'h'),
    ('☠️', 'Cu', 'cu'),
    ('❤️', 'Hug', 'hug'),
    ('✈️', 'Fl', 'fl'),
    ('☄️', 'B3', 'b3'),
    ('🌀', 'Bi', 'bi'),
    ('🥎', 'Bs', 'bs'),
]

# Commands we sent and are waiting to see come back: [command, time].
_pending: list[list] = []
# Our own chat name(s), learned from those echoes.
_my_names: set[str] = set()


def _settings() -> dict:
    cfg = bui.app.config.get(CONFIG_KEY)
    cfg = cfg if isinstance(cfg, dict) else {}

    def _list(key: str, default: list[str]) -> list[str]:
        val = cfg.get(key)
        if isinstance(val, list) and len(val) == len(BUTTONS):
            return [str(v) for v in val]
        return default

    return {
        'commands': _list('commands', [b[2] for b in BUTTONS]),
        'texts': _list('texts', [''] * len(BUTTONS)),
        'send_text': bool(cfg.get('send_text', False)),
    }


def _send_button(index: int) -> None:
    data = _settings()
    command = data['commands'][index].strip()
    if not command:
        return
    _pending.append([command.lower(), bui.apptime()])
    bs.chatmessage(command)

    # Optional: also send the pretty sentence so that everyone sees it.
    text = data['texts'][index].strip()
    if data['send_text'] and text:
        bui.apptimer(0.7, partial(bs.chatmessage, text))


def _pretty(msg: str) -> str:
    """Swap our own command for the custom sentence (on our screen only)."""
    name, sep, body = msg.partition(': ')
    if not sep:
        return msg
    command = body.strip().lower()
    data = _settings()
    texts = {
        c.strip().lower(): t.strip()
        for c, t in zip(data['commands'], data['texts'])
        if c.strip() and t.strip()
    }
    if command not in texts:
        return msg

    if name not in _my_names:
        now = bui.apptime()
        _pending[:] = [p for p in _pending if now - p[1] < 15.0]
        for item in _pending:
            if item[0] == command:
                _pending.remove(item)
                _my_names.add(name)
                break
        else:
            return msg  # Somebody else typed it; leave it alone.

    return f'{name}: {texts[command]}'


class ButtonsPartyWindow(bauiv1lib.party.PartyWindow):
    """The normal party window plus our buttons on the left."""

    def __init__(self, *args, **kwargs):
        # Note the size/scale/offset the game gives its window, so our
        # layout stays right across game versions and screen types.
        info: dict = {}
        original = bui.containerwidget

        def spy(*a, **kw):
            if not info and 'edit' not in kw and 'stack_offset' in kw:
                info.update(kw)
            return original(*a, **kw)

        bui.containerwidget = spy
        try:
            super().__init__(*args, **kwargs)
        finally:
            bui.containerwidget = original

        if info:
            self._cb_build(info)

    def _cb_build(self, info: dict) -> None:
        try:
            screen_w, screen_h = bui.get_virtual_screen_size()
        except Exception:
            screen_w, screen_h = 1280.0, 720.0

        width, height = info['size']
        scale = info.get('scale', 1.0)
        off_x, off_y = info.get('stack_offset', (0, 0))

        # Bottom-left corner of the chat window in screen units.
        left = (screen_w - width * scale) * 0.5 + off_x
        bottom = (screen_h - height * scale) * 0.5 + off_y

        def add(x, y, w, h, label, call, color, text_scale):
            # x, y, w, h are in screen units; convert to window units.
            bui.buttonwidget(
                parent=self._root_widget,
                position=((x - left) / scale, (y - bottom) / scale),
                size=(w / scale, h / scale),
                label=label,
                on_activate_call=call,
                color=color,
                textcolor=(1, 1, 1),
                button_type='square',
                text_scale=text_scale / scale,
                autoselect=True,
                enable_sound=True,
            )

        # Two columns, six rows, kept clear of the chat window.
        margin, gap = 18.0, 10.0
        free_w = left - margin * 2
        btn_w = min(175.0, (free_w - gap) / 2)
        top = screen_h - 95.0  # Room for the settings button.
        btn_h = min(92.0, (top - 25.0 - gap * 5) / 6)

        for i, (icon, name, _cmd) in enumerate(BUTTONS):
            col, row = i % 2, i // 2
            add(
                margin + col * (btn_w + gap),
                top - (row + 1) * btn_h - row * gap,
                btn_w,
                btn_h,
                f'{icon} {name}',
                partial(_send_button, i),
                (0.35, 0.25, 0.6),
                1.3,
            )

        add(
            margin,
            screen_h - 80.0,
            60.0,
            55.0,
            '⚙️',
            partial(_open_settings, weakref.ref(self)),
            (0.25, 0.45, 0.55),
            1.3,
        )

    def _add_msg(self, msg: str, *args, **kwargs) -> None:
        super()._add_msg(_pretty(msg), *args, **kwargs)


def _open_settings(window_ref) -> None:
    window = window_ref()
    if window is not None:
        window.close()
    SettingsWindow()


class SettingsWindow:
    """Edit the command and the displayed sentence of every button."""

    def __init__(self) -> None:
        data = _settings()
        self._send_text = data['send_text']
        width, height, row_h = 720.0, 500.0, 55.0
        small = bui.app.ui_v1.uiscale is bui.UIScale.SMALL

        self._root = bui.containerwidget(
            parent=bui.get_special_widget('overlay_stack'),
            size=(width, height),
            scale=1.25 if small else 1.0,
            color=(0.3, 0.25, 0.45),
            transition='in_scale',
        )
        back = bui.buttonwidget(
            parent=self._root,
            position=(30, height - 65),
            size=(100, 45),
            label='Cancel',
            on_activate_call=self._close,
            autoselect=True,
        )
        bui.containerwidget(edit=self._root, cancel_button=back)
        bui.buttonwidget(
            parent=self._root,
            position=(width - 130, height - 65),
            size=(100, 45),
            label='Save',
            color=(0.3, 0.7, 0.3),
            on_activate_call=self._save,
            autoselect=True,
        )
        bui.textwidget(
            parent=self._root,
            position=(width * 0.5, height - 42),
            size=(0, 0),
            text='Chat Buttons Settings',
            h_align='center',
            v_align='center',
            maxwidth=380,
        )
        for x, label in ((125, 'Command'), (450, 'Display text')):
            bui.textwidget(
                parent=self._root,
                position=(x, height - 90),
                size=(0, 0),
                text=label,
                scale=0.7,
                h_align='center',
                v_align='center',
                color=(0.8, 0.9, 1.0),
            )

        scroll = bui.scrollwidget(
            parent=self._root,
            position=(30, 75),
            size=(width - 60, height - 180),
        )
        inner_h = row_h * len(BUTTONS) + 10
        inner = bui.containerwidget(
            parent=scroll,
            size=(width - 75, inner_h),
            background=False,
        )

        self._command_fields = []
        self._text_fields = []
        for i, (icon, name, _cmd) in enumerate(BUTTONS):
            y = inner_h - (i + 1) * row_h
            bui.textwidget(
                parent=inner,
                position=(10, y + 22),
                size=(0, 0),
                text=f'{icon} {name}',
                h_align='left',
                v_align='center',
                scale=0.8,
                maxwidth=65,
            )
            for fields, x, w, value in (
                (self._command_fields, 80, 95, data['commands'][i]),
                (self._text_fields, 195, 440, data['texts'][i]),
            ):
                fields.append(
                    bui.textwidget(
                        parent=inner,
                        position=(x, y),
                        size=(w, 45),
                        text=value,
                        editable=True,
                        maxwidth=w - 15,
                        max_chars=90,
                        v_align='center',
                        autoselect=True,
                    )
                )

        bui.checkboxwidget(
            parent=self._root,
            position=(60, 25),
            size=(600, 35),
            text='Also send the text to chat (everyone sees it)',
            value=self._send_text,
            on_value_change_call=self._set_send_text,
            maxwidth=540,
            autoselect=True,
        )

    def _set_send_text(self, value: bool) -> None:
        self._send_text = value

    def _save(self) -> None:
        def read(fields):
            return [str(bui.textwidget(query=f)).strip() for f in fields]

        cfg = bui.app.config
        cfg[CONFIG_KEY] = {
            'commands': read(self._command_fields),
            'texts': read(self._text_fields),
            'send_text': self._send_text,
        }
        cfg.commit()
        bui.screenmessage('Saved', color=(0, 1, 0))
        self._close()

    def _close(self) -> None:
        if self._root:
            bui.containerwidget(edit=self._root, transition='out_scale')


# ba_meta export babase.Plugin
class ChatButtons11(babase.Plugin):
    """Swaps in our party window when the game starts."""

    def on_app_running(self) -> None:
        bauiv1lib.party.PartyWindow = ButtonsPartyWindow
