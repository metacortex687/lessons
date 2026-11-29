**Пример 1:**
Выбраны для тестов темы, в которых хочу лучше разобраться. 

Это работа с SQLAlchemy, когда в базе данных появляются таблицы и колонки, только если для них есть данные.  
В целом дизайн интерфейса получился сильно лучше первоначального варианта. Приходится делать дизайн, чтобы он был удобен в тестах. Первые тесты проверяли совсем тривиальные случаи. Но утверждение о том, что колонка в базе данных появляется, уже записано на языке более высокого уровня, не привязанного ни к базе данных, ни к SQLAlchemy. 

```python
row1 = table_schema.prepare_row({"id": 1})
db.insert(row1)
assert db.get_actual_schema().get_table("test_table").get_field("text") is None


row2 = table_schema.prepare_row({"id": 2, "text": "Не пустое поле"})
db.insert(row2)
assert db.get_actual_schema().get_table("test_table").get_field("text") is not None
```

Когда уже есть работающие тесты, можно делать более удобную иерархию классов. 

[Код](task6_1_2.py), [тесты](task6_1_2.py)


**Пример 2:**

Решил разобраться, как реализуется SOAP в Spyne. Если не учитывать фикстуры, тесты получились очень минималистичными и емкими. Сделано несколько тестов, приведу их здесь. Использую pytest.
```python
def test_get_version(interface_version_client):
    """Клиент находит GetVersion в WSDL и получает версию по SOAP."""
    assert interface_version_client.service.GetVersion() == "1.0"

def test_get_versions_for_data_exchange(interface_version_client):
    """GetVersions возвращает список версий интерфейса «ОбменДанными»."""
    versions = interface_version_client.service.GetVersions(InterfaceName="ОбменДанными")
    assert versions == ["3.0.1.1"]

def test_ping_for_data_exchange(exchange_3_0_1_1_client):
    """Пинг интерфейса «ОбменДанными»."""
    result = exchange_3_0_1_1_client.service.Ping()
    assert result == ""
```

Параллельно были и ручные тесты, чтобы убедиться, что 1С понимает SOAP одинаково как и клиент тестирования. 

Основная работа была на уровне реализации.

[Код](task6_2_1.py), [Фикстура](task6_2_2.py), тесты выше.


---

При этом постоянно менялся критерий, что считать маленьким шагом. Если в первых тестах можно сравнить 
```python
assert TypeFieldStr() == TypeFieldStr()
assert TypeFieldInt() != TypeFieldStr()
```


для кода
```python
class TypeField:
    def sql_type(self) -> type[TypeEngine[Any]]:
        raise NotImplementedError

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other)

    def check_value(self, value: object) -> bool:
        raise NotImplementedError

    @staticmethod
    def from_sql_type(sql_type: TypeEngine[Any]) -> TypeField:
        if isinstance(sql_type, Integer):
            return TypeFieldInt()
        if isinstance(sql_type, String):
            return TypeFieldStr()
        raise TypeError(f"SmartDB пока не поддерживает SQL-тип {sql_type}")


class TypeFieldStr(TypeField):
    def sql_type(self) -> type[String]:
        return String

    def check_value(self, value: object) -> bool:
        return value is None or isinstance(value, str)
```

То в последующих тестах это можно и удалить, или вынести в отдельный файл такие тесты.

По мере написания своей системы типов, маленький шаг формулировался уже в её выражениях. И более низкоуровневые тесты не делались, так как это могло затруднить рефакторинг.

