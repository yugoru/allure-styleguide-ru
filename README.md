# allure-styleguide-ru: стайлгайд и линтер Allure-отчётов

Стайлгайд и скилл для чистого оформления русскоязычных Allure-отчётов.

Приводит заголовки тестов, описания, шаги и лейблы к одному канону: механические
правила вместо вкуса, детерминированный линтер вместо ревью на глаз. Работает с
pytest, JUnit 5, TestNG и allure-playwright, подключается к Claude Code, Cursor,
Copilot и любому агенту, который читает `AGENTS.md`.

Полная документация: **[allure-ru/README.md](allure-ru/README.md)**

> **In English.** A style guide, a linter and an agent skill for Allure reports written in Russian. Works with pytest, JUnit 5, TestNG and allure-playwright, and with Claude Code, Cursor, Copilot and any agent that reads AGENTS.md.

## Зачем

Отчёт Allure читают в дереве из сотен тестов, по диагонали, под давлением
времени: тестировщик разбирает ночной прогон, разработчик открывает прилетевший
баг, менеджер смотрит покрытие.

В такой ситуации выразительность вредна, а предсказуемость полезна. Скучный,
одинаково построенный заголовок сканируется мгновенно, потому что глаз знает, где
искать объект, где условие, где результат. Поэтому скилл добивается не «живого
текста», а обратного: единообразия и нулевой вариативности.

## Как это выглядит

Было:

```python
def test_send_draft_document_post(api):
    resp = api.post("/documents/drafts", PAYLOAD)
    assert resp.status_code == 422
```

Стало:

```python
@allure.epic("Документооборот")
@allure.feature("Отправка драфтов")
@allure.severity(allure.severity_level.CRITICAL)
@allure.title("Отправка драфта ЕТРН: абонент вне документооборота - ошибка 422")
@allure.description(
    "Что проверяем:\n"
    "- драфт уходит получателю, с которым нет активного документооборота\n"
    "\n"
    "Ожидаемый результат:\n"
    "- ответ 422, код ошибки no_workflow"
)
def test_send_draft_document_post(api):
    with allure.step("Отправить POST /documents/drafts"):
        resp = api.post("/documents/drafts", PAYLOAD)

    with allure.step("Проверить, что статус ответа 422"):
        assert resp.status_code == 422
```

Формулировки выведены из ассертов, а не из имени функции. Это главный принцип:
если тест проверяет только код ответа, заголовок не имеет права обещать запись в
базу. Красивая ложь в отчёте стоит часов при разборе падений.

## Что внутри

```
allure-ru/
├── SKILL.md                    каноны, запреты, режимы работы
├── README.md                   полная документация и установка
├── journal.md                  журнал командных решений
├── references/                 девять справочников, читаются по требованию
├── scripts/lint_allure.py      линтер: 34 правила, без зависимостей
└── examples/                   фикстуры для смоука
```

## Быстрый старт

**Claude Code.** Скопировать каталог, дальше агент подхватит сам:

```bash
mkdir -p .claude/skills && cp -r allure-ru .claude/skills/
```

**Cursor, Copilot, Codex, Gemini CLI и прочие.** Положить `allure-ru/` в
репозиторий и добавить в `AGENTS.md` ссылку на `allure-ru/SKILL.md`. Точные пути
и готовые сниппеты: [раздел «Установка»](allure-ru/README.md#установка).

**Линтер.** Работает сам по себе, агент не нужен:

```bash
python allure-ru/scripts/lint_allure.py ./allure-results
python allure-ru/scripts/lint_allure.py --src ./tests
```

Python 3.10 и выше, только стандартная библиотека. Коды выхода 0, 1 и 2 под CI.

## Режимы

| Скажи агенту | Что произойдёт |
|---|---|
| «оформи аннотации для этого теста» | соберёт заголовок, описание, шаги и лейблы из кода теста |
| «проведи аудит аллюр-аннотаций» | прогонит линтер и добавит то, что грепом не ловится |
| «поправь только заголовки» | точечный дифф: ассерты и логика не тронуты |

## Лицензия

MIT.

---

## Школа IT-навыков Эрмита

Если оформление отчётов зашло и хочется прокачать остальное:

- **Тренажёры для QA:** http://qahacking.ru/
- **Курсы для QA и не только:** https://ermita.one/courses/
- **Телеграм-канал:** https://t.me/ermita_one

В канале материалы для QA, анонсы выступлений, скидки на курсы, полезные
ссылочки и умеренно смешные картиночки.

## Другие инструменты для QA

- [qa_kit](https://github.com/yugoru/qa_kit) - локальный тренажёр в Docker: REST, GraphQL, gRPC, SOAP, Kafka, PostgreSQL
- [aiqa-triage](https://github.com/yugoru/aiqa-triage) - ИИ-триаж падений автотестов по JUnit XML и Allure
- [qa-agent-harness](https://github.com/yugoru/qa-agent-harness) - готовая обвязка AI-агентов для репозитория автотестов
- [qaguru-ai-autotests-template](https://github.com/yugoru/qaguru-ai-autotests-template) - шаблон автотестов UI + API для работы с AI-агентом
- [qa-ai-lab](https://github.com/yugoru/qa-ai-lab) - локальная LLM и генераторы тест-кейсов
- [QA_RAG_Studio](https://github.com/yugoru/QA_RAG_Studio) - учебный RAG: ассистент по вашим документам
- [QA_Postman_Utils](https://github.com/yugoru/QA_Postman_Utils) - Postman-скрипты: ИНН, СНИЛС, карты, счета

Автор: [Юлия Горшкова](https://github.com/yugoru), [GradeBuilder S.L.](https://gradebuilder.eu/en/).

