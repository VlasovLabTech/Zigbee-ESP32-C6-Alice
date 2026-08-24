# Журнал изменений

Все заметные изменения проекта будут документироваться в этом файле. Проект
пока не выпустил публичную версию.

## 0.1.0-beta.1 - 2026-08-24

### Добавлено

- Проверенный одноканальный Zigbee On/Off Light MVP.
- Базовый универсальный профиль 2 On/Off + 1 Dimmable + 1 RGB.
- Опциональный расширенный профиль 5 On/Off + 4 Dimmable + 1 RGB.
- Раздельные model ID и fingerprint NVS для каждой карты endpoint'ов.
- Русскоязычная архитектура, требования к firmware и план hardware.
- Проектирование отложенного сохранения состояния через Preferences/NVS.
- Локальные команды `set`, `status`, `save-now`, `reboot` и `all-off`.
- Защита от повторных записей NVS, backoff после ошибки и счётчики диагностики.
- Увеличенный USB Serial RX-буфер и обнаружение повреждённых командных строк.
- Watchdog основного loop и автоматическое восстановление после переполнения
  очереди команд.
- Public English README, MIT License, project-local setup script and English
  contribution/security templates.
- Explicit documentation of automatic commissioning, rejoin and serial-only
  re-pairing in the beta firmware.

### Проверено

- Регистрация десяти endpoint'ов на реальной ESP32-C6.
- Восстановление полного snapshot после обновления firmware и reboot.
- Объединение серии из 20 изменений яркости в одну запись NVS.
- Пропуск записи неизменившегося snapshot.
- Восстановление конечного состояния после намеренного переполнения очереди
  burst-пакетом из 40 команд.
