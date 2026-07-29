# Синтаксис: Playwright (allure-playwright, JS и TS)

Метаданные вызываются из пакета `allure-js-commons`, репортер подключается как
`allure-playwright`.

```ts
import { test, expect } from "@playwright/test";
import * as allure from "allure-js-commons";
import { Severity } from "allure-js-commons";
```

Ключевое отличие от pytest и Java: почти всё задаётся вызовами внутри теста, а не
декораторами. Вызовы асинхронные, их нужно ждать через `await`.

## Карта вызовов

| Что задаём | Вызов |
|---|---|
| Заголовок | имя в `test("...")`, либо `await allure.displayName("...")` |
| Описание | `await allure.description("...")` |
| Шаг | `await allure.step("...", async () => { ... })` |
| Шаг-отметка | `await allure.logStep("...")` |
| Epic | `await allure.epic("...")` |
| Feature | `await allure.feature("...")` |
| Story | `await allure.story("...")` |
| Severity | `await allure.severity(Severity.CRITICAL)` |
| Owner | `await allure.owner("ivanov")` |
| Тег | `await allure.tag("smoke")`, `await allure.tags("smoke", "api")` |
| Произвольный лейбл | `await allure.label("layer", "api")` |
| Ссылка | `await allure.link(url, name?, type?)` |
| Баг | `await allure.issue(url, name?)` |
| Тест-кейс | `await allure.tms(url, name?)` |
| Вложение | `await allure.attachment(name, content, contentType)` |
| Вложение из файла | `await allure.attachmentPath(name, path, options)` |
| Параметр | `await allure.parameter(name, value)` |

## Заголовок

Основной источник заголовка это первый аргумент `test()`. Его и пиши по канону:

```ts
test("Авторизация: неверный пароль - ошибка 401", async ({ page }) => {
  ...
});
```

`allure.displayName` переопределяет имя в отчёте во время выполнения. Нужен там,
где формулировка зависит от данных:

```ts
test("Выгрузка отчёта", async ({ page }) => {
  const report = await pickReport();
  await allure.displayName(`Выгрузка отчёта ${report.titleRu} - файл сформирован`);
  ...
});
```

Не используй `displayName` там, где хватает статичного имени: получится два места
правды, и при расхождении читатель увидит одно, а grep по коду найдёт другое.

Блоки `test.describe` тоже попадают в отчёт и в путь теста, поэтому их названия
пишутся по тому же канону, что и feature: существительное на языке продукта.

```ts
test.describe("Отправка драфтов", () => {
  test("Отправка драфта ЕТРН: абонент вне документооборота - ошибка 422", ...);
});
```

## Описание

```ts
await allure.description(
  [
    "Что проверяем:",
    "- форма не пропускает пользователя с валидным логином и неверным паролем",
    "",
    "Ожидаемый результат:",
    "- на странице появляется сообщение о неверных учётных данных",
    "- счётчик неудачных попыток увеличился на 1",
  ].join("\n"),
);
```

Сигнатура принимает markdown, но правило plain-text-first действует и здесь:
рендер зависит от версии отчёта, а описание должно читаться в любом случае.
Массив строк с `join("\n")` удобнее шаблонной строки: не тащит отступы кода в
отчёт.

## Шаги

```ts
await allure.step("Открыть страницу авторизации", async () => {
  await page.goto("/login");
});

await allure.step("Ввести логин и пароль", async () => {
  await page.getByLabel("Логин").fill(user.login);
  await page.getByLabel("Пароль").fill("wrong-password");
});

await allure.step("Проверить, что показано сообщение о неверных данных", async () => {
  await expect(page.getByRole("alert")).toContainText("Неверный логин или пароль");
});
```

Шаг с телом падает вместе с кодом внутри, поэтому проверки заворачивай именно так.
`allure.logStep(name)` создаёт шаг без тела: он всегда зелёный и годится только как
отметка о факте, не как проверка.

Playwright умеет и собственные шаги через `test.step`. Они тоже попадают в отчёт
Allure. Выбери один способ на проект и запиши выбор в дневник правок: смесь
`test.step` и `allure.step` в одном отчёте выглядит одинаково, но ведёт себя
по-разному при вложенности.

### Переиспользуемые шаги

Декораторов здесь нет, поэтому переиспользуемое действие оформляется функцией,
которая сама себя оборачивает в шаг. Параметры подставляются шаблонной строкой:

```ts
export async function sendDocument(page: Page, docType: string, recipient: string) {
  await allure.step(`Отправить документ типа ${docType} абоненту ${recipient}`, async () => {
    ...
  });
}
```

Это единственный случай, когда склейка строки в названии шага нормальна: в JS нет
механизма плейсхолдеров, и шаблонная строка его заменяет.

### Вложенность

Вложенность задаётся вложенностью колбэков:

```ts
await allure.step("Отправить драфт ЕТРН", async () => {
  await allure.step("Заполнить форму по шаблону Т1", async () => { ... });
  await allure.step("Нажать кнопку \"Отправить\"", async () => { ... });
});
```

Глубже двух уровней не уходить.

## Вложения

```ts
await allure.attachment("Ответ сервера", JSON.stringify(body, null, 2), "application/json");
await allure.attachment("Скриншот после отправки", await page.screenshot(), "image/png");
await allure.attachmentPath("Лог приложения", "./logs/app.log", { contentType: "text/plain" });
```

Имя вложения русское и осмысленное.

## Лейблы

Лейблы удобно собирать в начале теста или выносить в `beforeEach` на уровне
`describe`, чтобы не повторять в каждом тесте:

```ts
test.describe("Отправка драфтов", () => {
  test.beforeEach(async () => {
    await allure.epic("Документооборот");
    await allure.feature("Отправка драфтов");
    await allure.owner("ivanov");
  });

  test("Отправка драфта ЕТРН: абонент вне документооборота - ошибка 422", async () => {
    await allure.story("Отправка абоненту вне документооборота");
    await allure.severity(Severity.CRITICAL);
    await allure.tags("regress", "ui");
    await allure.issue("https://jira.example.com/browse/PROJ-1432", "PROJ-1432");
    ...
  });
});
```

Аннотации Playwright из `test.info().annotations` в отчёт Allure как лейблы не
попадают: для лейблов используй вызовы `allure.*`.

## Параметризация

Параметризация здесь это обычный цикл по данным. Каждая итерация создаёт свой
тест, поэтому имя формируется шаблонной строкой:

```ts
const cases = [
  { inn: "1234567890", expected: "принят" },
  { inn: "12345", expected: "отклонён: меньше 10 знаков" },
  { inn: "abcdefghij", expected: "отклонён: недопустимые символы" },
];

for (const { inn, expected } of cases) {
  test(`Валидация ИНН: ${inn} - ${expected}`, async ({ page }) => {
    await allure.parameter("ИНН", inn);
    ...
  });
}
```

`allure.parameter` добавляет значение в отдельный блок отчёта и в историю: тогда
итерации не склеиваются между прогонами.

Проекты Playwright (`projects` в конфиге) добавляют к тесту своё измерение. Если
один и тот же тест гоняется в нескольких браузерах, имя проекта попадает в отчёт
само, дублировать его в заголовке не нужно.

Отдельного механизма `ids` здесь нет: имя итерации это то, что подставлено в
шаблонную строку. Значит канон ids применяется прямо к ней. Не подставляй в имя
сырой объект: `${JSON.stringify(payload)}` даст нечитаемую простыню. Заведи в
наборе поле с коротким человеческим названием случая и подставляй его.

```ts
// Плохо
for (const payload of payloads) {
  test(`Отправка драфта: ${JSON.stringify(payload)}`, ...);
}

// Хорошо
const cases = [
  { name: "минимальный набор полей", payload: PAYLOAD_MIN },
  { name: "без получателя", payload: PAYLOAD_NO_RECIPIENT },
];
for (const { name, payload } of cases) {
  test(`Отправка драфта: ${name} - принят`, ...);
}
```

## Пропуски: skip и fixme

Причина пишется по канону из `пропуски.md`: что именно не готово плюс тикет, а
для условных пропусков явное условие.

```ts
// Дефектный пропуск
test.skip("Массовая отправка титулов: 100 документов - все приняты", async () => {
  // Массовая отправка не реализована на бэкенде, PROJ-1501
});

// Причина в отчёте, а не в комментарии: так её видно без похода в код
test("Массовая отправка титулов: 100 документов - все приняты", async () => {
  test.skip(true, "Массовая отправка не реализована на бэкенде, PROJ-1501");
  ...
});

// Условный пропуск
test("Подписание документа: квалифицированная подпись - документ подписан", async () => {
  test.skip(process.platform === "win32",
    "Не поддерживается на Windows: клиент подписи только под Linux");
  ...
});

// Ожидаемое падение
test("Отправка драфта: получатель не указан - ошибка 422", async () => {
  test.fail(true, "Возвращает 500 вместо 422, PROJ-1655");
  ...
});
```

Форма с причиной предпочтительнее модификатора `test.skip(...)` в заголовке
теста: модификатор пропускает молча, и в отчёте остаётся серый тест без единого
слова о том, почему он серый.

## Пары «плохо / хорошо»

**1. Имя теста**

```ts
// Плохо
test("login_wrong_password", async ({ page }) => { ... });

// Хорошо
test("Авторизация: неверный пароль - ошибка 401", async ({ page }) => { ... });
```

**2. Локатор в названии шага**

```ts
// Плохо
await allure.step('Кликнуть [data-testid="submit"]', async () => {
  await page.click('[data-testid="submit"]');
});

// Хорошо
await allure.step('Нажать кнопку "Отправить"', async () => {
  await page.click('[data-testid="submit"]');
});
```

**3. Шаг-отметка вместо проверки**

```ts
// Плохо: шаг всегда зелёный, падение уедет в общий стектрейс
await allure.logStep("Проверить, что показана ошибка");
await expect(page.getByRole("alert")).toBeVisible();

// Хорошо
await allure.step("Проверить, что показано сообщение об ошибке", async () => {
  await expect(page.getByRole("alert")).toBeVisible();
});
```

**4. Забытый await**

```ts
// Плохо: метаданные не успевают записаться, лейбл в отчёт не попадёт
allure.feature("Отправка драфтов");

// Хорошо
await allure.feature("Отправка драфтов");
```

Это самая частая ошибка на этом стеке: тест зелёный, отчёт собрался, а лейблов
нет. Проверяй `await` у каждого вызова `allure.*`.
