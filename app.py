import sys
import os
import json
import copy
import ctypes
import subprocess
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QObject, Signal, QTime
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QSystemTrayIcon, QMenu, QScrollArea, QFrame,
)
from qfluentwidgets import (
    FluentWindow, FluentIcon as FIF, NavigationItemPosition,
    setTheme, Theme, setThemeColor, CardWidget, TitleLabel,
    BodyLabel, StrongBodyLabel, CaptionLabel, Slider, SwitchButton,
    PrimaryPushButton, PushButton, SpinBox, TimeEdit, ComboBox, CheckBox,
    ListWidget, LineEdit, InfoBar, InfoBarPosition, MessageBox,
)

# ---------- CONFIG ----------
ACCENT = "#f5a524"
MUTED = "#8a8f9c"
MAX_PRESET_NAME = 40

BLUE_ON = "blue:on"    # internal keys, so saved schedules survive a language change
BLUE_OFF = "blue:off"

# VESA MCCS VCP codes
BRIGHTNESS = 0x10
CONTRAST = 0x12
RED_GAIN = 0x16
GREEN_GAIN = 0x18
BLUE_GAIN = 0x1A
COLOR_PRESET = 0x14
COLOR_TEMP = 0x0C
INPUT_SELECT = 0x60
SCALING = 0x86
DISPLAY_MODE = 0xDC
OSD = 0xCA
OSD_LANGUAGE = 0xCC
SPEAKER_VOLUME = 0x62
AUDIO_MUTE = 0x8D
POWER_MODE = 0xD6
RESTORE_FACTORY = 0x04
RESTORE_LUM_CONTRAST = 0x05
RESTORE_COLOR = 0x08
CONTROLLER_ID = 0xC8

# Built-in preset names are stored as-is, and shown with a translated label.
PRESET_LABELS = {"Dia": ("Day", "Dia"), "Noite": ("Night", "Noite"), "Filme": ("Movie", "Filme")}

INFO_CONTROLS = [
    (0x02, "new_ctrl"), (0x52, "active_ctrl"), (0xAC, "hfreq"), (0xAE, "vfreq"),
    (0xB2, "subpixel"), (0xB6, "tech"), (0xC6, "app_key"), (0xDF, "vcp_ver"),
    (0xED, "mfr_ed"), (0xFF, "mfr_ff"),
]

DAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "pt": ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"],
}

# Every user-facing string: key -> (English, Português)
T = {
    "app_title": ("Monitor Control", "Controle do Monitor"),
    "nav_panel": ("Panel", "Painel"),
    "nav_color": ("Color", "Cor"),
    "nav_display": ("Display", "Tela"),
    "nav_audio": ("Audio", "Áudio"),
    "nav_presets": ("Presets", "Modos"),
    "nav_schedule": ("Schedule", "Agenda"),
    "nav_advanced": ("Advanced", "Avançado"),
    "nav_settings": ("Settings", "Configurações"),
    "tray_open": ("Open panel", "Abrir painel"),
    "tray_blue": ("Blue light filter", "Filtro de luz azul"),
    "tray_quit": ("Quit", "Sair"),
    "monitor": ("Monitor", "Monitor"),
    "refresh": ("Refresh", "Atualizar"),
    "searching": ("Searching...", "Procurando..."),
    "no_monitors_combo": ("No DDC/CI monitors found", "Nenhum monitor DDC/CI encontrado"),
    "no_monitors_msg": (
        "No DDC/CI monitors found. Check that DDC/CI is on in the monitor menu.",
        "Nenhum monitor DDC/CI encontrado. Verifique se o DDC/CI está ativado no menu do monitor."),
    "read_fail": ("Couldn't read values from this monitor. Setting them may still work.",
                  "Não foi possível ler os valores deste monitor. Ajustar ainda pode funcionar."),
    "loaded": ("Loaded current monitor values", "Valores atuais do monitor carregados"),
    "set_fail": ("The monitor didn't accept that setting", "O monitor não aceitou essa configuração"),
    "brightness": ("Brightness", "Brilho"),
    "contrast": ("Contrast", "Contraste"),
    "warmth": ("Warmth", "Intensidade"),
    "warmth_hint": ("Strength of the blue light filter", "Intensidade do filtro de luz azul"),
    "blue_filter": ("Blue light filter", "Filtro de luz azul"),
    "blue_on_msg": ("Blue light filter on", "Filtro de luz azul ligado"),
    "blue_off_msg": ("Blue light filter off", "Filtro de luz azul desligado"),
    "blue_reject": ("Windows rejected the color change on this display",
                    "O Windows recusou a mudança de cor neste monitor"),
    "blue_on_action": ("Blue light on", "Luz azul ligada"),
    "blue_off_action": ("Blue light off", "Luz azul desligada"),
    "preset_applied": ("Preset '{name}' applied", "Modo '{name}' aplicado"),
    "preset_saved": ("Preset '{name}' saved", "Modo '{name}' salvo"),
    "preset_added": ("Preset '{name}' added", "Modo '{name}' adicionado"),
    "preset_exists": ("A preset with that name already exists", "Já existe um modo com esse nome"),
    "preset_name_empty": ("Type a name for the preset", "Digite um nome para o modo"),
    "preset_invalid": ("That name can't be used", "Esse nome não pode ser usado"),
    "preset_deleted": ("Preset '{name}' deleted", "Modo '{name}' excluído"),
    "presets_title": ("Presets", "Modos"),
    "presets_hint": ("Each mode sets brightness and contrast. Edit the values and press Save.",
                     "Cada modo define brilho e contraste. Edite os valores e clique em Salvar."),
    "add_preset": ("Add a new mode", "Adicionar novo modo"),
    "name": ("Name", "Nome"),
    "add": ("Add", "Adicionar"),
    "save": ("Save", "Salvar"),
    "delete": ("Delete", "Excluir"),
    "color_title": ("Color", "Cor"),
    "red_gain": ("Red gain", "Ganho de vermelho"),
    "green_gain": ("Green gain", "Ganho de verde"),
    "blue_gain": ("Blue gain", "Ganho de azul"),
    "gain_hint": ("Gains change the color of the picture directly on the monitor",
                  "Os ganhos mudam a cor da imagem diretamente no monitor"),
    "color_preset": ("Color preset", "Predefinição de cor"),
    "native": ("Native", "Nativo"),
    "user_n": ("User {n}", "Usuário {n}"),
    "color_temp": ("Color temperature request", "Pedido de temperatura de cor"),
    "color_temp_hint": ("Only works on monitors that support it",
                        "Só funciona em monitores que suportam"),
    "restore": ("Restore", "Restaurar"),
    "restore_color": ("Restore color defaults", "Restaurar cores padrão"),
    "restore_color_hint": ("Resets the color settings to factory values.",
                           "Redefine as cores para os valores de fábrica."),
    "restore_color_q": ("Reset the color settings to factory values?",
                        "Redefinir as cores para os valores de fábrica?"),
    "display_title": ("Display", "Tela"),
    "input_source": ("Input source", "Fonte de entrada"),
    "input_hint": ("Switching input can leave the screen blank if nothing is sent to that input",
                   "Trocar a entrada pode deixar a tela preta se nada for enviado a ela"),
    "scaling": ("Display scaling", "Escala de exibição"),
    "scaling_hint": ("Mode names depend on your monitor. Try each one to see what it does",
                     "Os nomes dependem do monitor. Teste cada um para ver o efeito"),
    "display_mode": ("Display mode", "Modo de imagem"),
    "display_mode_hint": ("Picture presets such as movie or gaming, depending on the monitor",
                          "Predefinições de imagem, como filme ou jogo, dependendo do monitor"),
    "osd": ("On-screen menu (OSD)", "Menu na tela (OSD)"),
    "osd_hint": ("Turn the monitor's on-screen menu on or off",
                 "Liga ou desliga o menu do monitor"),
    "osd_lang": ("OSD language", "Idioma do OSD"),
    "osd_lang_hint": ("Language numbers follow the monitor's own list",
                      "Os números seguem a lista do próprio monitor"),
    "default": ("Default", "Padrão"),
    "mode_n": ("Mode {n}", "Modo {n}"),
    "language_n": ("Language {n}", "Idioma {n}"),
    "value_n": ("Value {n}", "Valor {n}"),
    "audio_title": ("Audio", "Áudio"),
    "speaker_vol": ("Speaker volume", "Volume dos alto-falantes"),
    "speaker_vol_hint": ("Only works if the monitor has built-in speakers",
                         "Só funciona se o monitor tiver alto-falantes"),
    "speakers_on": ("Speakers on", "Alto-falantes ligados"),
    "speakers_hint": ("Off mutes the monitor's speakers",
                      "Desligado silencia os alto-falantes"),
    "schedule_title": ("Schedule", "Agenda"),
    "schedule_hint": ("Run an action at a set time on the days you choose",
                      "Executa uma ação em um horário, nos dias escolhidos"),
    "add_rule": ("Add rule", "Adicionar regra"),
    "remove_selected": ("Remove selected", "Remover selecionado"),
    "pick_day": ("Pick at least one day", "Escolha pelo menos um dia"),
    "rule_added": ("Rule added: {t}", "Regra adicionada: {t}"),
    "select_rule": ("Select a rule to remove", "Selecione uma regra para remover"),
    "every_day": ("Every day", "Todos os dias"),
    "weekdays": ("Weekdays", "Dias úteis"),
    "weekends": ("Weekends", "Fins de semana"),
    "advanced_title": ("Advanced", "Avançado"),
    "advanced_hint": ("Power, factory resets, and monitor information",
                      "Energia, restauração de fábrica e informações do monitor"),
    "turn_on": ("Turn monitor on", "Ligar o monitor"),
    "turn_on_hint": ("Wakes the monitor over DDC/CI.", "Acorda o monitor via DDC/CI."),
    "turn_on_btn": ("Turn on", "Ligar"),
    "sleep": ("Put monitor to sleep", "Colocar o monitor para dormir"),
    "sleep_hint": ("Some monitors can't be woken from software. You may need the power button.",
                   "Alguns monitores não acordam por software. Talvez precise do botão de energia."),
    "sleep_btn": ("Sleep", "Dormir"),
    "sleep_q": ("Put the monitor to sleep now?", "Colocar o monitor para dormir agora?"),
    "power_mode": ("Power mode", "Modo de energia"),
    "ctrl_id": ("Display controller ID", "ID do controlador"),
    "ctrl_id_hint": ("Manufacturer-specific. Leave it alone unless you know what it does.",
                     "Específico do fabricante. Não mexa, a menos que saiba o que faz."),
    "factory": ("Restore factory defaults", "Restaurar padrões de fábrica"),
    "factory_hint": ("Resets every monitor setting to factory values.",
                     "Redefine todas as configurações do monitor."),
    "factory_q": ("This resets all monitor settings. Continue?",
                  "Isso redefine todas as configurações do monitor. Continuar?"),
    "lum_reset": ("Restore brightness and contrast", "Restaurar brilho e contraste"),
    "lum_hint": ("Resets only brightness and contrast.", "Redefine somente brilho e contraste."),
    "lum_q": ("Reset brightness and contrast?", "Redefinir brilho e contraste?"),
    "info_title": ("Monitor information", "Informações do monitor"),
    "not_available": ("Not available", "Indisponível"),
    "new_ctrl": ("New control value", "Novo valor de controle"),
    "active_ctrl": ("Active control", "Controle ativo"),
    "hfreq": ("Horizontal frequency", "Frequência horizontal"),
    "vfreq": ("Vertical frequency", "Frequência vertical"),
    "subpixel": ("Flat panel sub-pixel layout", "Layout de subpixels"),
    "tech": ("Display technology type", "Tipo de tecnologia do painel"),
    "app_key": ("Application enable key", "Chave de ativação"),
    "vcp_ver": ("VCP version", "Versão VCP"),
    "mfr_ed": ("Manufacturer specific (ED)", "Específico do fabricante (ED)"),
    "mfr_ff": ("Manufacturer specific (FF)", "Específico do fabricante (FF)"),
    "settings_title": ("Settings", "Configurações"),
    "startup": ("Start with Windows", "Iniciar com o Windows"),
    "startup_hint": ("Starts the app minimized to the tray when you log in.",
                     "Abre o app minimizado na bandeja ao fazer login."),
    "startup_saved": ("Startup setting saved", "Configuração de inicialização salva"),
    "startup_fail": ("Couldn't change the startup shortcut",
                     "Não foi possível alterar o atalho de inicialização"),
    "min_open": ("Start minimized to tray when opened", "Abrir minimizado na bandeja"),
    "language": ("Language", "Idioma"),
    "language_hint": ("The app restarts to apply the change.", "O app reinicia para aplicar a mudança."),
    "language_apply": ("Restarting to apply the language...", "Reiniciando para aplicar o idioma..."),
}

DEFAULT_CONFIG = {
    "language": "pt",
    "presets": {
        "Dia": {"brightness": 100, "contrast": 50},
        "Noite": {"brightness": 30, "contrast": 40},
        "Filme": {"brightness": 45, "contrast": 60},
    },
    "schedule": [],  # {"time": "07:30", "action": "Dia", "days": [0..6]} (0 = Monday)
    "blue_strength": 60,
    "start_minimized": False,
}

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "MonitorControl")
CONFIG_FILE = os.path.join(APP_DIR, "config.json")
STARTUP_LNK = os.path.join(
    os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu",
    "Programs", "Startup", "MonitorControl.lnk",
)

OLD_BLUE_ACTIONS = {"Blue light on": BLUE_ON, "Blue light off": BLUE_OFF}


def is_valid_preset_name(name):
    """Names must be short, non-empty text, and can't clash with internal action keys."""
    return (
        isinstance(name, str)
        and 0 < len(name.strip()) <= MAX_PRESET_NAME
        and not name.startswith("blue:")
    )


def clamp_percent(value, default):
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return default


def clean_config(raw):
    """Rebuild the config from whatever is in the file, dropping anything invalid."""
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return cfg

    cfg["language"] = raw.get("language") if raw.get("language") in ("en", "pt") else "pt"
    cfg["blue_strength"] = clamp_percent(raw.get("blue_strength"), 60)
    cfg["start_minimized"] = bool(raw.get("start_minimized", False))

    presets = {}
    raw_presets = raw.get("presets")
    if isinstance(raw_presets, dict):
        for name, p in raw_presets.items():
            if not is_valid_preset_name(name) or not isinstance(p, dict):
                continue
            presets[name] = {
                "brightness": clamp_percent(p.get("brightness"), 50),
                "contrast": clamp_percent(p.get("contrast"), 50),
            }
    cfg["presets"] = presets or copy.deepcopy(DEFAULT_CONFIG["presets"])

    valid_actions = set(cfg["presets"]) | {BLUE_ON, BLUE_OFF}
    schedule = []
    raw_schedule = raw.get("schedule")
    if isinstance(raw_schedule, list):
        for rule in raw_schedule:
            if not isinstance(rule, dict):
                continue
            t = rule.get("time")
            action = OLD_BLUE_ACTIONS.get(rule.get("action"), rule.get("action"))
            try:
                t = datetime.strptime(t, "%H:%M").strftime("%H:%M")
            except (TypeError, ValueError):
                continue
            if action not in valid_actions:
                continue
            days = rule.get("days", list(range(7)))
            if not isinstance(days, list):
                continue
            days = sorted({d for d in days if isinstance(d, int) and 0 <= d <= 6})
            if not days:
                continue
            schedule.append({"time": t, "action": action, "days": days})
    cfg["schedule"] = sorted(schedule, key=lambda r: r["time"])
    return cfg


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        raw = {}
    return clean_config(raw)


def save_config():
    os.makedirs(APP_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


config = load_config()
LANG = config.get("language", "pt")
LI = 0 if LANG == "en" else 1  # index into the (English, Portuguese) tuples


def tr(key, **kw):
    text = T[key][LI]
    return text.format(**kw) if kw else text


def preset_label(name):
    if name in PRESET_LABELS:
        return PRESET_LABELS[name][LI]
    return name


def action_label(action):
    if action == BLUE_ON:
        return tr("blue_on_action")
    if action == BLUE_OFF:
        return tr("blue_off_action")
    return preset_label(action)


# Runs every monitor command one at a time, off the UI thread.
DDC = ThreadPoolExecutor(max_workers=1)


# ---------- MONITOR (DDC/CI via dxva2.dll) ----------
user32 = ctypes.WinDLL("user32", use_last_error=True)
dxva2 = ctypes.WinDLL("dxva2", use_last_error=True)


class PHYSICAL_MONITOR(ctypes.Structure):
    _fields_ = [
        ("hPhysicalMonitor", wintypes.HANDLE),
        ("szPhysicalMonitorDescription", wintypes.WCHAR * 128),
    ]


MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
    ctypes.POINTER(wintypes.RECT), wintypes.LPARAM,
)

user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC, ctypes.POINTER(wintypes.RECT), MONITORENUMPROC, wintypes.LPARAM,
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL

dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
]
dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL

dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR),
]
dxva2.GetPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL

dxva2.GetVCPFeatureAndVCPFeatureReply.argtypes = [
    wintypes.HANDLE, ctypes.c_ubyte, ctypes.c_void_p,
    ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
]
dxva2.GetVCPFeatureAndVCPFeatureReply.restype = wintypes.BOOL

dxva2.SetVCPFeature.argtypes = [wintypes.HANDLE, ctypes.c_ubyte, wintypes.DWORD]
dxva2.SetVCPFeature.restype = wintypes.BOOL

dxva2.DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR)]
dxva2.DestroyPhysicalMonitors.restype = wintypes.BOOL


class PhysicalMonitors:
    """Opens every DDC/CI monitor on enter and closes the handles on exit."""

    def __enter__(self):
        hmonitors = []

        @MONITORENUMPROC
        def _collect(hmon, hdc, rect, data):
            hmonitors.append(hmon)
            return 1

        user32.EnumDisplayMonitors(None, None, _collect, 0)
        self._groups = []
        self.items = []  # list of (description, handle)
        for hmon in hmonitors:
            count = wintypes.DWORD()
            if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(count)):
                continue
            if count.value == 0:
                continue
            arr = (PHYSICAL_MONITOR * count.value)()
            if not dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, count.value, arr):
                continue
            self._groups.append((count.value, arr))
            for pm in arr:
                self.items.append((pm.szPhysicalMonitorDescription, pm.hPhysicalMonitor))
        return self.items

    def __exit__(self, *exc):
        for count, arr in self._groups:
            dxva2.DestroyPhysicalMonitors(count, arr)
        return False


def list_monitor_names():
    with PhysicalMonitors() as items:
        return [f"{i + 1}. {desc or 'Monitor'}" for i, (desc, _) in enumerate(items)]


def read_vcp_codes(index, codes):
    """Return {code: (current, max) or None} for the monitor at index."""
    out = {}
    with PhysicalMonitors() as items:
        if index >= len(items):
            return out
        handle = items[index][1]
        for code in codes:
            cur = wintypes.DWORD()
            mx = wintypes.DWORD()
            ok = dxva2.GetVCPFeatureAndVCPFeatureReply(
                handle, code, None, ctypes.byref(cur), ctypes.byref(mx))
            out[code] = (cur.value, mx.value) if ok else None
    return out


def set_vcp(index, code, value):
    with PhysicalMonitors() as items:
        if index >= len(items):
            return False
        return bool(dxva2.SetVCPFeature(items[index][1], code, int(value)))


# ---------- BLUE LIGHT FILTER ----------
# Uses the display gamma ramp (same mechanism as f.lux).
def set_gamma(r, g, b):
    """Scale the red, green, and blue channels. 1.0 is normal."""
    ramp = ((ctypes.c_ushort * 256) * 3)()
    for i in range(256):
        ramp[0][i] = min(65535, int(i * 257 * r))
        ramp[1][i] = min(65535, int(i * 257 * g))
        ramp[2][i] = min(65535, int(i * 257 * b))
    hdc = ctypes.windll.user32.GetDC(None)
    try:
        return bool(ctypes.windll.gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp)))
    finally:
        ctypes.windll.user32.ReleaseDC(None, hdc)


def warm_rgb(strength):
    """Strength 0 to 100. 100 gives the warmest tint."""
    s = strength / 100
    return (1.0, 1.0 - 0.10 * s, 1.0 - 0.35 * s)


# ---------- STARTUP ----------
def set_start_with_windows(enable):
    if not enable:
        try:
            if os.path.exists(STARTUP_LNK):
                os.remove(STARTUP_LNK)
            return True
        except OSError:
            return False

    if getattr(sys, "frozen", False):
        target, args = sys.executable, "--minimized"
    else:
        target = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.exists(target):
            target = sys.executable
        args = f'"{os.path.abspath(__file__)}" --minimized'

    # Paths are passed as environment variables instead of being pasted into the
    # PowerShell command, so apostrophes or quotes in a path can't break the command.
    env = os.environ.copy()
    env["MC_LNK"] = STARTUP_LNK
    env["MC_TARGET"] = target
    env["MC_ARGS"] = args
    env["MC_WD"] = os.path.dirname(target)
    ps = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:MC_LNK); "
        "$s.TargetPath = $env:MC_TARGET; "
        "$s.Arguments = $env:MC_ARGS; "
        "$s.WorkingDirectory = $env:MC_WD; "
        "$s.Save()"
    )
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return r.returncode == 0 and os.path.exists(STARTUP_LNK)


def days_label(days):
    days = sorted(days)
    if days == list(range(7)):
        return tr("every_day")
    if days == list(range(5)):
        return tr("weekdays")
    if days == [5, 6]:
        return tr("weekends")
    return ", ".join(DAYS[LANG][d] for d in days)


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()


# ---------- THREAD BRIDGE ----------
class Bridge(QObject):
    monitors = Signal(object)    # list of monitor names
    values = Signal(object)      # {code: (current, max) or None}
    message = Signal(str, bool)  # text, ok


# ---------- PAGE HELPERS ----------
class Page(QWidget):
    """Plain page, used where a scroll area would get in the way."""

    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(28, 24, 28, 20)
        self.layout_.setSpacing(14)


class ScrollPage(QScrollArea):
    """Scrollable page for tabs with many controls."""

    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("background: transparent;")
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        self.layout_ = QVBoxLayout(body)
        self.layout_.setContentsMargins(28, 24, 28, 20)
        self.layout_.setSpacing(14)
        self.setWidget(body)


def card_layout(parent_layout):
    card = CardWidget()
    inner = QVBoxLayout(card)
    inner.setContentsMargins(20, 16, 20, 16)
    inner.setSpacing(10)
    parent_layout.addWidget(card)
    return inner


def _card_base(card, title, hint):
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    head = QHBoxLayout()
    head.addWidget(StrongBodyLabel(title))
    head.addStretch(1)
    value_label = BodyLabel("—")
    value_label.setStyleSheet(f"color: {ACCENT};")
    head.addWidget(value_label)
    lay.addLayout(head)
    if hint:
        cap = CaptionLabel(hint)
        cap.setWordWrap(True)
        lay.addWidget(cap)
    return lay, value_label


def action_card(title, hint, button_text, on_click):
    card = CardWidget()
    row = QHBoxLayout(card)
    row.setContentsMargins(20, 14, 20, 14)
    text = QVBoxLayout()
    text.addWidget(StrongBodyLabel(title))
    if hint:
        cap = CaptionLabel(hint)
        cap.setWordWrap(True)
        text.addWidget(cap)
    row.addLayout(text, 1)
    btn = PushButton(button_text)
    btn.clicked.connect(on_click)
    row.addWidget(btn)
    return card


# ---------- CONTROL WIDGETS ----------
class SliderControl(CardWidget):
    def __init__(self, title, code, on_change, hint=None, suffix="%", initial=0):
        super().__init__()
        self.code = code
        self.on_change = on_change
        self.suffix = suffix
        lay, self.value_label = _card_base(self, title, hint)
        self.slider = Slider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(initial)
        self.slider.valueChanged.connect(self._changed)
        self.value_label.setText(f"{initial}{suffix}")
        lay.addWidget(self.slider)

    def _changed(self, v):
        self.value_label.setText(f"{v}{self.suffix}")
        if self.on_change:
            self.on_change(self.code, v)

    def set_from_monitor(self, r):
        if r is None:
            return
        cur, mx = r
        self.slider.blockSignals(True)
        if mx > 0:
            self.slider.setRange(0, max(mx, cur))
        self.slider.setValue(cur)
        self.slider.blockSignals(False)
        self.value_label.setText(f"{cur}{self.suffix}")


class ComboControl(CardWidget):
    def __init__(self, title, code, options, on_change, hint=None):
        super().__init__()
        self.code = code
        self.on_change = on_change
        self.options = list(options)
        lay, self.value_label = _card_base(self, title, hint)
        self.combo = ComboBox()
        self.combo.addItems([label for _, label in self.options])
        self.combo.currentIndexChanged.connect(self._changed)
        lay.addWidget(self.combo)

    def _changed(self, idx):
        if 0 <= idx < len(self.options):
            value, label = self.options[idx]
            self.value_label.setText(label)
            if self.on_change:
                self.on_change(self.code, value)

    def set_from_monitor(self, r):
        if r is None:
            return
        cur = r[0]
        if cur not in [v for v, _ in self.options]:
            self.options.append((cur, tr("value_n", n=cur)))
            self.combo.blockSignals(True)
            self.combo.addItem(tr("value_n", n=cur))
            self.combo.blockSignals(False)
        idx = [v for v, _ in self.options].index(cur)
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)
        self.value_label.setText(self.options[idx][1])


class SwitchControl(CardWidget):
    def __init__(self, title, code, on_value, off_value, on_change, hint=None):
        super().__init__()
        self.code = code
        self.on_value = on_value
        self.off_value = off_value
        self.on_change = on_change
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(StrongBodyLabel(title))
        head.addStretch(1)
        self.switch = SwitchButton()
        self.switch.checkedChanged.connect(self._changed)
        head.addWidget(self.switch)
        lay.addLayout(head)
        if hint:
            cap = CaptionLabel(hint)
            cap.setWordWrap(True)
            lay.addWidget(cap)

    def _changed(self, checked):
        if self.on_change:
            self.on_change(self.code, self.on_value if checked else self.off_value)

    def set_from_monitor(self, r):
        if r is None:
            return
        self.switch.blockSignals(True)
        self.switch.setChecked(r[0] == self.on_value)
        self.switch.blockSignals(False)


class ReadOnlyControl(CardWidget):
    def __init__(self, title, code, hint=None):
        super().__init__()
        self.code = code
        _, self.value_label = _card_base(self, title, hint)

    def set_from_monitor(self, r):
        self.value_label.setText(tr("not_available") if r is None else str(r[0]))


# ---------- MAIN WINDOW ----------
class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(600, 700)

        self.blue_on = False
        self.blue_action = None
        self.blue_switch = None
        self.monitor_index = 0
        self.monitor_names = []
        self.controls = {}  # code -> widget that reads/writes that VCP code
        self.pending = {}
        self.send_timers = {}
        self.fired = {}
        self.preset_spins = {}
        self.action_keys = []

        self.bridge = Bridge()
        self.bridge.monitors.connect(self.on_monitors)
        self.bridge.values.connect(self.on_values)
        self.bridge.message.connect(self.notify)

        self.addSubInterface(self.build_panel_page(), FIF.HOME, tr("nav_panel"))
        self.addSubInterface(self.build_color_page(), FIF.PALETTE, tr("nav_color"))
        self.addSubInterface(self.build_display_page(), FIF.ZOOM, tr("nav_display"))
        self.addSubInterface(self.build_audio_page(), FIF.VOLUME, tr("nav_audio"))
        self.addSubInterface(self.build_presets_page(), FIF.EDIT, tr("nav_presets"))
        self.addSubInterface(self.build_schedule_page(), FIF.DATE_TIME, tr("nav_schedule"))
        self.addSubInterface(self.build_advanced_page(), FIF.DEVELOPER_TOOLS, tr("nav_advanced"))
        self.addSubInterface(self.build_settings_page(), FIF.SETTING, tr("nav_settings"),
                             NavigationItemPosition.BOTTOM)

        self._build_tray()
        self.sync_blue_ui()
        self.refresh_action_combo()
        self.refresh_schedule_list()

        self.schedule_timer = QTimer(self)
        self.schedule_timer.timeout.connect(self.check_schedule)
        self.schedule_timer.start(15000)

        DDC.submit(self._job_monitors)

    # ----- helpers -----
    def reg(self, widget):
        self.controls[widget.code] = widget
        return widget

    def notify(self, text, ok=True):
        fn = InfoBar.success if ok else InfoBar.warning
        fn(title=tr("app_title"), content=text, orient=Qt.Orientation.Horizontal,
           isClosable=True, position=InfoBarPosition.TOP, duration=2500, parent=self)

    def set_check_silent(self, widget, state):
        widget.blockSignals(True)
        widget.setChecked(state)
        widget.blockSignals(False)

    # ----- worker jobs (run off the UI thread) -----
    def _job_monitors(self):
        self.bridge.monitors.emit(list_monitor_names())

    def _job_read(self, idx, codes):
        self.bridge.values.emit(read_vcp_codes(idx, codes))

    def _job_set(self, idx, code, value):
        if not set_vcp(idx, code, value):
            self.bridge.message.emit(tr("set_fail"), False)

    # ----- monitor selection and reads -----
    def on_monitors(self, names):
        self.monitor_names = names
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        if names:
            self.monitor_combo.addItems(names)
        else:
            self.monitor_combo.addItem(tr("no_monitors_combo"))
        self.monitor_combo.blockSignals(False)
        self.monitor_index = 0
        if names:
            self.reload_values()
        else:
            self.notify(tr("no_monitors_msg"), False)

    def on_monitor_changed(self, idx):
        if self.monitor_names and idx >= 0:
            self.monitor_index = idx
            self.reload_values()

    def reload_values(self):
        DDC.submit(self._job_read, self.monitor_index, list(self.controls.keys()))

    def on_values(self, results):
        if not any(v is not None for v in results.values()):
            self.notify(tr("read_fail"), False)
            return
        for code, widget in self.controls.items():
            widget.set_from_monitor(results.get(code))
        self.notify(tr("loaded"))

    # ----- sending values -----
    def queue_send(self, code, value):
        """Debounce slider movement so only the final value is sent."""
        self.pending[code] = value
        timer = self.send_timers.get(code)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(120)
            timer.timeout.connect(
                lambda c=code: DDC.submit(self._job_set, self.monitor_index, c, self.pending[c]))
            self.send_timers[code] = timer
        timer.start()

    def confirm_and_send(self, title, body, code, value):
        box = MessageBox(title, body, self)
        if box.exec():
            DDC.submit(self._job_set, self.monitor_index, code, value)

    # ----- Panel page -----
    def build_panel_page(self):
        page = ScrollPage("panel")
        page.layout_.addWidget(TitleLabel(tr("nav_panel")))

        mon_inner = card_layout(page.layout_)
        mon_inner.addWidget(StrongBodyLabel(tr("monitor")))
        row = QHBoxLayout()
        self.monitor_combo = ComboBox()
        self.monitor_combo.addItem(tr("searching"))
        self.monitor_combo.currentIndexChanged.connect(self.on_monitor_changed)
        refresh = PushButton(tr("refresh"))
        refresh.clicked.connect(lambda _=False: DDC.submit(self._job_monitors))
        row.addWidget(self.monitor_combo, 1)
        row.addWidget(refresh)
        mon_inner.addLayout(row)

        page.layout_.addWidget(self.reg(SliderControl(tr("brightness"), BRIGHTNESS, self.queue_send, initial=50)))
        page.layout_.addWidget(self.reg(SliderControl(tr("contrast"), CONTRAST, self.queue_send, initial=50)))

        self.preset_row = QGridLayout()
        page.layout_.addLayout(self.preset_row)
        self.refresh_preset_buttons()

        blue_inner = card_layout(page.layout_)
        blue_row = QHBoxLayout()
        blue_row.addWidget(StrongBodyLabel(tr("blue_filter")))
        blue_row.addStretch(1)
        self.blue_switch = SwitchButton()
        self.blue_switch.checkedChanged.connect(self.set_blue)
        blue_row.addWidget(self.blue_switch)
        blue_inner.addLayout(blue_row)

        page.layout_.addWidget(SliderControl(
            tr("warmth"), None, lambda _c, v: self.on_strength(v),
            hint=tr("warmth_hint"), initial=config["blue_strength"]))

        page.layout_.addStretch(1)
        return page

    def refresh_preset_buttons(self):
        clear_layout(self.preset_row)
        for i, name in enumerate(config["presets"]):
            btn = PushButton(preset_label(name))
            btn.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            self.preset_row.addWidget(btn, i // 3, i % 3)

    # ----- Color page -----
    def build_color_page(self):
        page = ScrollPage("color")
        page.layout_.addWidget(TitleLabel(tr("color_title")))
        page.layout_.addWidget(self.reg(SliderControl(tr("red_gain"), RED_GAIN, self.queue_send)))
        page.layout_.addWidget(self.reg(SliderControl(tr("green_gain"), GREEN_GAIN, self.queue_send)))
        page.layout_.addWidget(self.reg(SliderControl(
            tr("blue_gain"), BLUE_GAIN, self.queue_send, hint=tr("gain_hint"))))

        color_presets = [(1, "sRGB"), (2, tr("native"))] + [
            (v, tr("user_n", n=v - 10)) for v in range(11, 14)
        ] + [(v, f"{k}K") for v, k in [(3, 4000), (4, 5000), (5, 6500), (6, 7500),
                                       (7, 8200), (8, 9300), (9, 10000), (10, 11500)]]
        page.layout_.addWidget(self.reg(ComboControl(
            tr("color_preset"), COLOR_PRESET, color_presets, self.queue_send)))
        page.layout_.addWidget(self.reg(SliderControl(
            tr("color_temp"), COLOR_TEMP, self.queue_send, suffix="",
            hint=tr("color_temp_hint"))))
        page.layout_.addWidget(action_card(
            tr("restore_color"), tr("restore_color_hint"), tr("restore"),
            lambda _=False: self.confirm_and_send(
                tr("restore_color"), tr("restore_color_q"), RESTORE_COLOR, 1)))
        page.layout_.addStretch(1)
        return page

    # ----- Display page -----
    def build_display_page(self):
        page = ScrollPage("display")
        page.layout_.addWidget(TitleLabel(tr("display_title")))

        inputs = [(15, "DisplayPort 1"), (16, "DisplayPort 2"), (17, "HDMI 1"), (18, "HDMI 2")]
        page.layout_.addWidget(self.reg(ComboControl(
            tr("input_source"), INPUT_SELECT, inputs, self.queue_send, hint=tr("input_hint"))))

        scaling = [(v, tr("mode_n", n=v)) for v in [1, 2, 5, 11, 12, 13, 14, 15, 16, 17, 18, 19]]
        page.layout_.addWidget(self.reg(ComboControl(
            tr("scaling"), SCALING, scaling, self.queue_send, hint=tr("scaling_hint"))))

        display_modes = [(0, tr("default"))] + [(v, tr("mode_n", n=v)) for v in [11, 12, 13, 14, 15, 16]]
        page.layout_.addWidget(self.reg(ComboControl(
            tr("display_mode"), DISPLAY_MODE, display_modes, self.queue_send,
            hint=tr("display_mode_hint"))))
        page.layout_.addWidget(self.reg(SwitchControl(
            tr("osd"), OSD, 1, 2, self.queue_send, hint=tr("osd_hint"))))

        osd_langs = [(v, tr("language_n", n=v)) for v in
                     [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 13, 14, 18, 20, 22, 30]]
        page.layout_.addWidget(self.reg(ComboControl(
            tr("osd_lang"), OSD_LANGUAGE, osd_langs, self.queue_send, hint=tr("osd_lang_hint"))))
        page.layout_.addStretch(1)
        return page

    # ----- Audio page -----
    def build_audio_page(self):
        page = ScrollPage("audio")
        page.layout_.addWidget(TitleLabel(tr("audio_title")))
        page.layout_.addWidget(self.reg(SliderControl(
            tr("speaker_vol"), SPEAKER_VOLUME, self.queue_send, hint=tr("speaker_vol_hint"))))
        page.layout_.addWidget(self.reg(SwitchControl(
            tr("speakers_on"), AUDIO_MUTE, 2, 1, self.queue_send, hint=tr("speakers_hint"))))
        page.layout_.addStretch(1)
        return page

    # ----- Presets page -----
    def build_presets_page(self):
        page = ScrollPage("presets")
        page.layout_.addWidget(TitleLabel(tr("presets_title")))
        page.layout_.addWidget(CaptionLabel(tr("presets_hint")))

        add_inner = card_layout(page.layout_)
        add_inner.addWidget(StrongBodyLabel(tr("add_preset")))
        row = QHBoxLayout()
        self.new_name = LineEdit()
        self.new_name.setPlaceholderText(tr("name"))
        self.new_name.setMaxLength(MAX_PRESET_NAME)
        self.new_b = SpinBox()
        self.new_b.setRange(0, 100)
        self.new_b.setSuffix("%")
        self.new_b.setValue(50)
        self.new_c = SpinBox()
        self.new_c.setRange(0, 100)
        self.new_c.setSuffix("%")
        self.new_c.setValue(50)
        add_btn = PrimaryPushButton(tr("add"))
        add_btn.clicked.connect(self.add_preset)
        row.addWidget(self.new_name, 1)
        row.addWidget(self.new_b)
        row.addWidget(self.new_c)
        row.addWidget(add_btn)
        add_inner.addLayout(row)

        self.presets_list = QVBoxLayout()
        self.presets_list.setSpacing(10)
        page.layout_.addLayout(self.presets_list)
        self.refresh_presets_list()

        page.layout_.addStretch(1)
        return page

    def refresh_presets_list(self):
        clear_layout(self.presets_list)
        self.preset_spins = {}
        for name, p in config["presets"].items():
            card = CardWidget()
            lay = QVBoxLayout(card)
            lay.setContentsMargins(20, 16, 20, 16)
            lay.setSpacing(10)
            lay.addWidget(StrongBodyLabel(preset_label(name)))

            grid = QGridLayout()
            grid.addWidget(CaptionLabel(tr("brightness")), 0, 0)
            grid.addWidget(CaptionLabel(tr("contrast")), 0, 1)

            sb = SpinBox()
            sb.setRange(0, 100)
            sb.setSuffix("%")
            sb.setValue(p["brightness"])
            sc = SpinBox()
            sc.setRange(0, 100)
            sc.setSuffix("%")
            sc.setValue(p["contrast"])
            save = PrimaryPushButton(tr("save"))
            save.clicked.connect(lambda _=False, n=name: self.save_preset(n))
            delete = PushButton(tr("delete"))
            delete.clicked.connect(lambda _=False, n=name: self.delete_preset(n))

            grid.addWidget(sb, 1, 0)
            grid.addWidget(sc, 1, 1)
            grid.addWidget(save, 1, 2)
            grid.addWidget(delete, 1, 3)
            lay.addLayout(grid)
            self.presets_list.addWidget(card)
            self.preset_spins[name] = (sb, sc)

    def add_preset(self):
        name = self.new_name.text().strip()
        if not name:
            self.notify(tr("preset_name_empty"), False)
            return
        if not is_valid_preset_name(name):
            self.notify(tr("preset_invalid"), False)
            return
        if name in config["presets"]:
            self.notify(tr("preset_exists"), False)
            return
        config["presets"][name] = {"brightness": self.new_b.value(), "contrast": self.new_c.value()}
        save_config()
        self.new_name.clear()
        self.refresh_all_presets()
        self.notify(tr("preset_added", name=name))

    def save_preset(self, name):
        sb, sc = self.preset_spins[name]
        config["presets"][name] = {"brightness": sb.value(), "contrast": sc.value()}
        save_config()
        self.rebuild_tray_menu()
        self.notify(tr("preset_saved", name=preset_label(name)))

    def delete_preset(self, name):
        config["presets"].pop(name, None)
        # Schedule rules that used this preset are removed too
        config["schedule"] = [r for r in config["schedule"] if r["action"] != name]
        save_config()
        self.refresh_all_presets()
        self.notify(tr("preset_deleted", name=preset_label(name)))

    def refresh_all_presets(self):
        self.refresh_preset_buttons()
        self.refresh_presets_list()
        self.refresh_action_combo()
        self.refresh_schedule_list()
        self.rebuild_tray_menu()

    # ----- Schedule page -----
    def build_schedule_page(self):
        page = Page("schedule")
        page.layout_.addWidget(TitleLabel(tr("schedule_title")))
        page.layout_.addWidget(CaptionLabel(tr("schedule_hint")))

        inner = card_layout(page.layout_)
        row = QHBoxLayout()
        self.time_edit = TimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setTime(QTime(7, 30))
        self.action_combo = ComboBox()
        row.addWidget(self.time_edit)
        row.addWidget(self.action_combo, 1)
        inner.addLayout(row)

        days_row = QHBoxLayout()
        self.day_checks = []
        for d in DAYS[LANG]:
            cb = CheckBox(d)
            cb.setChecked(True)
            days_row.addWidget(cb)
            self.day_checks.append(cb)
        inner.addLayout(days_row)

        add_btn = PrimaryPushButton(tr("add_rule"))
        add_btn.clicked.connect(self.add_rule)
        inner.addWidget(add_btn)

        self.sched_list = ListWidget()
        page.layout_.addWidget(self.sched_list, 1)

        remove_btn = PushButton(tr("remove_selected"))
        remove_btn.clicked.connect(self.remove_rule)
        page.layout_.addWidget(remove_btn)
        return page

    def refresh_action_combo(self):
        current = None
        idx = self.action_combo.currentIndex()
        if 0 <= idx < len(self.action_keys):
            current = self.action_keys[idx]

        keys = list(config["presets"].keys()) + [BLUE_ON, BLUE_OFF]
        self.action_keys = keys
        self.action_combo.blockSignals(True)
        self.action_combo.clear()
        self.action_combo.addItems([action_label(k) for k in keys])
        if current in keys:
            self.action_combo.setCurrentIndex(keys.index(current))
        self.action_combo.blockSignals(False)

    def refresh_schedule_list(self):
        self.sched_list.clear()
        for rule in config["schedule"]:
            days = rule.get("days", list(range(7)))
            self.sched_list.addItem(
                f"{rule['time']}  →  {action_label(rule['action'])}   ({days_label(days)})")

    def add_rule(self):
        days = [i for i, cb in enumerate(self.day_checks) if cb.isChecked()]
        if not days:
            self.notify(tr("pick_day"), False)
            return
        idx = self.action_combo.currentIndex()
        if not (0 <= idx < len(self.action_keys)):
            return
        t = self.time_edit.time().toString("HH:mm")
        config["schedule"].append({"time": t, "action": self.action_keys[idx], "days": days})
        config["schedule"].sort(key=lambda r: r["time"])
        save_config()
        self.refresh_schedule_list()
        self.notify(tr("rule_added", t=t))

    def remove_rule(self):
        row = self.sched_list.currentRow()
        if row < 0:
            self.notify(tr("select_rule"), False)
            return
        del config["schedule"][row]
        save_config()
        self.refresh_schedule_list()

    def check_schedule(self):
        now = datetime.now()
        hm = now.strftime("%H:%M")
        today = now.strftime("%Y-%m-%d")
        weekday = now.weekday()
        for rule in config["schedule"]:
            days = rule.get("days", list(range(7)))
            if rule["time"] != hm or weekday not in days:
                continue
            key = f"{rule['time']}|{rule['action']}"
            if self.fired.get(key) == today:
                continue
            self.fired[key] = today
            self.run_action(rule["action"])

    def run_action(self, action):
        if action in config["presets"]:
            self.apply_preset(action)
        elif action == BLUE_ON:
            self.set_blue(True)
        elif action == BLUE_OFF:
            self.set_blue(False)

    # ----- Advanced page -----
    def build_advanced_page(self):
        page = ScrollPage("advanced")
        page.layout_.addWidget(TitleLabel(tr("advanced_title")))
        page.layout_.addWidget(CaptionLabel(tr("advanced_hint")))

        page.layout_.addWidget(action_card(
            tr("turn_on"), tr("turn_on_hint"), tr("turn_on_btn"),
            lambda _=False: DDC.submit(self._job_set, self.monitor_index, POWER_MODE, 1)))
        page.layout_.addWidget(action_card(
            tr("sleep"), tr("sleep_hint"), tr("sleep_btn"),
            lambda _=False: self.confirm_and_send(
                tr("sleep"), tr("sleep_q"), POWER_MODE, 4)))
        page.layout_.addWidget(self.reg(ReadOnlyControl(tr("power_mode"), POWER_MODE)))

        page.layout_.addWidget(self.reg(SliderControl(
            tr("ctrl_id"), CONTROLLER_ID, self.queue_send, suffix="", hint=tr("ctrl_id_hint"))))

        page.layout_.addWidget(action_card(
            tr("factory"), tr("factory_hint"), tr("restore"),
            lambda _=False: self.confirm_and_send(
                tr("factory"), tr("factory_q"), RESTORE_FACTORY, 1)))
        page.layout_.addWidget(action_card(
            tr("lum_reset"), tr("lum_hint"), tr("restore"),
            lambda _=False: self.confirm_and_send(
                tr("lum_reset"), tr("lum_q"), RESTORE_LUM_CONTRAST, 1)))

        page.layout_.addWidget(StrongBodyLabel(tr("info_title")))
        for code, key in INFO_CONTROLS:
            page.layout_.addWidget(self.reg(ReadOnlyControl(tr(key), code)))

        page.layout_.addStretch(1)
        return page

    # ----- Settings page -----
    def build_settings_page(self):
        page = Page("settings")
        page.layout_.addWidget(TitleLabel(tr("settings_title")))

        inner = card_layout(page.layout_)
        self.startup_check = CheckBox(tr("startup"))
        self.set_check_silent(self.startup_check, os.path.exists(STARTUP_LNK))
        self.startup_check.toggled.connect(self.on_start_windows)
        inner.addWidget(self.startup_check)
        inner.addWidget(CaptionLabel(tr("startup_hint")))

        inner2 = card_layout(page.layout_)
        self.minimized_check = CheckBox(tr("min_open"))
        self.set_check_silent(self.minimized_check, config["start_minimized"])
        self.minimized_check.toggled.connect(self.on_start_minimized)
        inner2.addWidget(self.minimized_check)

        inner3 = card_layout(page.layout_)
        inner3.addWidget(StrongBodyLabel(tr("language")))
        self.lang_combo = ComboBox()
        self.lang_combo.addItems(["English", "Português"])
        self.lang_combo.setCurrentIndex(0 if LANG == "en" else 1)
        self.lang_combo.currentIndexChanged.connect(self.on_language)
        inner3.addWidget(self.lang_combo)
        inner3.addWidget(CaptionLabel(tr("language_hint")))

        page.layout_.addStretch(1)
        return page

    def on_language(self, idx):
        new = "en" if idx == 0 else "pt"
        if new == LANG:
            return
        config["language"] = new
        save_config()
        self.notify(tr("language_apply"))
        QTimer.singleShot(900, self.restart_app)

    def restart_app(self):
        args = [a for a in sys.argv[1:] if a != "--minimized"]
        if getattr(sys, "frozen", False):
            cmd = [sys.executable] + args
        else:
            cmd = [sys.executable, os.path.abspath(sys.argv[0])] + args
        subprocess.Popen(cmd)
        self.quit_app()

    def on_start_windows(self, checked):
        if set_start_with_windows(checked):
            self.notify(tr("startup_saved"))
        else:
            self.notify(tr("startup_fail"), False)
            self.set_check_silent(self.startup_check, not checked)

    def on_start_minimized(self, checked):
        config["start_minimized"] = checked
        save_config()

    # ----- Presets and blue light -----
    def apply_preset(self, name):
        p = config["presets"][name]
        self.controls[BRIGHTNESS].slider.setValue(p["brightness"])
        self.controls[CONTRAST].slider.setValue(p["contrast"])
        self.notify(tr("preset_applied", name=preset_label(name)))

    def set_blue(self, enable):
        r, g, b = warm_rgb(config["blue_strength"]) if enable else (1.0, 1.0, 1.0)
        if not set_gamma(r, g, b):
            self.notify(tr("blue_reject"), False)
            self.sync_blue_ui()
            return
        self.blue_on = enable
        self.notify(tr("blue_on_msg") if enable else tr("blue_off_msg"))
        self.sync_blue_ui()

    def on_strength(self, v):
        config["blue_strength"] = v
        save_config()
        if self.blue_on and not set_gamma(*warm_rgb(v)):
            self.blue_on = False
            self.notify(tr("blue_reject"), False)
            self.sync_blue_ui()

    def sync_blue_ui(self):
        self.set_check_silent(self.blue_switch, self.blue_on)
        if self.blue_action is not None:
            self.blue_action.setChecked(self.blue_on)

    # ----- Tray -----
    def _build_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(tr("app_title"))
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()
        self.rebuild_tray_menu()

    def rebuild_tray_menu(self):
        menu = QMenu()
        menu.addAction(tr("tray_open"), self.show_window)
        menu.addSeparator()
        self.blue_action = menu.addAction(tr("tray_blue"))
        self.blue_action.setCheckable(True)
        self.blue_action.setChecked(self.blue_on)
        self.blue_action.triggered.connect(self.set_blue)
        menu.addSeparator()
        for name in config["presets"]:
            menu.addAction(preset_label(name), lambda n=name: self.apply_preset(n))
        menu.addSeparator()
        menu.addAction(tr("tray_quit"), self.quit_app)
        self.tray_menu = menu  # keep a reference so Qt doesn't drop it
        self.tray.setContextMenu(menu)

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self.tray.hide()
        DDC.shutdown(wait=False, cancel_futures=True)
        QApplication.quit()

    def closeEvent(self, e):
        e.ignore()  # the X button hides the window instead of closing the app
        self.hide()


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(6, 6, 52, 52)
    p.setBrush(QColor("#1c1f26"))
    p.drawEllipse(20, 20, 24, 24)
    p.end()
    return QIcon(pm)


# ---------- START ----------
def main():
    app = QApplication(sys.argv)
    setTheme(Theme.DARK)
    setThemeColor(QColor(ACCENT))
    app.setQuitOnLastWindowClosed(False)
    app.aboutToQuit.connect(lambda: set_gamma(1.0, 1.0, 1.0))  # restore normal colors

    window = MainWindow()
    if "--minimized" in sys.argv or config.get("start_minimized"):
        window.hide()
    else:
        window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
