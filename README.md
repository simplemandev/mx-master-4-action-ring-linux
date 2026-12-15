# MX Ring — Action Ring с вибро-откликом для Logitech MX Master 4 на Linux

Аналог Action Ring из Logi Options+. Зажмите кнопку на упоре для большого пальца, и под курсором
появится кольцо действий. Ведите мышь к нужному пункту: мышь отвечает вибрацией при переходе
между пунктами. Отпустите кнопку, и действие выполнится.

Программа общается с мышью напрямую по протоколу Logitech HID++ через `/dev/hidraw`.
Solaar и logiops для неё не нужны, но могут работать параллельно.

## Требования

- Linux с сессией **X11**. Проверено на Linux Mint 22.1 Cinnamon. Ubuntu, Fedora и другие тоже подойдут,
  если войти в Xorg-сессию. Под Wayland кольцо и эмуляция клавиш не работают.
- Мышь MX Master 4, подключённая по Bluetooth. Bolt-приёмник пока не поддерживается.
- Python 3.10+, GTK3 и python-xlib:
  ```
  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib
  ```

## Установка

```
./install.sh
```

Скрипт:
1. проверит зависимости;
2. установит udev-правило `udev/70-mx-master-4.rules`, чтобы мышь была доступна без sudo
   (пароль спросят один раз);
3. добавит автозапуск при входе в систему (`~/.config/autostart/mxring.desktop`).

Запустить сразу, не перезаходя в систему:
```
setsid ./mxring.sh &
```

Удаление: `./uninstall.sh` (настройки в `~/.config/mxring/` остаются).

## Как пользоваться

| Действие | Что происходит |
|---|---|
| Зажать кнопку на упоре | появляется кольцо, мышь слегка вибрирует, курсор стоит на месте |
| Вести мышь в сторону пункта | пункт подсвечивается, при смене пункта короткий отклик |
| Отпустить кнопку | действие выполняется, сильный отклик |
| Вернуть мышь в центр (✕) и отпустить | отмена |

## Настройка

Файл `~/.config/mxring/config.json` создаётся при первом запуске.
**Правки применяются при следующем нажатии кнопки**, перезапускать ничего не нужно.
Если в JSON ошибка, кольцо продолжит работать со старыми настройками, а ошибка попадёт в лог.

### Пункты (`items`)

Пункты идут по часовой стрелке, начиная сверху. Их может быть любое количество.

```json
{"label": "Копировать", "icon": "edit-copy", "action": {"type": "keys", "keys": "ctrl+c"}}
```

- `label` — подпись, она видна в центре кольца при наведении.
- `icon` — имя иконки из темы (`edit-copy`, `firefox`, `utilities-terminal`…). Если иконки нет, будут показаны первые буквы подписи.
- `action`:
  - `{"type": "keys", "keys": "ctrl+shift+t"}` — комбинация клавиш. Можно использовать
    `ctrl alt shift super enter esc tab space backspace delete home end pageup pagedown up down left right`,
    `F1`–`F12`, буквы и цифры.
  - `{"type": "command", "command": "firefox"}` — любая команда оболочки.

### Вибро (`haptics`)

```json
"haptics": {"open": "WHISPER_COLLISION", "hover": "SUBTLE_COLLISION", "confirm": "DAMP_STATE_CHANGE", "cancel": null}
```

Значение `null` отключает отклик. Доступные паттерны:
`SHARP_STATE_CHANGE DAMP_STATE_CHANGE SHARP_COLLISION DAMP_COLLISION SUBTLE_COLLISION WHISPER_COLLISION
HAPPY_ALERT ANGRY_ALERT COMPLETED SQUARE WAVE FIREWORK MAD KNOCK JINGLE RINGING`.

Попробовать паттерн: `python3 -m tools.probe pulse KNOCK`.
Перебрать все паттерны: `python3 -m tools.probe pulse-all`.

### Чувствительность (`gesture`)

- `dead_zone` (по умолчанию 60) — насколько нужно сдвинуть мышь, чтобы выбрался пункт.
- `radius` (по умолчанию 150) — насколько быстро выбор переключается при смене направления (меньше = резче).

## Диагностика

- Лог: `~/.cache/mxring.log`.
- Перезапуск: `pkill -f "m mxring"; setsid ./mxring.sh &`.
- Информация о мыши (функции, кнопки, вибро): `python3 -m tools.probe info`.
- Посмотреть события кнопок: `python3 -m tools.probe listen 01A0` (выход по Ctrl+C).
- `No access to /dev/hidrawN`: udev-правило не применилось, выключите и включите мышь.
- Курсор иногда подлагивает (и без MX Ring): часто виноват автосон Bluetooth-адаптера.
  Отключить его навсегда:
  `echo "options btusb enable_autosuspend=0" | sudo tee /etc/modprobe.d/btusb-no-autosuspend.conf` и перезагрузка.

## Устройство проекта

```
mxring/hidpp.py     протокол HID++ 2.0 поверх hidraw (запрос/ответ, уведомления)
mxring/mouse.py     вибро (feature 0x19B0) и перехват кнопок (feature 0x1B04)
mxring/ring.py      выбор пункта по движению мыши (чистая логика, есть тесты)
mxring/overlay.py   прозрачное окно с кольцом (GTK3 + cairo)
mxring/actions.py   выполнение действий (XTest для клавиш, subprocess для команд)
mxring/config.py    конфиг и значения по умолчанию
mxring/__main__.py  демон: поток мыши + главный поток GTK
tools/probe.py      утилита разведки
NOTES.md            что выяснено о протоколе на реальной мыши
```

Тесты: `python3 -m unittest -v`.

Как это работает: демон временно «перехватывает» (divert) кнопку Action Ring (CID `0x01A0`)
вместе с движением мыши (rawXY). Пока кнопка зажата, мышь присылает нажатие и смещения как
HID++ уведомления, а не двигает курсор. Вибро — это одна HID++ команда `0x19B0/0x40 <паттерн>`.
Протокол взят из исходников [Solaar](https://github.com/pwr-Solaar/Solaar).

## Планы

- Профили по активному приложению (своё кольцо для браузера, IDE и т.д.).
- Поддержка Bolt-приёмника.
- Wayland.
- GUI-редактор колец.
