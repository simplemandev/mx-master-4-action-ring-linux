# MX Ring — Action Ring с вибро-откликом для Logitech MX Master 4 на Linux

[English](README.md) | **Русский**

Аналог Action Ring из Logi Options+. Зажмите кнопку на упоре для большого пальца, и появится
кольцо действий. Ведите мышь к нужному пункту: мышь отвечает вибрацией при смене пункта.
Отпустите кнопку, и действие выполнится.

Демон общается с мышью напрямую по протоколу Logitech HID++ (`/dev/hidraw`). Solaar и logiops
не нужны, но могут работать параллельно.

## Что нужно для работы

| Что | Зачем |
|---|---|
| **Python 3.10+** | на нём написан демон, пакеты из pip не нужны |
| **GTK 3 через PyGObject** (+ pycairo) | рисует кольцо |
| **python-xlib** | нажатие клавиш в X11 (XTest) |
| **udev-правило** `udev/70-mx-master-4.rules` | доступ к мыши (`/dev/hidraw*`) и к `/dev/uinput` без sudo |
| MX Master 4 по **Bluetooth** или через приёмник **Logi Bolt** | |

Установка пакетов:
```
# Debian / Ubuntu / Linux Mint
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib
# Fedora
sudo dnf install python3-gobject gtk3 python3-cairo python3-xlib
# Arch
sudo pacman -S python-gobject gtk3 python-cairo python-xlib
```

## Логи

Логи пишутся в **`~/.cache/mxring.log`**, если демон запущен автозапуском или через `mxring.sh`.
При старте демон записывает, что выбрал, например:
```
setup: session=wayland keys=uinput ring=center connection=auto (desktop=ubuntu:GNOME)
connected: Bolt receiver /dev/hidraw2, slot 1
```
Подробный лог: `MXRING_LOG=DEBUG ./mxring.sh`.

## Установка

```
./install.sh
```
Скрипт:
1. проверит зависимости;
2. установит udev-правило (пароль sudo спросят один раз) и загрузит модуль `uinput`;
3. добавит автозапуск при входе в систему (`~/.config/autostart/mxring.desktop`).

Запустить сразу, без перезахода: `setsid ./mxring.sh &`.
Если мышь пишет «No access», один раз выключите и включите её.

Удаление: `./uninstall.sh` (настройки в `~/.config/mxring/` остаются).

## Автоматический выбор настроек при запуске

Демон сам определяет окружение. Любой выбор можно переопределить в `config.json` → `"platform"`.

| | X11 (Mint Cinnamon, Ubuntu на Xorg, …) | Wayland (Ubuntu GNOME по умолчанию, KDE, …) |
|---|---|---|
| Нажатие клавиш | XTest | виртуальная клавиатура `/dev/uinput` |
| Где появляется кольцо | под курсором | в центре основного экрана (Wayland не сообщает позицию курсора) |
| Окно кольца | GTK на X11 | GTK через XWayland |

Подключение: сначала Bluetooth, потом приёмник Bolt (слот мыши ищется по имени).
После сна, переподключения или переключения Easy-Switch между Bluetooth и Bolt демон переподключается сам.

```json
"platform": {"keys": "auto", "position": "auto", "connection": "auto"}
```
- `keys`: `auto` | `xtest` | `uinput`
- `position`: `auto` | `pointer` | `center`
- `connection`: `auto` | `bluetooth` | `bolt`

## Как пользоваться

| Действие | Что происходит |
|---|---|
| Зажать кнопку на упоре | появляется кольцо, мышь слегка вибрирует, курсор стоит на месте |
| Вести мышь к пункту | пункт подсвечивается, при смене пункта короткий отклик |
| Отпустить кнопку | действие выполняется, сильный отклик |
| Вернуть мышь в центр (✕) и отпустить | отмена |

## Настройка

Файл `~/.config/mxring/config.json` создаётся при первом запуске. Пункты по умолчанию зависят от рабочего стола.
**Правки применяются при следующем нажатии кнопки**, перезапуск не нужен. Если в JSON ошибка,
кольцо продолжит работать со старыми настройками, а ошибка попадёт в лог.

### Пункты (`items`)
Пункты идут по часовой стрелке, начиная сверху. Их может быть любое количество.
```json
{"label": "Копировать", "icon": "edit-copy", "action": {"type": "keys", "keys": "ctrl+c"}}
```
- `label` — подпись, она видна в центре кольца при наведении.
- `icon` — имя иконки из темы (`edit-copy`, `firefox`, `utilities-terminal`…). Если иконки нет, будут показаны первые буквы подписи.
- `action`:
  - `{"type": "keys", "keys": "ctrl+shift+t"}` — комбинация клавиш. Можно использовать `ctrl alt shift super altgr enter esc tab space
    backspace delete insert home end pageup pagedown up down left right print capslock`, `f1`–`f12`, `a`–`z`, `0`–`9`,
    `minus equal comma period slash backslash semicolon apostrophe grave bracketleft bracketright`,
    `volumeup volumedown mute playpause nexttrack prevtrack`.
  - `{"type": "command", "command": "firefox"}` — любая команда оболочки.

### Профили по приложениям (`profiles`)
Своё кольцо для каждого приложения. Работает только в X11: под Wayland активное окно узнать нельзя, поэтому
там используются обычные `items`. Профили проверяются по порядку, побеждает первый совпавший;
если ни один не подошёл, используются `items` верхнего уровня.
```json
"profiles": [
  {"name": "Браузер", "apps": ["firefox", "google-chrome", "chromium*"], "items": [
    {"label": "Новая вкладка", "icon": "tab-new", "action": {"type": "keys", "keys": "ctrl+t"}},
    {"label": "Закрыть вкладку", "icon": "window-close", "action": {"type": "keys", "keys": "ctrl+w"}}
  ], "haptics": {"hover": "WHISPER_COLLISION"}}
]
```
- `apps` — классы окон (WM_CLASS, instance или class), регистр не важен, можно использовать шаблоны (`jetbrains-*`).
  Узнать класс окна: `python3 -m tools.probe window`, затем за 5 секунд переключитесь в нужное окно.
- `haptics`, `gesture` — необязательные поля, переопределяют только указанные ключи для этого профиля.
- В новом конфиге уже есть примеры профилей: браузер, IDE (IntelliJ / Android Studio), терминал, медиа (Spotify, VLC).

### Вибро (`haptics`)
```json
"haptics": {"open": "WHISPER_COLLISION", "hover": "SUBTLE_COLLISION", "confirm": "DAMP_STATE_CHANGE", "cancel": null}
```
Значение `null` отключает отклик. Доступные паттерны: `SHARP_STATE_CHANGE DAMP_STATE_CHANGE SHARP_COLLISION DAMP_COLLISION SUBTLE_COLLISION
WHISPER_COLLISION HAPPY_ALERT ANGRY_ALERT COMPLETED SQUARE WAVE FIREWORK MAD KNOCK JINGLE RINGING`.
Попробовать один паттерн: `python3 -m tools.probe pulse KNOCK`. Перебрать все: `python3 -m tools.probe pulse-all`.

### Чувствительность (`gesture`)
- `dead_zone` (по умолчанию 60) — насколько нужно сдвинуть мышь, чтобы выбрался пункт.
- `radius` (по умолчанию 150) — насколько быстро выбор переключается при смене направления (меньше = резче).

## Диагностика

- Лог: `~/.cache/mxring.log`.
- Перезапуск: `pkill -f "m mxring"; setsid ./mxring.sh &`.
- Информация о мыши (подключение, функции, кнопки, вибро): `python3 -m tools.probe info`.
- Посмотреть события кнопок: `python3 -m tools.probe listen 01A0` (выход по Ctrl+C).
- Какой профиль получит окно: `python3 -m tools.probe window`.
- `No access to /dev/hidrawN`: udev-правило ещё не применилось, выключите и включите мышь.
- `no access to /dev/uinput` (Wayland): запустите `./install.sh` ещё раз и перезайдите в систему.
- Курсор иногда подлагивает (и без MX Ring): часто виноват автосон Bluetooth-адаптера.
  `echo "options btusb enable_autosuspend=0" | sudo tee /etc/modprobe.d/btusb-no-autosuspend.conf`, затем перезагрузка.
  С приёмником Bolt этой проблемы нет.

## Состояние

| | Статус |
|---|---|
| Mint 22.1 Cinnamon, X11, Bluetooth | проверено на реальной мыши |
| Приёмник Bolt (Mint 22.1, X11) | проверено на реальной мыши: автопереключение Bluetooth ↔ Bolt через Easy-Switch, кольцо, вибро |
| Wayland (Ubuntu GNOME) | реализовано; в реальной Wayland-сессии ещё не проверялось |

## Устройство проекта

```
mxring/hidpp.py       HID++ 2.0 поверх hidraw (запросы, ответы, ошибки, уведомления)
mxring/connection.py  поиск мыши: Bluetooth или слот приёмника Bolt
mxring/mouse.py       вибро (feature 0x19B0) и перехват кнопок (feature 0x1B04)
mxring/ring.py        выбор пункта по движению мыши (чистая логика, есть тесты)
mxring/session.py     определение X11/Wayland и выбор механизмов
mxring/keys.py        имена клавиш -> X keysym и коды клавиш Linux
mxring/actions.py     выполнение действий: XTest или uinput для клавиш, subprocess для команд
mxring/uinput.py      виртуальная клавиатура через /dev/uinput
mxring/overlay.py     прозрачное окно с кольцом (GTK3 + cairo)
mxring/config.py      конфиг, значения по умолчанию, выбор профиля
mxring/windows.py     определение активного окна (X11) для профилей
mxring/daemon.py      демон: поток мыши + главный поток GTK
tools/probe.py        диагностика
NOTES.md              что выяснено о протоколе на реальной мыши
```
Тесты: `python3 -m unittest -v`.

Как это работает: демон временно «перехватывает» (divert) кнопку Action Ring (CID `0x01A0`)
вместе с движением мыши (rawXY). Пока кнопка зажата, мышь присылает нажатие и смещения как HID++
уведомления, а не двигает курсор. Вибро — это одна HID++ команда `0x19B0/0x40 <паттерн>`.
Сведения о протоколе HID++ получены из исходников [Solaar](https://github.com/pwr-Solaar/Solaar).

## Отказ от ответственности

Это неофициальный проект. Он не связан с компанией Logitech и не одобрен ею. «Logitech», «MX Master»,
«Logi Bolt» и «Logi Options+» — товарные знаки Logitech.

Программа предоставляется «как есть», без каких-либо гарантий. Вы используете её на свой страх и риск.
Установщик добавляет udev-правило, которое даёт вашему пользователю доступ к `/dev/uinput` и к устройству
мыши `/dev/hidraw*`.
