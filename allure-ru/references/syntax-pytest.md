# Синтаксис: pytest (allure-pytest)

Основной стек. Здесь подробнее всего.

```python
import allure
```

## Карта аннотаций

| Что задаём | Декоратор | Динамически, в теле теста |
|---|---|---|
| Заголовок | `@allure.title("...")` | `allure.dynamic.title("...")` |
| Описание | `@allure.description("...")` | `allure.dynamic.description("...")` |
| Шаг | `@allure.step("...")` | `with allure.step("..."):` |
| Epic | `@allure.epic("...")` | `allure.dynamic.epic("...")` |
| Feature | `@allure.feature("...")` | `allure.dynamic.feature("...")` |
| Story | `@allure.story("...")` | `allure.dynamic.story("...")` |
| Severity | `@allure.severity(allure.severity_level.CRITICAL)` | `allure.dynamic.severity(...)` |
| Тег | `@allure.tag("smoke", "api")` | `allure.dynamic.tag("smoke")` |
| Произвольный лейбл | `@allure.label("owner", "ivanov")` | `allure.dynamic.label("owner", "ivanov")` |
| Ссылка | `@allure.link(url, name="...")` | `allure.dynamic.link(...)` |
| Баг | `@allure.issue(url_or_key, name="...")` | `allure.dynamic.issue(...)` |
| Тест-кейс | `@allure.testcase(url_or_key, name="...")` | `allure.dynamic.testcase(...)` |
| Вложение | `allure.attach(body, name, attachment_type)` | то же |
| Вложение из файла | `allure.attach.file(path, name, attachment_type)` | то же |
| Параметр | `allure.dynamic.parameter(name, value, mode=...)` | то же |

Уровни severity: `allure.severity_level.BLOCKER`, `CRITICAL`, `NORMAL`, `MINOR`,
`TRIVIAL`.

## Заголовок

```python
@allure.title("Авторизация: неверный пароль - ошибка 401")
def test_login_wrong_password(api):
    ...
```

Если заголовок не задан, Allure возьмёт имя функции и покажет его как есть. Это и
есть та самая протечка имени метода в человеческое поле, из-за которой дерево
отчёта выглядит как список идентификаторов.

Динамический заголовок нужен, когда формулировка зависит от данных, известных
только во время выполнения:

```python
def test_export(report_type):
    allure.dynamic.title(f"Выгрузка отчёта {report_type.title_ru} - файл сформирован")
```

Правило выбора: статичная формулировка это декоратор, вычисляемая это
`allure.dynamic`. Смешивать не нужно, динамический вызов перетирает декоратор.

## Описание

```python
@allure.description(
    "Что проверяем:\n"
    "- драфт ЕТРН уходит получателю, с которым нет активного документооборота\n"
    "\n"
    "Ожидаемый результат:\n"
    "- ответ 422, код ошибки no_workflow"
)
def test_send_draft_without_workflow(api):
    ...
```

Если явного описания нет, allure-pytest подставит docstring функции. Это удобно,
но docstring попадает в отчёт вместе с отступами, поэтому пишется по левому краю:

```python
def test_send_draft_without_workflow(api):
    """
Что проверяем:
- драфт ЕТРН уходит получателю, с которым нет активного документооборота

Ожидаемый результат:
- ответ 422, код ошибки no_workflow
    """
```

Отступы съезжают почти всегда, поэтому для многострочных описаний надёжнее
`@allure.description` с явными переводами строк, а docstring оставлять
техническим.

HTML в описании не помощник: актуальная документация allure-pytest прямо говорит,
что HTML-разметка вырезается по соображениям безопасности. Пиши plain text по
шаблону из `descriptions.md`.

## Шаги

Два способа, у каждого своя зона.

**Декоратор** для переиспользуемых действий: хелперов, методов page object,
клиентов API. Один шаг описан один раз и работает во всех тестах.

```python
@allure.step("Отправить POST {endpoint}")
def post(endpoint, payload):
    return client.post(endpoint, json=payload)


@allure.step("Проверить, что статус ответа {expected}")
def assert_status(response, expected):
    assert response.status_code == expected
```

**Контекстный менеджер** для уникальной последовательности конкретного теста:

```python
def test_send_draft_without_workflow(api, draft_payload):
    with allure.step("Подготовить драфт ЕТРН по шаблону Т1"):
        payload = draft_payload(template="Т1")

    with allure.step("Отправить драфт получателю вне документооборота"):
        response = api.post("/documents/drafts", payload)

    with allure.step("Проверить, что ответ 422 с кодом no_workflow"):
        assert response.status_code == 422
        assert response.json()["code"] == "no_workflow"
```

Правило выбора одной строкой: действие повторяется в двух и более тестах это
декоратор на хелпере, действие уникально для этого теста это `with`-блок.

### Плейсхолдеры в шагах

В строку шага подставляются аргументы функции по имени, синтаксисом `str.format`:

```python
@allure.step("Отправить документ типа {doc_type} абоненту {recipient}")
def send_document(doc_type, recipient):
    ...
```

Доступны и позиционные `{0}`, `{1}`, и обращение к атрибутам `{user.login}`.
Склеивать строку вручную не нужно: плейсхолдер даёт то же самое, но остаётся одной
грепаемой строкой в коде.

Секреты в плейсхолдеры не подставляются: название шага уезжает в отчёт как есть.
Для значений, которые нужны в блоке параметров, но не должны светиться, есть
маскирование:

```python
allure.dynamic.parameter("Пароль", password, mode=allure.parameter_mode.MASKED)
```

Режимы: `DEFAULT` показывает значение, `MASKED` показывает звёздочки, `HIDDEN`
прячет параметр целиком. Пароли и токены это всегда `MASKED` или `HIDDEN`.

```python
Плохо:  with allure.step("Отправить документ типа " + doc_type):
Хорошо: @allure.step("Отправить документ типа {doc_type}")
```

### Вложенность

Вложенность задаётся вложенностью кода: шаг внутри шага становится подшагом.

```python
def test_full_cycle(api):
    with allure.step("Отправить драфт ЕТРН"):
        with allure.step("Сформировать тело запроса из шаблона Т1"):
            payload = build_payload("Т1")
        with allure.step("Отправить POST /documents/drafts"):
            response = api.post("/documents/drafts", payload)
```

Глубже двух уровней не уходить.

## Вложения

```python
allure.attach(
    response.text,
    name="Ответ сервера",
    attachment_type=allure.attachment_type.JSON,
)

allure.attach.file(
    screenshot_path,
    name="Скриншот после отправки",
    attachment_type=allure.attachment_type.PNG,
)
```

Имя вложения русское и осмысленное. `name="response"` в отчёте ничем не лучше, чем
отсутствие имени.

## Лейблы

```python
@allure.epic("Документооборот")
@allure.feature("Отправка драфтов")
@allure.story("Отправка абоненту вне документооборота")
@allure.severity(allure.severity_level.CRITICAL)
@allure.tag("regress", "api")
@allure.label("owner", "ivanov")
@allure.issue("PROJ-1432", name="Отправка вне ДО падает с 500")
def test_send_draft_without_workflow(api):
    ...
```

Стопку лейблов, общую для всего файла или класса, выноси в `pytestmark`, чтобы не
дублировать её у каждого теста:

```python
pytestmark = [
    allure.epic("Документооборот"),
    allure.feature("Отправка драфтов"),
]
```

Для `issue` и `testcase` настраиваются шаблоны ссылок, тогда в аннотацию
передаётся ключ тикета, а не полный URL:

```ini
# pytest.ini
[pytest]
allure_link_pattern =
    issue:https://jira.example.com/browse/{}
    tms:https://tms.example.com/case/{}
```

## Параметризация

Каждая итерация должна читаться в отчёте сама по себе. Три рабочих способа.

**Плейсхолдеры в заголовке.** Самый прямой путь: имена параметров подставляются в
шаблон.

```python
@allure.title("Валидация ИНН: {inn} - {expected_code}")
@pytest.mark.parametrize(
    "inn,expected_code",
    [
        ("1234567890", 200),
        ("12345", 422),
        ("abcdefghij", 422),
    ],
)
def test_inn_validation(api, inn, expected_code):
    ...
```

**`ids` в параметризации.** Годится, когда значение параметра само по себе
нечитаемо: длинный payload, объект, фикстура.

```python
@allure.title("Отправка драфта: {case}")
@pytest.mark.parametrize(
    "payload,case",
    [
        (PAYLOAD_MIN, "минимальный набор полей"),
        (PAYLOAD_FULL, "все необязательные поля заполнены"),
        (PAYLOAD_NO_RECIPIENT, "получатель не указан"),
    ],
    ids=["минимальный", "полный", "без получателя"],
)
def test_send_draft(api, payload, case):
    ...
```

**Динамический заголовок в теле.** Когда формулировка зависит от вычислений.

```python
@pytest.mark.parametrize("template", TEMPLATES)
def test_send_template(api, template):
    allure.dynamic.title(f"Отправка титула {template.code} - принят получателем")
    ...
```

### Канон ids

`ids` становятся именем итерации в дереве, значит это заголовки. Короткие,
человеческие, из глоссария, уникальные, без сырых значений. Полный канон в
`titles.md`, здесь синтаксис.

Список, позиционно соответствующий набору:

```python
@pytest.mark.parametrize(
    "inn,expected",
    [("1234567890", 200), ("12345", 422), ("abcdefghij", 422)],
    ids=["инн-валидный", "инн-5-знаков", "инн-буквы"],
)
```

Функция, когда наборов много и руками список не поддержать:

```python
@pytest.mark.parametrize("payload", PAYLOADS, ids=lambda p: p.case_name)
```

`pytest.param` с `id`, когда набору нужны ещё и марки:

```python
@pytest.mark.parametrize(
    "template",
    [
        pytest.param("Т1", id="шаблон-Т1"),
        pytest.param("Т6", id="шаблон-Т6"),
        pytest.param("Т9", id="шаблон-Т9", marks=pytest.mark.skip(
            reason="Шаблон Т9 не выкачен на стенд, PROJ-1501")),
    ],
)
```

Без `ids` pytest соберёт имя сам из значений: для строк и чисел это читаемо, для
объектов получится `payload0`, `payload1`. Второе и есть повод задать ids.

Чего делать нельзя: хардкодить в заголовке значения одного набора. Для остальных
итераций это прямая ложь.

```python
Плохо:
@allure.title("Валидация ИНН: 10 знаков - принято")
@pytest.mark.parametrize("inn", ["1234567890", "12345", "abc"])
def test_inn_validation(api, inn):
    ...
```

## Пропуски: skip, skipif, xfail

Причина попадает в отчёт как есть, поэтому пишется по канону из `skips.md`:
что именно не готово плюс тикет, а для условных пропусков явное условие.

```python
# Дефектный пропуск: есть тикет
@pytest.mark.skip(reason="Массовая отправка титулов не реализована на бэкенде, PROJ-1501")
def test_bulk_send(api):
    ...


# Условный пропуск: тикет не нужен, нужно условие
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Не поддерживается на Windows: клиент подписи собирается только под Linux",
)
def test_sign_document(api):
    ...


# Ожидаемое падение: описываем наблюдаемый симптом
@pytest.mark.xfail(reason="Возвращает 500 вместо 422 на пустом получателе, PROJ-1655")
def test_send_without_recipient(api):
    ...


# Строгий xfail: скажи об этом, иначе внезапный успех выглядит как регресс
@pytest.mark.xfail(
    strict=True,
    reason="Строгий xfail. Возвращает 500 вместо 422, PROJ-1655. Позеленел, значит починили: снять марку",
)
def test_send_without_recipient_strict(api):
    ...
```

Пропуск в рантайме, когда условие известно только внутри теста:

```python
def test_roaming_delivery(api, stand):
    if not stand.roaming_enabled:
        pytest.skip("Только для стенда с включённым роумингом")
    ...
```

`reason` без ключевого слова тоже работает, но пиши его явно: позиционный
аргумент у `skipif` это условие, и перепутать легко.

```python
Плохо:  @pytest.mark.skip("не реализовано")
Плохо:  @pytest.mark.skip(reason="TODO")
Плохо:  @pytest.mark.xfail(reason="известный баг")
Хорошо: @pytest.mark.skip(reason="Отзыв подписанного документа возвращает 500, PROJ-1620")
```

## Пары «плохо / хорошо»

**1. Заголовок и шаги**

```python
# Плохо
def test_send_draft_document_post(api):
    resp = api.post("/documents/drafts", PAYLOAD)
    assert resp.status_code == 422


# Хорошо
@allure.title("Отправка драфта ЕТРН: абонент вне документооборота - ошибка 422")
def test_send_draft_document_post(api):
    with allure.step("Отправить POST /documents/drafts"):
        resp = api.post("/documents/drafts", PAYLOAD)
    with allure.step("Проверить, что статус ответа 422"):
        assert resp.status_code == 422
```

**2. Канцелярит и склейка строк в шагах**

```python
# Плохо
with allure.step("Осуществить выполнение проверки статуса " + str(expected)):
    assert resp.status_code == expected

# Хорошо
@allure.step("Проверить, что статус ответа {expected}")
def assert_status(resp, expected):
    assert resp.status_code == expected
```

**3. Описание с разметкой и пересказом шагов**

```python
# Плохо
@allure.description("""
### Тест авторизации
**Шаги:** открываем страницу, вводим логин, вводим пароль, жмём кнопку
""")

# Хорошо
@allure.description(
    "Что проверяем:\n"
    "- форма не пропускает пользователя с валидным логином и неверным паролем\n"
    "\n"
    "Ожидаемый результат:\n"
    "- ответ 401, тело с кодом invalid_credentials\n"
    "- счётчик неудачных попыток увеличился на 1"
)
```

**4. Локатор в UI-шаге**

```python
# Плохо
with allure.step("Кликнуть //button[@data-testid='submit']"):
    page.click("//button[@data-testid='submit']")

# Хорошо
with allure.step('Нажать кнопку "Отправить"'):
    page.click("//button[@data-testid='submit']")
```

Локатор остаётся в коде, но не в названии шага: человек, читающий отчёт, узнаёт
кнопку по подписи, а не по селектору.
