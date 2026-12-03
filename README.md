# Monitor Control

A Windows app to control your monitor's brightness, contrast, color, input, and audio over DDC/CI, with custom modes, a blue light filter, and scheduled actions.

Available in English and Português (switch in Settings).

## Features

- **Panel:** monitor picker, brightness, contrast, quick modes, blue light filter and warmth.
- **Color:** red, green, and blue gain, color preset, color temperature.
- **Display:** input source, scaling, display mode, on-screen menu, OSD language.
- **Audio:** speaker volume and speakers on/off.
- **Modes:** create, edit, and delete your own modes.
- **Schedule:** run a mode or the blue light filter at a set time, on chosen days.
- **Advanced:** power, factory resets, and read-only monitor information.
- **Tray icon:** closing the window keeps the app running in the system tray.
- **THE APP OPENS ON TRAY:** The first time opening may be slow.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- A monitor with DDC/CI enabled in its on-screen menu

Most external monitors support DDC/CI. Laptop screens and some TVs usually don't.

## Installation

```
git clone https://github.com/TheBooksTable/MonitorControl.git
cd MonitorControl
pip install -r requirements.txt
```

## Running

```
python app.py
```

To start minimized to the tray, run `python app.py --minimized`, or enable **Start minimized** in Settings.

To start with Windows, enable **Start with Windows** in Settings. This creates a shortcut in your Startup folder.

## Building an exe

```
pip install pyinstaller
python -m PyInstaller --onefile --windowed --collect-all qfluentwidgets --name MonitorControl app.py
```

The exe is created in the `dist` folder.

## Where settings are saved

Settings, modes, and schedules are stored in:

```
%APPDATA%\MonitorControl\config.json
```

## Notes

- The blue light filter uses the display gamma ramp, the same method as f.lux. It doesn't change Windows Night Light. It resets when the app closes.
- Input source and speaker switches can leave the screen blank or mute the sound until you change them back with the monitor's buttons.
- Mode names for display scaling, display mode, and OSD language depend on the monitor. Try each one to see what it does.
- Unsigned exe files may trigger Windows SmartScreen or antivirus warnings. This is common for small unsigned tools.

## Credits

Monitor communication uses the VESA MCCS standard through Windows' `dxva2.dll`. The interface uses [QFluentWidgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets).

## License

MIT. See [LICENSE](LICENSE).
