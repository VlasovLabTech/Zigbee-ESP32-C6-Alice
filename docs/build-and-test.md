# Сборка и тестирование

## Инструменты

- Выполните `.\scripts\setup.ps1` после клонирования репозитория.
- Arduino CLI 1.5.0 устанавливается в локальную папку `.tools/`.
- Espressif Arduino-ESP32 3.3.10 устанавливается в локальную папку `.arduino/`.
- esptool 5.3.1 устанавливается в локальное окружение `.venv/`.
- Плата `ESP32C6 Dev Module`, flash 16 MiB.
- Для Zigbee firmware: режим End Device и схема разделов `zigbee`.

Большие каталоги инструментов и результаты сборки исключены из Git. Ничего
не требуется устанавливать в системный `PATH`.

## Сборка

В PowerShell из корня проекта:

```powershell
.\scripts\build.ps1 -Target smoke
.\scripts\build.ps1 -Target mvp
.\scripts\build.ps1 -Target universal
.\scripts\build.ps1 -Target universal-large
```

Назначение вариантов:

- `smoke` — локальная проверка встроенного RGB-светодиода;
- `mvp` — подтверждённый endpoint 1 `On/Off Light`;
- `universal` — профиль по умолчанию 2 On/Off + 2 Dimmable + 1 Addressable RGB;
- `universal-large` — расширенный профиль 5 On/Off + 4 Dimmable + 1 Addressable RGB.

## Прошивка

Всегда определяйте текущий порт по живому списку устройств Windows. Не
используйте исторический номер COM как догадку. Перед записью скрипт выполняет
read-only идентификацию `esptool` и продолжает работу только после ответа
`ESP32-C6`.

```powershell
.\scripts\upload.ps1 -Target universal -Port COMxx
```

Ручное нажатие BOOT/RESET обычно не требуется. Если автоматическое подключение
не сработало: удерживайте BOOT, кратко нажмите и отпустите RESET, затем
отпустите BOOT и повторите команду.

## Serial log

```powershell
.\scripts\monitor.ps1 -Port COMxx
```

Скорость — 115200 baud. Монитор удерживает DTR и RTS выключенными: одновременное
включение этих линий на native USB Serial/JTAG ESP32-C6 может перевести плату в
ROM download mode.

Команды универсальной прошивки:

```text
help
status
save-now
reboot
state-reset
zigbee-reset
factory-reset
key 1
```

- `state-reset` удаляет только сохранённые состояния выходов;
- `reboot` сохраняет изменившееся состояние и выполняет чистую перезагрузку;
- `zigbee-reset` удаляет только привязку к Zigbee-сети;
- `factory-reset` удаляет оба вида данных.
- `key 1`…`key 5` имитирует короткое нажатие соответствующей локальной клавиши.

Примеры локальной проверки без приложения:

```text
set onoff 1 on
set dim 1 on 128
set dim 2 on 192
set rgb on 255 40 0 180
key 1
key 3
key 5
save-now
status
reboot
all-off
```

Несколько быстрых изменений уровня сохраняются одним итоговым snapshot после
паузы, а не отдельной записью на каждую команду.

## Первый тест универсального профиля

1. Соберите `universal` без ошибок.
2. Прошейте только положительно идентифицированную ESP32-C6.
3. Откройте Serial и убедитесь, что зарегистрированы endpoint'ы 1–5.
4. Запустите добавление Zigbee-устройства на хабе Яндекса.
5. Запишите, сколько отдельных устройств/каналов обнаружено и какими типами.
6. Проверьте On/Off endpoint'ов 1–2.
7. Проверьте On/Off и яркость endpoint'ов 3–4.
8. Проверьте On/Off, яркость и цвет адресной RGB-ленты на endpoint 5.
9. Командами `key 1`…`key 5` проверьте логику коротких локальных нажатий.
10. Подождите появления строки `Snapshot saved`, выполните обычный RESET и
   проверьте восстановление.
11. Отключите питание, включите снова и проверьте rejoin без нового pairing.
12. Выполните отдельно `state-reset`, `zigbee-reset` и `factory-reset`.

На текущем диагностическом backend команды не включают внешние GPIO. Serial
показывает все каналы, встроенный RGB LED отображает последний обработанный
канал. Это ещё не тест силовой части.

Для расширенного варианта повторите тот же порядок с target
`universal-large`: его карта — endpoint'ы 1–5 On/Off, 6–9 Dimmable и 10
Addressable RGB.

## Порядок проверки исходного MVP

1. Прошейте `smoke` и подтвердите цветовую последовательность, затем зелёное
   мигание раз в секунду.
2. Прошейте `mvp` и подтвердите commissioning в Serial.
3. Включите поиск Zigbee-устройств в приложении Яндекса рядом с хабом.
4. Проверьте discovery, On/Off из приложения и голосом.
5. Выполните обычный reset и power cycle без нового pairing.

У RGB LED на nanoESP32-C6 v1.0 встречаются аппаратные дефекты. Наличие callback
в Serial при неработающем LED означает, что Zigbee и светодиод нужно
диагностировать независимо.

## Официальные ссылки

- [Arduino-ESP32 Zigbee](https://docs.espressif.com/projects/arduino-esp32/en/latest/zigbee/zigbee.html)
- [Arduino-ESP32 Zigbee Light API](https://docs.espressif.com/projects/arduino-esp32/en/latest/zigbee/ep_light.html)
- [Пример Espressif On/Off Light](https://github.com/espressif/arduino-esp32/tree/3.3.10/libraries/Zigbee/examples/Zigbee_On_Off_Light)
- [Arduino CLI](https://arduino.github.io/arduino-cli/latest/)
