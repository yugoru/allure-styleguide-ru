#!/usr/bin/env python3
"""Линтер русскоязычных Allure-аннотаций.

Машинная половина режима «Аудит» скилла allure-ru. Ловит то, что ловится
грепом: жёсткие запреты, канцелярит, разметку в описаниях, протёкшие имена
методов, разнобой в таксономии. Смысловые проверки (соответствие аннотации
ассертам, уровень абстракции шагов) остаются за скиллом.

Два режима входа:

    python lint_allure.py <путь к allure-results>   # разбор *-result.json
    python lint_allure.py <файл>-result.json        # один файл
    python lint_allure.py --src <путь к исходникам> # греп по pytest-коду

Флаги:
    --json     машинный вывод
    --rules    напечатать таблицу правил и выйти

Коды выхода: 0 чисто, 1 есть находки, 2 ошибка входных данных.

Зависимостей нет: только стандартная библиотека, Python 3.10 и выше.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------
# Каталог правил
#
# Источник правды по запретам: SKILL.md, раздел «Жёсткие запреты». Каждый
# запрет оттуда, который в принципе ловится грепом, обязан иметь правило здесь.
# Приоритеты совпадают с приоритетами режима «Аудит»:
#   A - ложь и протечки реализации в человеческие поля,
#   B - жёсткие запреты, канцелярит, разметка в описаниях,
#   C - единообразие, длина, таксономия.
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    code: str
    priority: str
    title: str
    hint: str


RULES: dict[str, Rule] = {
    r.code: r
    for r in [
        Rule("A1", "A", "ID тикета в заголовке",
             "Вынести ссылку в аннотацию issue или tms"),
        Rule("A2", "A", "Имя метода вместо заголовка",
             "Написать человеческий заголовок по формуле «Объект: условие - результат»"),
        Rule("A3", "A", "Заголовок отсутствует или пуст",
             "Задать заголовок явно, иначе в дерево попадёт имя функции"),
        Rule("B1", "B", "Стрелка в тексте",
             "Заменить на дефис с пробелами или двоеточие"),
        Rule("B2", "B", "Длинное тире",
             "Заменить на дефис с пробелами, запятую или двоеточие"),
        Rule("B3", "B", "Эмодзи",
             "Убрать"),
        Rule("B4", "B", "Канцелярит",
             "Сказать глаголом напрямую: проверить, нажать, отправить"),
        Rule("B5", "B", "Оборот «тест проверяет» или «проверка того, что»",
             "Убрать преамбулу, сразу называть суть"),
        Rule("B6", "B", "«Проверка корректности или правильности»",
             "Назвать конкретное условие и конкретное ожидание"),
        Rule("B7", "B", "Слово «успешно» в шаге",
             "Убрать: статус шага показывает сам Allure"),
        Rule("B8", "B", "Ручная нумерация шага",
             "Убрать номер: список и так упорядочен"),
        Rule("B9", "B", "Локатор в названии шага",
             "Назвать элемент так, как его видит пользователь"),
        Rule("B10", "B", "Англо-русский гибрид",
             "Заменить на русский глагол"),
        Rule("B11", "B", "Разметка или HTML в описании",
             "Перевести описание в plain text по шаблону"),
        Rule("B12", "B", "Описание дублирует заголовок",
             "Убрать повтор, описание отвечает «зачем и что в итоге»"),
        Rule("C1", "C", "Заголовок длиннее 120 знаков",
             "Сократить условие, результат сохранить"),
        Rule("C2", "C", "Дубль заголовка в прогоне",
             "Развести формулировки или параметризовать заголовок"),
        Rule("C3", "C", "Title Case в заголовке",
             "Оставить заглавной только первую букву"),
        Rule("C4", "C", "Заглавная буква после двоеточия",
             "Писать со строчной, если это не имя собственное"),
        Rule("C5", "C", "Шаг не в инфинитиве совершенного вида",
             "Переписать: «Открыть», а не «Открываем», «Открыл» или «Открытие»"),
        Rule("C6", "C", "Проверочный шаг без формулы «Проверить, что»",
             "Начать с «Проверить, что» и назвать конкретное ожидание"),
        Rule("C7", "C", "Неинформативное имя вложения",
             "Назвать по-русски и по смыслу: «Ответ сервера»"),
        Rule("C8", "C", "Вложенность шагов глубже двух уровней",
             "Разложить тест на части"),
        Rule("C9", "C", "Неизвестный уровень severity",
             "Использовать blocker, critical, normal, minor или trivial"),
        Rule("C10", "C", "Тег не по канону",
             "Латиница в нижнем регистре из словаря команды"),
        Rule("C11", "C", "Лейбл на языке кода",
             "Назвать область продукта, а не пакет, класс или сервис"),
        Rule("C12", "C", "Не заполнен owner",
             "Проставить владельца теста"),
        Rule("C13", "C", "Точка в конце заголовка",
             "Убрать"),
    ]
}

PRIORITY_ORDER = {"A": 0, "B": 1, "C": 2}

# --------------------------------------------------------------------------
# Регулярные выражения
#
# Символы запретов записаны escape-последовательностями намеренно: сам скилл
# не должен содержать в своих файлах то, что запрещает.
# --------------------------------------------------------------------------

# Сами запрещённые символы в исходник не вписаны: файлы скилла не должны
# содержать то, что скилл запрещает. Символы собираются из кодпоинтов.
ARROW_CODEPOINTS = (0x2192, 0x21D2, 0x27F9, 0x2190, 0x21D0, 0x27F5, 0x2794, 0x279C, 0x2799)
ARROW_CHARS = "".join(chr(c) for c in ARROW_CODEPOINTS)
ARROW_RE = re.compile("[" + re.escape(ARROW_CHARS) + "]|=>|-->|->")

DASH_CODEPOINTS = (0x2014, 0x2013)  # длинное и среднее тире
DASH_RE = re.compile("[" + "".join(chr(c) for c in DASH_CODEPOINTS) + "]")

EMOJI_RANGES = (
    (0x1F000, 0x1FAFF),  # эмодзи и пиктограммы
    (0x2600, 0x27BF),    # разные символы и дингбаты
    (0x2B00, 0x2BFF),    # стрелки и геометрия
    (0x2190, 0x21FF),    # блок стрелок
    (0x2300, 0x23FF),    # технические символы
    (0xFE0F, 0xFE0F),    # селектор варианта отображения
)
EMOJI_RE = re.compile(
    "[" + "".join(f"{chr(lo)}-{chr(hi)}" for lo, hi in EMOJI_RANGES) + "]"
)

CLERICAL: list[tuple[str, re.Pattern[str]]] = [
    ("данный", re.compile(r"\bданн(?:ый|ая|ое|ого|ой|ом|ому|ую)\b", re.I)),
    ("является", re.compile(r"\bявля(?:ется|ются|лся|лись)\b", re.I)),
    ("осуществить", re.compile(r"\bосуществ\w*", re.I)),
    ("произвести", re.compile(r"\bпроизвест[иь]\b|\bпроизвод(?:им|ится|ятся)\b", re.I)),
    ("выполнить проверку или нажатие",
     re.compile(r"\bвыполн\w+\s+(?:проверк\w+|нажати\w+|отправк\w+|ввод\w*|переход\w*)", re.I)),
    ("функционал", re.compile(r"\bфункционал\w*", re.I)),
    ("в рамках", re.compile(r"\bв\s+рамках\b", re.I)),
    ("посредством", re.compile(r"\bпосредством\b", re.I)),
    ("вышеуказанный", re.compile(r"\bвышеуказанн\w*", re.I)),
]

TEST_CHECKS_RE = re.compile(
    r"\bтест\s+проверя(?:ет|ем)\b"
    r"|\bпроверка\s+того\b"
    r"|\bтест(?:ирование)?\s+на\s+проверку\b"
    r"|\bпроверяется,?\s+что\b",
    re.I,
)
CORRECTNESS_RE = re.compile(
    r"\bпроверк\w+\s+(?:корректност\w+|правильност\w+)"
    r"|\b(?:корректност\w+|правильност\w+)\s+(?:работы|функционировани\w+|обработки)",
    re.I,
)
SUCCESS_RE = re.compile(r"\bуспешн\w*", re.I)
NUMBERING_RE = re.compile(r"^\s*(?:\d+\s*[.)]\s|шаг\s*\d+\s*[:.]|этап\s*\d+\s*[:.])", re.I)
LOCATOR_RE = re.compile(
    r"(?<!:)//\w"
    r"|(?<!:)//\*"
    r"|\bcss\s*="
    r"|\bxpath\s*="
    r"|data-testid"
    r"|@id\s*="
    r"|@class\s*="
    r"|\bBy\.\w+",
    re.I,
)
HYBRID_RE = re.compile(
    r"\b(?:за|от|про|под|пере|до|вы)?"
    r"(?:сабмит|апрув|аппрув|деплой|чекн|скипн|скипа|ресетн|ресети|аттач|атач"
    r"|филл|клир|дизейбл|энейбл|апдейт|дилит|селект|лонч|мувн|дропн|пушн)"
    r"(?:ить|ать|нуть|им|ил|ила|или|аем|яем|ните|айте)\w*",
    re.I,
)

MARKUP_CHECKS: list[tuple[str, re.Pattern[str]]] = [
    ("markdown-заголовок", re.compile(r"^\s{0,3}#{1,6}\s", re.M)),
    ("markdown-жирный или курсив", re.compile(r"\*\*|__\w")),
    ("бэктик", re.compile(r"`")),
    ("markdown-таблица", re.compile(r"^\s*\|.*\|\s*$", re.M)),
    ("HTML-тег", re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*)?/?>")),
]

TICKET_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b")
CYRILLIC_RE = re.compile(r"[а-яёА-ЯЁ]")
WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё-]*")

NON_INFINITIVE: list[tuple[str, re.Pattern[str]]] = [
    ("настоящее время",
     re.compile(r"^(?:проверяем|открываем|вводим|нажимаем|отправляем|переходим|выбираем"
                r"|заполняем|кликаем|запускаем|созда[ёе]м|получаем|делаем|смотрим"
                r"|жд[её]м|логинимся|авторизуемся)\b", re.I)),
    ("прошедшее время",
     re.compile(r"^(?:проверил|открыл|нажал|вв[её]л|отправил|переш[её]л|выбрал|заполнил"
                r"|запустил|создал|получил|кликнул)\w*\b", re.I)),
    ("отглагольное существительное",
     re.compile(r"^(?:проверка|открытие|нажатие|отправка|переход|выбор|заполнение"
                r"|запуск|создание|получение|ввод|авторизация|логин)\b", re.I)),
]

CHECK_STEP_RE = re.compile(r"^(?:проверить|проверка|убедиться|удостовериться)\b", re.I)
CHECK_FORMULA_RE = re.compile(r"^(?:проверить|убедиться|удостовериться),\s+что\b", re.I)

GENERIC_ATTACH_RE = re.compile(
    r"^(?:attachment|screenshot|screen|shot|file|attach|response|request|log|logs"
    r"|image|img|data|body|result|output|text|stdout|stderr|dump|trace)\s*\d*"
    r"(?:\.\w+)?$",
    re.I,
)

SEVERITY_VALUES = {"blocker", "critical", "normal", "minor", "trivial"}
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
CODE_LABEL_RE = re.compile(
    r"\b[a-z][a-z0-9]*(?:\.[a-z][a-z0-9]*){1,}\b"      # ru.example.tests
    r"|::"
    r"|\b[A-Za-z]+(?:Test|Tests|Spec|IT)\b"             # DocumentServiceTest
    r"|\b[a-z]+[A-Z][A-Za-z]*\b"                        # camelCase
)
BEHAVIOR_LABELS = {"epic", "feature", "story"}

# --------------------------------------------------------------------------
# Находки
# --------------------------------------------------------------------------


@dataclass
class Finding:
    code: str
    test: str
    zone: str
    quote: str
    detail: str = ""

    @property
    def rule(self) -> Rule:
        return RULES[self.code]

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "priority": self.rule.priority,
            "rule": self.rule.title,
            "hint": self.rule.hint,
            "test": self.test,
            "zone": self.zone,
            "quote": self.quote,
            "detail": self.detail,
        }


@dataclass
class Report:
    source: str
    tests: int = 0
    findings: list[Finding] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def add(self, code: str, test: str, zone: str, quote: str, detail: str = "") -> None:
        self.findings.append(Finding(code, test, zone, _shorten(quote), detail))


def _shorten(text: str, limit: int = 110) -> str:
    flat = " ".join(str(text).split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


# --------------------------------------------------------------------------
# Общие текстовые проверки: работают в любой зоне
# --------------------------------------------------------------------------


def check_common(rep: Report, test: str, zone: str, text: str) -> None:
    if not text:
        return

    arrow_spans = []
    for m in ARROW_RE.finditer(text):
        arrow_spans.append(m.span())
        rep.add("B1", test, zone, text, f"найдено: {m.group()!r}")

    for m in DASH_RE.finditer(text):
        rep.add("B2", test, zone, text, "длинное тире")

    for m in EMOJI_RE.finditer(text):
        if any(s <= m.start() < e for s, e in arrow_spans):
            continue  # уже посчитано как стрелка
        rep.add("B3", test, zone, text, f"символ U+{ord(m.group()):04X}")

    for label, pattern in CLERICAL:
        m = pattern.search(text)
        if m:
            rep.add("B4", test, zone, text, f"{label}: {m.group()!r}")

    if TEST_CHECKS_RE.search(text):
        rep.add("B5", test, zone, text)

    if CORRECTNESS_RE.search(text):
        rep.add("B6", test, zone, text)

    m = HYBRID_RE.search(text)
    if m:
        rep.add("B10", test, zone, text, f"найдено: {m.group()!r}")


# --------------------------------------------------------------------------
# Заголовок
# --------------------------------------------------------------------------


def _method_name_reason(title: str) -> str | None:
    if not CYRILLIC_RE.search(title):
        return "в заголовке нет ни одной кириллической буквы"
    if re.search(r"\btest_[A-Za-z0-9_]+", title):
        return "идентификатор вида test_*"
    if re.search(r"\b(?:should|test|verify|check|it)[A-Z][A-Za-z]+", title):
        return "camelCase имя метода"
    if re.search(r"\b[a-z]+_[a-z]+_[a-z_]+\b", title):
        return "snake_case идентификатор"
    return None


def _title_case_words(title: str) -> list[str]:
    hits = []
    for i, m in enumerate(WORD_RE.finditer(title)):
        word = m.group()
        if i == 0 or len(word) < 3 or word.isupper() or not word[0].isupper():
            continue
        prev = title[: m.start()].rstrip()
        if prev.endswith((".", "!", "?", ":", "“", '"')):
            continue
        hits.append(word)
    return hits


def check_title(rep: Report, test: str, title: str) -> None:
    zone = "заголовок"

    if not title or not title.strip():
        rep.add("A3", test, zone, "<пусто>")
        return

    check_common(rep, test, zone, title)

    m = TICKET_RE.search(title)
    if m:
        rep.add("A1", test, zone, title, f"найдено: {m.group()}")

    reason = _method_name_reason(title)
    if reason:
        rep.add("A2", test, zone, title, reason)

    if len(title) > 120:
        rep.add("C1", test, zone, title, f"{len(title)} знаков")

    tc = _title_case_words(title)
    if len(tc) >= 2:
        rep.add("C3", test, zone, title, "с заглавной: " + ", ".join(tc[:4]))

    for m in re.finditer(r":\s+([A-Za-zА-Яа-яЁё][\w-]*)", title):
        word = m.group(1)
        if word[0].isupper() and not word.isupper():
            rep.add("C4", test, zone, title, f"после двоеточия: {word!r}")

    if title.rstrip().endswith("."):
        rep.add("C13", test, zone, title)


# --------------------------------------------------------------------------
# Шаги
# --------------------------------------------------------------------------


def check_step(rep: Report, test: str, name: str, depth: int) -> None:
    zone = f"шаг (уровень {depth})"
    if not name or not name.strip():
        return

    check_common(rep, test, zone, name)
    stripped = name.strip()

    if SUCCESS_RE.search(stripped):
        rep.add("B7", test, zone, stripped)

    if NUMBERING_RE.search(stripped):
        rep.add("B8", test, zone, stripped)

    m = LOCATOR_RE.search(stripped)
    if m:
        rep.add("B9", test, zone, stripped, f"найдено: {m.group()!r}")

    for label, pattern in NON_INFINITIVE:
        # Числовой префикс уже отмечен правилом B8, для разбора формы снимаем его.
        body = NUMBERING_RE.sub("", stripped).lstrip()
        if pattern.search(body):
            rep.add("C5", test, zone, stripped, label)
            break

    body = NUMBERING_RE.sub("", stripped).lstrip()
    if CHECK_STEP_RE.search(body) and not CHECK_FORMULA_RE.search(body):
        rep.add("C6", test, zone, stripped)

    if depth > 2:
        rep.add("C8", test, zone, stripped, f"уровень вложенности {depth}")


def check_attachment(rep: Report, test: str, name: str) -> None:
    zone = "вложение"
    if not name or not name.strip():
        rep.add("C7", test, zone, "<без имени>")
        return
    check_common(rep, test, zone, name)
    stripped = name.strip()
    if GENERIC_ATTACH_RE.match(stripped):
        rep.add("C7", test, zone, stripped, "служебное имя")
    elif not CYRILLIC_RE.search(stripped):
        rep.add("C7", test, zone, stripped, "имя без кириллицы")


# --------------------------------------------------------------------------
# Описание
# --------------------------------------------------------------------------


def _norm(text: str) -> str:
    return re.sub(r"[^\w]+", " ", text.lower()).strip()


def check_description(rep: Report, test: str, description: str,
                      description_html: str, title: str) -> None:
    zone = "описание"

    if description_html and description_html.strip():
        rep.add("B11", test, zone, description_html,
                "заполнен descriptionHtml: рендер не гарантирован")
        check_common(rep, test, zone, description_html)

    if not description or not description.strip():
        return

    check_common(rep, test, zone, description)

    for label, pattern in MARKUP_CHECKS:
        m = pattern.search(description)
        if m:
            rep.add("B11", test, zone, m.group().strip() or description, label)

    first_line = next((ln.strip() for ln in description.splitlines() if ln.strip()), "")
    if first_line and title:
        a, b = _norm(first_line), _norm(title)
        if a and b and (a == b or (len(a) > 12 and (a in b or b in a))):
            rep.add("B12", test, zone, first_line, f"заголовок: {_shorten(title, 60)}")


# --------------------------------------------------------------------------
# Лейблы
# --------------------------------------------------------------------------


def check_labels(rep: Report, test: str, labels: list[dict]) -> None:
    zone = "лейблы"
    seen_owner = False

    for label in labels:
        name = str(label.get("name") or "")
        value = str(label.get("value") or "")
        if not value:
            continue

        if name == "owner":
            seen_owner = True

        if name == "severity":
            if value.lower() not in SEVERITY_VALUES:
                rep.add("C9", test, zone, value, "лейбл severity")
            continue

        if name == "tag":
            if not TAG_RE.match(value):
                rep.add("C10", test, zone, value, "ожидается латиница в нижнем регистре")
            continue

        if name in BEHAVIOR_LABELS:
            check_common(rep, test, f"лейбл {name}", value)
            if not CYRILLIC_RE.search(value) or CODE_LABEL_RE.search(value):
                rep.add("C11", test, zone, value, f"лейбл {name}")

    if not seen_owner:
        rep.add("C12", test, zone, "<нет лейбла owner>")


# --------------------------------------------------------------------------
# Режим 1: разбор allure-results
# --------------------------------------------------------------------------


def _iter_steps(steps, depth: int = 1):
    for step in steps or []:
        if not isinstance(step, dict):
            continue
        yield step, depth
        yield from _iter_steps(step.get("steps"), depth + 1)


def lint_results(path: Path, rep: Report) -> None:
    if path.is_file():
        files = [path]
    else:
        files = sorted(path.glob("*-result.json"))
        if not files:
            rep.errors.append(f"в каталоге нет файлов *-result.json: {path}")
            return

    titles: dict[str, list[str]] = {}

    for file in files:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            rep.errors.append(f"{file.name}: {exc}")
            continue

        for result in data if isinstance(data, list) else [data]:
            if not isinstance(result, dict):
                rep.errors.append(f"{file.name}: ожидался объект результата")
                continue
            rep.tests += 1
            title = str(result.get("name") or "")
            test_id = title or result.get("fullName") or file.name

            check_title(rep, test_id, title)
            check_description(
                rep,
                test_id,
                str(result.get("description") or ""),
                str(result.get("descriptionHtml") or ""),
                title,
            )
            check_labels(rep, test_id, result.get("labels") or [])

            for attach in result.get("attachments") or []:
                if isinstance(attach, dict):
                    check_attachment(rep, test_id, str(attach.get("name") or ""))

            for step, depth in _iter_steps(result.get("steps")):
                check_step(rep, test_id, str(step.get("name") or ""), depth)
                for attach in step.get("attachments") or []:
                    if isinstance(attach, dict):
                        check_attachment(rep, test_id, str(attach.get("name") or ""))

            if title:
                titles.setdefault(title, []).append(test_id)

    for title, owners in titles.items():
        if len(owners) > 1:
            rep.add("C2", title, "заголовок", title, f"повторов: {len(owners)}")


# --------------------------------------------------------------------------
# Режим 2: греп по исходникам pytest
# --------------------------------------------------------------------------

SRC_CALL_RE = re.compile(
    r"(?P<kind>@allure\.title"
    r"|allure\.dynamic\.title"
    r"|@allure\.description"
    r"|allure\.dynamic\.description"
    r"|@allure\.step"
    r"|with\s+allure\.step"
    r"|allure\.step"
    r"|allure\.attach\.file"
    r"|allure\.attach"
    r")\s*\("
)
STRING_RE = re.compile(
    r"[rRfFbBuU]{0,2}("
    r"'''(?:\\.|[^\\])*?'''"
    r'|"""(?:\\.|[^\\])*?"""'
    r"|'(?:\\.|[^'\\\n])*'"
    r'|"(?:\\.|[^"\\\n])*"'
    r")",
    re.S,
)
DEF_TEST_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)", re.M)
DOCSTRING_RE = re.compile(
    r"^[ \t]*(?:async\s+)?def\s+(?P<name>test_\w+)\s*\([^)]*\)[^:]*:[ \t]*\r?\n"
    r"[ \t]*(?P<q>'''|\"\"\")(?P<body>.*?)(?P=q)",
    re.M | re.S,
)
NAME_KWARG_RE = re.compile(r"\bname\s*=\s*")

ZONE_BY_KIND = {
    "@allure.title": "заголовок",
    "allure.dynamic.title": "заголовок",
    "@allure.description": "описание",
    "allure.dynamic.description": "описание",
    "@allure.step": "шаг",
    "with allure.step": "шаг",
    "allure.step": "шаг",
    "allure.attach.file": "вложение",
    "allure.attach": "вложение",
}


def _balanced_chunk(text: str, open_idx: int) -> tuple[str, int]:
    """Содержимое скобок, начиная с открывающей. Строковые литералы пропускаются."""
    depth = 0
    i = open_idx
    quote: str | None = None
    while i < len(text):
        if quote:
            if text[i] == "\\":
                i += 2
                continue
            if text.startswith(quote, i):
                i += len(quote)
                quote = None
                continue
            i += 1
            continue
        if text.startswith(('"""', "'''"), i):
            quote = text[i : i + 3]
            i += 3
            continue
        if text[i] in "\"'":
            quote = text[i]
            i += 1
            continue
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
        i += 1
    return text[open_idx + 1 :], len(text)


def _unquote(literal: str) -> str:
    body = STRING_RE.match(literal)
    raw = body.group(1) if body else literal
    for q in ('"""', "'''"):
        if raw.startswith(q) and raw.endswith(q):
            raw = raw[3:-3]
            break
    else:
        if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
            raw = raw[1:-1]
    return raw.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\'", "'")


def _joined_strings(chunk: str) -> str:
    """Все строковые литералы куска, склеенные как неявная конкатенация."""
    return "".join(_unquote(m.group(0)) for m in STRING_RE.finditer(chunk))


def _attach_name(chunk: str) -> str:
    m = NAME_KWARG_RE.search(chunk)
    if not m:
        return ""
    lit = STRING_RE.match(chunk, m.end())
    return _unquote(lit.group(0)) if lit else ""


def lint_sources(path: Path, rep: Report) -> None:
    if path.is_file():
        files = [path]
    else:
        files = sorted(p for p in path.rglob("*.py") if "site-packages" not in p.parts)
        if not files:
            rep.errors.append(f"не найдено ни одного .py: {path}")
            return

    titles: dict[str, list[str]] = {}

    for file in files:
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            rep.errors.append(f"{file}: {exc}")
            continue

        defs = [(m.start(), m.group(1)) for m in DEF_TEST_RE.finditer(text)]
        rep.tests += len(defs)

        def owner(pos: int) -> str:
            name = ""
            for start, fn in defs:
                if start <= pos:
                    name = fn
                else:
                    break
            # Декораторы стоят ВЫШЕ def, поэтому если следующий def близко, он и владелец.
            nxt = next((fn for start, fn in defs if start > pos), "")
            return f"{file.name}::{name or nxt or '<модуль>'}"

        def decorator_owner(pos: int) -> str:
            nxt = next((fn for start, fn in defs if start > pos), "")
            return f"{file.name}::{nxt or '<модуль>'}"

        for m in SRC_CALL_RE.finditer(text):
            kind = " ".join(m.group("kind").split())
            zone = ZONE_BY_KIND.get(kind, "текст")
            chunk, _ = _balanced_chunk(text, m.end() - 1)
            test_id = decorator_owner(m.start()) if kind.startswith("@") else owner(m.start())

            if zone == "вложение":
                name = _attach_name(chunk)
                if name:
                    check_attachment(rep, test_id, name)
                continue

            value = _joined_strings(chunk)
            if not value.strip():
                continue

            if zone == "заголовок":
                check_title(rep, test_id, value)
                titles.setdefault(value, []).append(test_id)
            elif zone == "шаг":
                check_step(rep, test_id, value, depth=1)
            else:
                check_description(rep, test_id, value, "", "")

        for m in DOCSTRING_RE.finditer(text):
            test_id = f"{file.name}::{m.group('name')}"
            check_description(rep, test_id, m.group("body"), "", "")

    for title, owners in titles.items():
        if len(owners) > 1:
            rep.add("C2", title, "заголовок", title, f"повторов: {len(owners)}")


# --------------------------------------------------------------------------
# Вывод
# --------------------------------------------------------------------------


def print_report(rep: Report) -> None:
    print(f"=== allure-ru lint: {rep.source} ===")
    print()

    if rep.errors:
        print("Ошибки чтения:")
        for err in rep.errors:
            print(f"  {err}")
        print()

    if not rep.findings:
        print(f"Проверено тестов: {rep.tests}. Находок нет.")
        return

    by_test: dict[str, list[Finding]] = {}
    for f in rep.findings:
        by_test.setdefault(f.test, []).append(f)

    print(f"Проверено тестов: {rep.tests}. Находок: {len(rep.findings)} "
          f"в {len(by_test)} тестах.")
    print()

    for test, findings in by_test.items():
        findings.sort(key=lambda f: (PRIORITY_ORDER[f.rule.priority], f.code))
        worst = findings[0].rule.priority
        print(f"[{worst}] {_shorten(test, 90)}")
        for f in findings:
            print(f"  {f.code:<4} {f.rule.title}")
            print(f"       {f.zone}: {f.quote}")
            if f.detail:
                print(f"       {f.detail}")
            print(f"       как править: {f.rule.hint}")
        print()

    counts: dict[str, int] = {}
    for f in rep.findings:
        counts[f.code] = counts.get(f.code, 0) + 1

    print("Итого по правилам:")
    for code in sorted(counts, key=lambda c: (PRIORITY_ORDER[RULES[c].priority], c)):
        rule = RULES[code]
        dots = "." * max(3, 44 - len(rule.title))
        print(f"  [{rule.priority}] {code:<4} {rule.title} {dots} {counts[code]}")
    print()
    print("Приоритеты: A - протечки и ложь, B - жёсткие запреты и канцелярит, "
          "C - единообразие и таксономия.")


def print_rules() -> None:
    print("Правила линтера allure-ru")
    print()
    for code in sorted(RULES, key=lambda c: (PRIORITY_ORDER[RULES[c].priority], c)):
        rule = RULES[code]
        print(f"  [{rule.priority}] {code:<4} {rule.title}")
        print(f"           {rule.hint}")


# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Линтер русскоязычных Allure-аннотаций (скилл allure-ru)",
    )
    parser.add_argument("path", nargs="?",
                        help="каталог allure-results или отдельный *-result.json")
    parser.add_argument("--src", metavar="ПУТЬ",
                        help="режим грепа по исходникам pytest (файл или каталог)")
    parser.add_argument("--json", action="store_true", help="машинный вывод")
    parser.add_argument("--rules", action="store_true",
                        help="напечатать таблицу правил и выйти")
    args = parser.parse_args(argv)

    if args.rules:
        print_rules()
        return 0

    if bool(args.path) == bool(args.src):
        parser.print_usage(sys.stderr)
        print("[ошибка] укажи либо путь к allure-results, либо --src, но не оба сразу",
              file=sys.stderr)
        return 2

    target = Path(args.src or args.path)
    if not target.exists():
        print(f"[ошибка] путь не найден: {target}", file=sys.stderr)
        return 2

    rep = Report(source=str(target))
    try:
        if args.src:
            lint_sources(target, rep)
        else:
            lint_results(target, rep)
    except OSError as exc:
        print(f"[ошибка] не могу прочитать {target}: {exc}", file=sys.stderr)
        return 2

    if rep.errors and not rep.findings and rep.tests == 0:
        if args.json:
            print(json.dumps({"source": rep.source, "errors": rep.errors},
                             ensure_ascii=False, indent=2))
        else:
            for err in rep.errors:
                print(f"[ошибка] {err}", file=sys.stderr)
        return 2

    if args.json:
        counts: dict[str, int] = {}
        for f in rep.findings:
            counts[f.code] = counts.get(f.code, 0) + 1
        print(json.dumps(
            {
                "source": rep.source,
                "tests": rep.tests,
                "findings": [f.as_dict() for f in rep.findings],
                "counts": counts,
                "errors": rep.errors,
            },
            ensure_ascii=False,
            indent=2,
        ))
    else:
        print_report(rep)

    return 1 if rep.findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
