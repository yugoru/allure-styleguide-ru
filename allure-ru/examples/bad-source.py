"""Фикстура для режима --src: нарушает правила, которые видны только в коде.

Часть правил невозможно нарушить в готовом отчёте: фреймворк сам разводит
повторяющиеся имена итераций числовыми суффиксами до записи в allure-results,
а причину пропуска дописывает своим префиксом. Ловить такое надо в исходнике.

Прогон: python scripts/lint_allure.py --src examples/bad-source.py
Файл не предназначен для выполнения: это материал для линтера.
"""

import sys

import allure
import pytest


# C16: два одинаковых имени итерации в одном наборе.
# C15: сырое значение и служебное имя вместо человеческого.
@allure.title("Валидация ИНН: {inn}")
@pytest.mark.parametrize(
    "inn,expected",
    [
        ("1234567890", 200),
        ("12345", 422),
        ("abcdefghij", 422),
        ("00000000000000000000", 422),
    ],
    ids=["инн-валидный", "инн-валидный", "case_3", "a3f9c1e2-7b44-4c8e-9f21-6d0e5b8a1c33"],
)
def test_inn_validation(api, inn, expected):
    with allure.step("Отправить POST /clients"):
        pass


# B13: причина ничего не называет.
@allure.title("Массовая отправка титулов: 100 документов - все приняты")
@pytest.mark.skip(reason="не реализовано")
def test_bulk_send(api):
    pass


# B13: причина пустая по смыслу.
@allure.title("Отзыв документа: документ подписан - отказ")
@pytest.mark.skip(reason="TODO")
def test_revoke_signed(api):
    pass


# C14: причина осмысленная, но зацепиться не за что: ни тикета, ни условия.
@allure.title("Выгрузка реестра: 10000 строк - статус completed")
@pytest.mark.xfail(reason="Отваливается по таймауту на большом реестре")
def test_export_large_registry(api):
    pass


# C14: условный пропуск без явного условия.
@allure.title("Подписание документа: квалифицированная подпись - документ подписан")
@pytest.mark.skipif(sys.platform == "win32", reason="Пропускаем на этой платформе")
def test_sign_document(api):
    pass
