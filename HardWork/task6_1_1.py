from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from sqlalchemy.exc import IntegrityError

from smart_db import (
    SmartDBManager,
    SmartDB,
    TableDescribe,
    FieldDescribe,
    FieldValue,
    TableRaw,
    TypeFieldInt,
    TypeFieldStr,
    DeclaredSchema,
    DeclaredTable,
    DeclaredField,
)


class TestSmartDB:
    def test_db_create_true(self):
        dbm = SmartDBManager()

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            base1 = dbm.create(name, declared_schema=DeclaredSchema([]))
            assert base1.is_alive()
            base1.delete_db()

    def test_db_create_false(self):
        dbm = SmartDBManager()

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            base1 = dbm.connect(name, declared_schema=DeclaredSchema([]))
            assert not base1.is_alive()

    def test_db_connect_true(self):
        dbm = SmartDBManager()

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            dbm.create(name, declared_schema=DeclaredSchema([]))
            base = dbm.connect(name, declared_schema=DeclaredSchema([]))
            assert base.is_alive()
            base.delete_db()

    def test_db_connect_false(self):
        dbm = SmartDBManager()

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            base = dbm.connect(name, declared_schema=DeclaredSchema([]))
            assert not base.is_alive()

    def test_create_table(self):
        dbm = SmartDBManager()
        declared_schema = DeclaredSchema(
            [
                DeclaredTable(
                    "table11",
                    [
                        DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                        DeclaredField("text", TypeFieldStr(), create_always=True),
                    ],
                ),
            ]
        )

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            dbm.create(name, declared_schema)
            base2 = dbm.connect(name, declared_schema)
            actual_shema = base2.get_actual_schema()
            assert actual_shema.get_table("table11") is not None

    def test_create_fields(self):
        dbm = SmartDBManager()
        declared_schema = DeclaredSchema(
            [
                DeclaredTable(
                    "table11",
                    [
                        DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                        DeclaredField("text", TypeFieldStr(), create_always=True),
                    ],
                ),
            ]
        )

        with TemporaryDirectory() as directory:
            name = str(Path(directory) / "test")
            dbm.create(name, declared_schema)
            actual_shema = dbm.connect(name, declared_schema).get_actual_schema()
            table = actual_shema.get_table("table11")
            assert table.get_field("id") is not None
            assert table.get_field("text") is not None

    def test_prepare_row_without_database(self):
        table11 = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=True),
            ],
        )

        values = {"id": 1, "text": "Привет"}
        row = table11.prepare_row(values)
        values["text"] = "Другое значение"

        assert isinstance(row, TableRaw)
        assert row.table_name == "table11"
        assert row.values == {
            "id": FieldValue(TypeFieldInt(), 1),
            "text": FieldValue(TypeFieldStr(), "Привет"),
        }
        with pytest.raises(TypeError):
            row.values["text"] = FieldValue(TypeFieldStr(), "Замена")

    # проверка типов
    @pytest.mark.parametrize(("name", "value"), [("id", "1"), ("id", True), ("text", 5)])
    def test_prepare_row_rejects_wrong_type(self, name, value):
        table11 = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=True),
            ],
        )

        with pytest.raises(TypeError, match=rf"table11\.{name}"):
            table11.prepare_row({name: value})

    # проверка подготовки таблиц
    def test_prepare_row_rejects_unknown_field(self):
        table11 = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=True),
            ],
        )

        with pytest.raises(KeyError, match="unknown"):
            table11.prepare_row({"unknown": 1})


    def test_insert_row(self):
        table11 = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=True),
            ],
        )

        with TemporaryDirectory() as directory:
            name_db = str(Path(directory) / "test")
            dbm = SmartDBManager()
            declared_schema = DeclaredSchema(
                [
                    table11
                ]
            )
            db = SmartDBManager().create(name_db, declared_schema)



            values = {"id": 1, "text": "Привет"}
            row = table11.prepare_row(values)
            db.insert(row)

            assert db.read_table("table11") == [table11.prepare_row({"id": 1, "text": "Привет"})]

    def test_not_create_all_fields(self):
        table11 = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=False),
            ],
        )

        with TemporaryDirectory() as directory:
            name_db = str(Path(directory) / "test")
            dbm = SmartDBManager()
            declared_schema = DeclaredSchema(
                [
                    table11
                ]
            )
            db = SmartDBManager().create(name_db, declared_schema)

            assert db.get_actual_schema().get_table("table11").get_field("text") is None

    def test_auto_add_field(self):
        table_schema = DeclaredTable(
            "table11",
            [
                DeclaredField("id", TypeFieldInt(), is_primary_key=True),
                DeclaredField("text", TypeFieldStr(), create_always=False),
            ],
        )

        with TemporaryDirectory() as directory:
            name_db = str(Path(directory) / "test")
            dbm = SmartDBManager()
            declared_schema = DeclaredSchema(
                [
                    table_schema
                ]
            )
            db = SmartDBManager().create(name_db, declared_schema)




            row1 = table_schema.prepare_row({"id": 1})
            db.insert(row1)

            assert db.read_table("test_table") == [table_schema.prepare_row({"id": 1,})]
            assert db.get_actual_schema().get_table("test_table").get_field("text") is None

            row2 = table_schema.prepare_row({"id": 2, "text": "Не пустое поле"})
            db.insert(row2)  
            assert db.get_actual_schema().get_table("test_table").get_field("text") is not None        




