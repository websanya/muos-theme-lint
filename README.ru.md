# muos-theme-lint

[English](README.md) | **Русский**

[![CI](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/muos-theme-lint)](https://github.com/websanya/muos-theme-lint/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](pyproject.toml)

Статический валидатор тем muOS и линтер совместимости глифов PlutoSVG. CLI на Python без внешних зависимостей и переиспользуемый GitHub Action.

Проверяет распакованные каталоги тем офлайн (консоль не нужна, файлы тем никогда не изменяются), поддерживает muOS 2606 Andromeda (INI) и muOS 2612 Supernova (INI + JSON + splash-файлы Theme Lab). Требуется Python 3.12+.

## Зачем

muOS рисует интерфейс через LVGL и PlutoSVG, который рендерит подмножество SVG, и разбирает INI-схемы со строгими требованиями к написанию ключей и структуре. Многие неочевидные ошибки видны только после копирования архива `.muxthm` на консоль:

- американское `RECOLOR` вместо британского `RECOLOUR` или британское `COLOUR` вне нескольких ключей, которые ожидает muOS
- `currentColor`, `<filter>`, `<style>` или пропущенный `viewBox`, из-за которых глифы рендерятся черными или пустыми в PlutoSVG
- `[grid] NAVIGATION_TYPE = 4`, который запирает однострочные карусели на первом ряду
- скрытые подписи сетки без `catalogue/Folder/grid/default.*`, из-за которых Explore Content остается пустым
- низкий контраст между текстом или иконками в фокусе и их фоном в альтернативах

`muos-theme-lint` отловит эти проблемы локально и в CI до упаковки. Каталог темы нужно распаковать заранее. Архивы `.muxthm` и `.muxzip` никогда не открываются, а упакованные `alternate/*.muxalt` помечаются `ARCHIVE_UNCHECKED`, но не проверяются внутри.

## Быстрый старт

Установка через pipx:

```bash
pipx install git+https://github.com/websanya/muos-theme-lint@main
```

Чтобы закрепить `@v0.2.1`, передайте `--res` вместо `--preview-size`.

Проверка каталога темы:

```bash
muos-theme-lint validate ./my-theme
muos-theme-lint validate ./my-theme --format json --strict
muos-theme-lint validate ./my-theme --preview-size 640x480
```

`--preview-size` задает размер в пикселях только для необязательного растрового превью SVG. `--res` сохранен как обратно совместимый алиас. Ни один из них не выбирает каталог разрешения темы. Проверяются зарегистрированные базовые каталоги разрешений, каталоги `WIDTHxHEIGHT` вне списка получают `UNKNOWN_RESOLUTION_DIR`, а каталоги разрешений, которые есть только у альтернатив, пропускаются.

Пример текстового вывода:

```text
theme: my-theme
  [error] name.txt: METADATA_EMPTY: name.txt is empty
  [warning] alternate/dark.muxalt: ARCHIVE_UNCHECKED: packaged alternative contents are not checked
  [warning] NO_SCHEMES: no base scheme settings found
summary: 1 error(s), 2 warning(s)
stats: scheme_files=0 ini_scheme_files=0 json_scheme_files=0 splash_json_files=0 base_scheme_files=0 alternate_scheme_files=0 svg_files=0 raster_renders=0 errors=1 warnings=2
RESULT: FAILED
```

Пример JSON-вывода (включает `ok`, `strict` и `passed`):

```json
{
  "ok": false,
  "strict": true,
  "passed": false,
  "theme_dir": "my-theme",
  "errors": [
    {
      "severity": "error",
      "code": "METADATA_EMPTY",
      "message": "name.txt is empty",
      "path": "name.txt"
    }
  ],
  "warnings": [
    {
      "severity": "warning",
      "code": "ARCHIVE_UNCHECKED",
      "message": "packaged alternative contents are not checked",
      "path": "alternate/dark.muxalt"
    },
    {
      "severity": "warning",
      "code": "NO_SCHEMES",
      "message": "no base scheme settings found",
      "path": ""
    }
  ],
  "stats": {
    "scheme_files": 0,
    "ini_scheme_files": 0,
    "json_scheme_files": 0,
    "splash_json_files": 0,
    "base_scheme_files": 0,
    "alternate_scheme_files": 0,
    "svg_files": 0,
    "raster_renders": 0,
    "errors": 1,
    "warnings": 2
  }
}
```

Рендер превью глифов SVG (нужен `rsvg-convert` или `plutosvg` в `PATH`):

```bash
muos-theme-lint render ./my-theme/glyph --out ./previews --size 48
```

`ARCHIVE_UNCHECKED` и `JSON_UNCHECKED` относятся к предупреждениям, поэтому под `--strict` они дают код выхода `1`. Тема с упакованными архивами `alternate/*.muxalt` или с настройками, которые не удалось вычислить, провалит строгую проверку. Распакуйте альтернативы или упростите JSON, если нужен чистый прогон.

## Коды выхода

| Код | Значение |
| :--- | :--- |
| `0` | Проверка прошла. Ошибок нет, предупреждения допустимы без `--strict` |
| `1` | Есть ошибки или предупреждения под `--strict`. В `render` нет растрового инструмента в `PATH` |
| `2` | Ошибка использования или входных данных. В том числе передача путей к файлам `.muxthm`, `.muxzip` или `.muxalt` вместо распакованного каталога |

## GitHub Action

```yaml
name: theme-lint

on:
  push:
    paths:
      - "themes/**"
  pull_request:
    paths:
      - "themes/**"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - uses: websanya/muos-theme-lint@d0cd66e539d2546d2e8284a460db9d264e1647ba # v0.2.1
        with:
          theme-dir: ./themes/my-theme
          resolution: 640x480  # размер SVG-превью, не выбор каталога разрешения
          strict: "false"
```

Вход `preview-size`, который переопределяет `resolution`, доступен на ветке `@main` и войдет в следующий релиз `v0.3.0`.

Входы:

| Вход | Обязателен | По умолчанию | Описание |
| :--- | :--- | :--- | :--- |
| `theme-dir` | да | | Путь к каталогу темы muOS для проверки |
| `preview-size` | нет | `""` | Размер растрового превью SVG для проверки пустого рендера (например `640x480`); переопределяет `resolution` |
| `resolution` | нет | `640x480` | Старый алиас для `preview-size`; не выбор каталога разрешения темы |
| `format` | нет | `text` | Формат вывода (`text` или `json`) |
| `strict` | нет | `false` | Считать предупреждения ошибками (`true`, `1` или `yes`) |
| `no-raster` | нет | `false` | Пропустить необязательную проверку пустого рендера через `rsvg-convert`/`plutosvg` (`true`, `1` или `yes`) |

## Коды правил

| Группа | Коды |
| :--- | :--- |
| Метаданные и структура | `METADATA_MISSING`, `METADATA_EMPTY`, `METADATA_TOO_LARGE`, `VERSION_INCOMPATIBLE`, `UNKNOWN_RESOLUTION_DIR`, `INVALID_ACTIVE_ALT`, `NO_SCHEMES`, `INI_PARSE`, `INI_EMPTY`, `DEPRECATED_GLYPH_NAME`, `UNSAFE_SYMLINK`, `ARCHIVE_UNCHECKED` |
| Ловушки INI | `SPELLING_RECOLOR_US`, `SPELLING_COLOUR_UK`, `UNKNOWN_INI_KEY`, `QUOTED_SEPARATOR`, `HEX_HASH_PREFIX`, `HEX_FORMAT`, `ALPHA_RANGE`, `ALPHA_TYPE`, `GRID_NAV_SINGLE_LINE`, `EXPLORE_GRID_BLANK`, `INI_AMBIGUOUS` |
| Схемы Supernova | `SUPERNOVA_IGNORED_KEY`, `JSON_SHADOWED`, `JSON_PARSE`, `JSON_VALUE`, `JSON_HEX_LENGTH`, `SPLASH_VALUE`, `JSON_UNCHECKED`, `JSON_AMBIGUOUS` |
| Контраст | `LOW_CONTRAST_FOCUS`, `MED_CONTRAST_FOCUS`, `LOW_CONTRAST_GRID_FOCUS`, `MED_CONTRAST_GRID_FOCUS` |
| PlutoSVG | `PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_INVALID_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, `PLUTOSVG_EMPTY_RENDER`, `PLUTOSVG_RASTER_ERROR` |

Все 43 правила с точными уровнями `error` и `warning`, триггерами и способами исправления описаны в [`docs/rules.md`](docs/rules.md). Флага игнорирования отдельного правила сейчас нет; чтобы пропустить рендер SVG-превью, используйте `--no-raster`.

## Границы анализа

- Только распакованные каталоги тем. Упакованные архивы `alternate/*.muxalt` помечаются `ARCHIVE_UNCHECKED`, но не распаковываются и не проверяются внутри. Архивы `.muxthm` и `.muxzip` не открываются, а передача пути к такому файлу в `validate` завершает работу с кодом `2` и подсказкой распаковать архив.
- `validate` ничего не записывает в каталог темы; `render` пишет PNG-превью только в `--out`.
- Supernova JSON-схемы проверяются вместе с INI-слоями для каждого обнаруженного разрешения, экрана и альтернативной темы по порядку приоритета файлов и ключей фронтенда; линтер принимает JSON-синтаксис цвета вида `#RRGGBB`.
- Проверка пустого рендера использует `rsvg-convert` (librsvg), а при его отсутствии `plutosvg`. Ни один из них не гарантирует совпадение с PlutoSVG на устройстве, поэтому результаты проверки на пустоту стоит считать ориентировочными, а не точными.
- Список полей JSON Supernova (417 полей, muOS 2612) закреплен за коммитом фронтенда `c56a9eb` и фиксирует поля среды выполнения, а не официальную JSON-схему.
- JSON-файлы splash Theme Lab распознаются по именам ключей; их значения не проверяются как схемы.
- Содержимое упакованных `.muxalt`, настройки, заданные на устройстве, Custom Colours и данные раскладки или стиля в JSON не вычисляются.

## Разработка

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
bandit -r src
```

## Другие проекты для muOS

| Проект | Что делает |
| :--- | :--- |
| [muos-neoretro](https://github.com/websanya/muos-neoretro) | Темные и светлые темы для всех 5 разрешений muOS |
| [muos-observer](https://github.com/websanya/muos-observer) | Локальный сервис учета времени в играх, карточек Wrapped и разряда во сне (Battery Lab) |
| [muos-theme-lint](https://github.com/websanya/muos-theme-lint) | Статический линтер для распакованных тем muOS (консоль не нужна) |
| [muos-device-lab](https://github.com/websanya/muos-device-lab) | Живая автоматизация UI, ввод и снимки экрана по SSH |
| [muos-sd-doctor](https://github.com/websanya/muos-sd-doctor) | Офлайн-диагностика раскладки SD и архивов (стадия проектирования) |

Все активные проекты собраны на [websanya.github.io](https://websanya.github.io/).

## Поддержка

[Поддержите muos-theme-lint на Boosty](https://boosty.to/websanya)

## Лицензия

MIT. См. [LICENSE](LICENSE).
