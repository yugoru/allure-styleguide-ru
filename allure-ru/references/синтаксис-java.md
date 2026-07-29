# Синтаксис: Java (JUnit 5, TestNG)

```java
import io.qameta.allure.Allure;
import io.qameta.allure.Description;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Issue;
import io.qameta.allure.Owner;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import io.qameta.allure.Step;
import io.qameta.allure.Story;
import io.qameta.allure.TmsLink;
```

## Карта аннотаций

| Что задаём | Аннотация | Динамически |
|---|---|---|
| Заголовок | `@DisplayName("...")` (JUnit 5) | `Allure.getLifecycle().updateTestCase(tr -> tr.setName("..."))` |
| Описание | `@Description("...")` | `Allure.description("...")` |
| Шаг-метод | `@Step("...")` | нет |
| Шаг инлайн | нет | `Allure.step("...")` |
| Epic | `@Epic("...")` | `Allure.label("epic", "...")` |
| Feature | `@Feature("...")` | `Allure.label("feature", "...")` |
| Story | `@Story("...")` | `Allure.label("story", "...")` |
| Severity | `@Severity(SeverityLevel.CRITICAL)` | `Allure.label("severity", "critical")` |
| Owner | `@Owner("ivanov")` | `Allure.label("owner", "ivanov")` |
| Тег | `@Tag("smoke")` (JUnit 5) | `Allure.label("tag", "smoke")` |
| Ссылка | `@Link(name = "...", url = "...")` | `Allure.link(...)` |
| Баг | `@Issue("PROJ-1432")` | `Allure.issue(name, url)` |
| Тест-кейс | `@TmsLink("TMS-42")` | `Allure.tms(name, url)` |
| Вложение | `@Attachment(value = "...", type = "...")` | `Allure.addAttachment(...)` |
| Параметр | нет | `Allure.parameter("...", value)` |

В TestNG вместо `@DisplayName` и `@Tag` используются средства самого TestNG:
`@Test(description = "...")` и группы. Остальные аннотации Allure одинаковы.

## Заголовок: @DisplayName против @Description

Частая путаница. `@DisplayName` это аннотация самого JUnit 5, она задаёт **имя**
теста, и Allure подхватывает его как заголовок в дереве отчёта. `@Description` это
аннотация Allure, она задаёт **описание**, отдельный блок под заголовком.

Оба нужны, но за разное:

```java
@Test
@DisplayName("Авторизация: неверный пароль - ошибка 401")
@Description("Что проверяем:\n- форма не пропускает пользователя с валидным логином и неверным паролем")
void loginWithWrongPassword() {
    ...
}
```

Без `@DisplayName` в дереве окажется имя метода: `loginWithWrongPassword`. Это та
самая протечка реализации в человеческое поле.

У `@Description` есть флаг `useJavaDoc = true`: описание берётся из javadoc метода.
Способ рабочий, но требует включения обработки javadoc при сборке и заметно
увеличивает время компиляции и размер артефактов. Для большинства проектов проще
писать строку прямо в аннотации.

Многострочное описание собирается через `\n` по шаблону из `описания.md`. Для
длинных описаний удобны текстовые блоки Java 15 и выше:

```java
@Description("""
        Что проверяем:
        - драфт ЕТРН уходит получателю, с которым нет активного документооборота

        Ожидаемый результат:
        - ответ 422, код ошибки no_workflow
        """)
```

Обрати внимание: текстовый блок сам убирает общий отступ, поэтому в отчёт попадёт
ровный левый край. Разметку внутрь не добавляй, правило plain-text-first
действует и здесь.

## Шаги

**`@Step` на методе** для переиспользуемых действий: методы page object, клиенты,
хелперы. Метод становится шагом везде, где его вызвали.

```java
@Step("Отправить POST {endpoint}")
public Response post(String endpoint, Object payload) {
    return given().body(payload).post(endpoint);
}

@Step("Проверить, что статус ответа {expected}")
public void assertStatus(Response response, int expected) {
    assertThat(response.statusCode()).isEqualTo(expected);
}
```

**`Allure.step`** для уникальной последовательности конкретного теста. Есть две
формы: с телом и без.

```java
// С телом: шаг оборачивает код и падает вместе с ним
Allure.step("Отправить драфт получателю вне документооборота", () -> {
    response = api.post("/documents/drafts", payload);
});

// Без тела: отметка о факте, статус passed
Allure.step("Проверить, что письмо ушло в очередь отправки");
```

Форма с телом предпочтительнее: она честно краснеет, если внутри упало. Форма без
тела всегда зелёная и потому годится только как пометка, а не как проверка.

Правило выбора то же, что и везде: действие повторяется в двух и более тестах это
`@Step` на методе, действие уникально это `Allure.step` с лямбдой.

### Плейсхолдеры в @Step

Поддерживаются позиционные и именованные:

```java
@Step("Отправить документ типа {0} абоненту {1}")
public void sendDocument(String docType, String recipient) { ... }

@Step("Отправить документ типа {docType} абоненту {recipient}")
public void sendDocument(String docType, String recipient) { ... }
```

Именованные читаются лучше, но требуют, чтобы имена параметров сохранялись в
байткоде: компиляция с флагом `-parameters`. В Maven это
`<compilerArgs><arg>-parameters</arg></compilerArgs>` у `maven-compiler-plugin`, в
Gradle `options.compilerArgs << "-parameters"`. Без флага именованные плейсхолдеры
останутся в отчёте как есть, необработанными.

Доступны и поля объекта: `@Step("Авторизоваться под {user.login}")`.

### Вложенность

Шаги вкладываются вызовом одного внутри другого:

```java
Allure.step("Отправить драфт ЕТРН", () -> {
    Allure.step("Сформировать тело запроса из шаблона Т1", () -> {
        payload = buildPayload("Т1");
    });
    Allure.step("Отправить POST /documents/drafts", () -> {
        response = api.post("/documents/drafts", payload);
    });
});
```

Метод, помеченный `@Step`, вызванный внутри другого шага, тоже становится
подшагом. Следи, чтобы цепочка вызовов хелперов не уводила глубже двух уровней.

## Вложения

```java
// Аннотация: возвращаемое значение становится вложением
@Attachment(value = "Ответ сервера", type = "application/json")
public String attachResponse(Response response) {
    return response.asPrettyString();
}

// Динамически
Allure.addAttachment("Скриншот после отправки", "image/png",
        new ByteArrayInputStream(screenshot), "png");
```

Имя вложения русское и осмысленное, как название шага.

## Лейблы

```java
@Epic("Документооборот")
@Feature("Отправка драфтов")
@Story("Отправка абоненту вне документооборота")
@Severity(SeverityLevel.CRITICAL)
@Owner("ivanov")
@Issue("PROJ-1432")
@TmsLink("TMS-42")
class SendDraftTest {
    ...
}
```

Аннотации ставятся и на класс, и на метод. Общие для всего класса лейблы
(`@Epic`, `@Feature`, `@Owner`) выноси на класс, специфичные для сценария
(`@Story`, `@Severity`, `@Issue`) оставляй на методе.

Шаблоны ссылок настраиваются системными свойствами, тогда в аннотацию передаётся
только ключ:

```properties
allure.link.issue.pattern=https://jira.example.com/browse/{}
allure.link.tms.pattern=https://tms.example.com/case/{}
```

## Параметризация

`@ParameterizedTest` сам подставляет значения в имя теста через шаблон `name`.
Именно там задаётся человеческий заголовок итерации:

```java
@ParameterizedTest(name = "Валидация ИНН: {0} - код ответа {1}")
@CsvSource({
        "1234567890, 200",
        "12345, 422",
        "abcdefghij, 422"
})
void validateInn(String inn, int expectedCode) {
    ...
}
```

Плейсхолдеры JUnit 5: `{0}`, `{1}` для аргументов, `{index}` для номера итерации,
`{displayName}` для имени метода.

Если аргумент это объект, его строковое представление в имени будет нечитаемым.
Тогда либо реализуй осмысленный `toString`, либо передавай отдельный параметр с
русским описанием случая:

```java
@ParameterizedTest(name = "Отправка драфта: {1}")
@MethodSource("draftCases")
void sendDraft(DraftPayload payload, String caseName) {
    ...
}
```

Хардкод одного набора значений в `@DisplayName` параметризованного теста запрещён:
для остальных итераций это ложь.

Роль `ids` из pytest здесь играют либо шаблон `name`, либо осмысленный
`toString` у аргумента, либо `@DisplayName` на источнике данных через
`@MethodSource` с `Arguments.of(..., "имя случая")`. Канон тот же: короткое,
человеческое, из глоссария, без сырых значений. Полностью в `заголовки.md`.

## Пропуски: @Disabled и предположения

Причина пишется по канону из `пропуски.md`: что именно не готово плюс тикет, а
для условных пропусков явное условие.

```java
// Дефектный пропуск
@Test
@Disabled("Массовая отправка титулов не реализована на бэкенде, PROJ-1501")
@DisplayName("Массовая отправка титулов: 100 документов - все приняты")
void bulkSendTitles() { ... }

// Условный пропуск: тикет не нужен, нужно условие
@Test
@EnabledOnOs(OS.LINUX)
@DisplayName("Подписание документа: квалифицированная подпись - документ подписан")
void signDocument() { ... }

// Условие известно только в рантайме
@Test
void roamingDelivery() {
    assumeTrue(stand.isRoamingEnabled(), "Только для стенда с включённым роумингом");
    ...
}
```

```java
Плохо:  @Disabled
Плохо:  @Disabled("не работает")
Плохо:  @Disabled("TODO")
Хорошо: @Disabled("Отзыв подписанного документа возвращает 500, PROJ-1620")
```

Голый `@Disabled` без строки запрещён: в отчёте останется пустая причина, и
пропуск станет невидимым для чистки.

В TestNG роль `@Disabled` играет `@Test(enabled = false)`. Он причину не
принимает, поэтому её пишут в `description`:

```java
@Test(enabled = false, description = "Отключён: отзыв подписанного документа возвращает 500, PROJ-1620")
void revokeSignedDocument() { ... }
```

## Пары «плохо / хорошо»

**1. Имя метода вместо заголовка**

```java
// Плохо
@Test
void shouldReturn422WhenNoWorkflow() {
    ...
}

// Хорошо
@Test
@DisplayName("Отправка драфта ЕТРН: абонент вне документооборота - ошибка 422")
void shouldReturn422WhenNoWorkflow() {
    ...
}
```

**2. Канцелярит и склейка строк в шаге**

```java
// Плохо
@Step("Осуществление выполнения проверки статуса ответа")
public void checkStatus(Response response, int expected) { ... }

// Хорошо
@Step("Проверить, что статус ответа {expected}")
public void assertStatus(Response response, int expected) { ... }
```

**3. Разметка и пересказ шагов в описании**

```java
// Плохо
@Description("### Тест отправки\n**Шаги:** открываем, вводим, жмём, проверяем")

// Хорошо
@Description("""
        Что проверяем:
        - драфт уходит получателю без активного документооборота

        Ожидаемый результат:
        - ответ 422, код ошибки no_workflow
        """)
```

**4. Шаг без тела там, где нужна проверка**

```java
// Плохо: шаг всегда зелёный, падение спрячется в стектрейсе
Allure.step("Проверить, что статус ответа 422");
assertThat(response.statusCode()).isEqualTo(422);

// Хорошо: шаг краснеет вместе с ассертом
Allure.step("Проверить, что статус ответа 422", () ->
        assertThat(response.statusCode()).isEqualTo(422));
```
