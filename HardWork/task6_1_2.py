from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from sqlalchemy import (
    URL,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    exc,
    inspect,
    select,
)
from sqlalchemy.engine import Engine, Inspector
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateColumn, CreateTable
from sqlalchemy.types import TypeEngine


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


class TypeFieldInt(TypeField):
    def sql_type(self) -> type[Integer]:
        return Integer

    def check_value(self, value: object) -> bool:
        return value is None or (isinstance(value, int) and not isinstance(value, bool))


@dataclass(frozen=True)
class FieldValue:
    type_field: TypeField
    value: object


@dataclass(frozen=True)
class TableRaw:
    table_name: str
    values: Mapping[str, FieldValue]


@dataclass(frozen=True)
class FieldDescribe:
    name: str
    type_field: TypeField
    is_primary_key: bool = False


@dataclass(frozen=True)
class DeclaredField(FieldDescribe):
    create_always: bool = False


@dataclass(frozen=True)
class ActualField(FieldDescribe):
    pass


@dataclass(frozen=True)
class TableDescribe[FieldT: FieldDescribe]:
    name: str
    fields: list[FieldT]

    def get_field(self, name: str) -> FieldT | None:
        return next((field for field in self.fields if field.name == name), None)

    def _field_type(self, name: str) -> TypeField:
        field = self.get_field(name)
        if field is None:
            raise KeyError(f"В таблице {self.name!r} нет поля {name!r}")
        return field.type_field

    def prepare_row(self, values: dict[str, object]) -> TableRaw:
        """Проверяет переданные поля и готовит строку без обращения к базе."""
        prepared = {
            name: FieldValue(self._field_type(name), value)
            for name, value in values.items()
        }
        for field in self.fields:
            if isinstance(field, DeclaredField) and not field.create_always:
                continue
            if field.name not in prepared and not field.is_primary_key:
                prepared[field.name] = FieldValue(field.type_field, None)
        row = TableRaw(self.name, MappingProxyType(prepared))
        SmartDBSchema([self]).check_rows([row])
        return row


@dataclass(frozen=True)
class DeclaredTable(TableDescribe[DeclaredField]):
    create_always: bool = False


@dataclass(frozen=True)
class ActualTable(TableDescribe[ActualField]):
    pass

@dataclass(frozen=True)
class SmartDBSchema:
    tables: list[TableDescribe]

    def get_table(self, name: str) -> TableDescribe | None:
        return next((table for table in self.tables if table.name == name), None)

    def check_rows(self, rows: Iterable[TableRaw]) -> None:
        """Проверяет имена, типы значений и наличие всех полей первичного ключа."""
        for row in rows:
            table = self.get_table(row.table_name)
            if table is None:
                raise KeyError(f"В схеме нет таблицы {row.table_name!r}")
            for name, field_value in row.values.items():
                expected = table._field_type(name)
                if not isinstance(field_value, FieldValue):
                    raise TypeError(f"Поле {table.name}.{name} должно содержать FieldValue")
                if field_value.type_field != expected:
                    raise TypeError(
                        f"Поле {table.name}.{name} ожидает {type(expected).__name__}, "
                        f"в строке указан {type(field_value.type_field).__name__}"
                    )
                if not expected.check_value(field_value.value):
                    raise TypeError(
                        f"Поле {table.name}.{name} ожидает {type(expected).__name__}, "
                        f"получено {type(field_value.value).__name__}"
                    )
            for field in table.fields:
                if field.is_primary_key:
                    key = row.values.get(field.name)
                    if key is None or key.value is None:
                        raise ValueError(f"Укажите значение первичного ключа {table.name}.{field.name}")


@dataclass(frozen=True)
class DeclaredSchema(SmartDBSchema):
    pass  

@dataclass(frozen=True)
class ActualSchema(SmartDBSchema):
    pass


class SmartDBManager:
    @staticmethod
    def _sqlite_engine(path: Path, mode: Literal["rw", "rwc"]) -> Engine:
        url = URL.create(
            "sqlite",
            database=path.absolute().as_uri(),
            query={"mode": mode, "uri": "true"},
        )
        # Каждое подключение открывает файл по его текущему пути.
        return create_engine(url, poolclass=NullPool, connect_args={"autocommit": False})

    def create(
        self, name_db: str, declared_schema: DeclaredSchema
    ) -> SmartDB:
        path = Path(f"{name_db}.db").absolute()
        # Режим rwc нужен только для создания файла.
        self._sqlite_engine(path, "rwc").connect().close()
        return SmartDB(self._sqlite_engine(path, "rw"), path, declared_schema, initialize=True)

    def connect(
        self, name_db: str, declared_schema: DeclaredSchema
    ) -> SmartDB:
        path = Path(f"{name_db}.db").absolute()
        return SmartDB(self._sqlite_engine(path, "rw"), path, declared_schema)


class SmartDB:
    def __init__(
        self,
        engine: Engine,
        path: str | Path,
        declared_schema: DeclaredSchema | None = None,
        *,
        initialize: bool = False,
    ) -> None:
        self._engine = engine
        self._path = Path(path)
        schema = declared_schema or DeclaredSchema(tables=[])
        self._declared_tables = {table.name: table for table in schema.tables}
        if initialize:
            self._init_db(schema)

    def _init_db(self, declared_schema: DeclaredSchema) -> None:
        """Создаёт таблицы объявленной схемы в одной транзакции."""
        with self._engine.begin() as connection:
            for declared_table in declared_schema.tables:
                columns = [
                    Column(
                        field.name,
                        field.type_field.sql_type(),
                        primary_key=field.is_primary_key,
                    )
                    for field in declared_table.fields
                    if field.is_primary_key or field.create_always
                ]
                if columns:
                    table = Table(declared_table.name, MetaData(), *columns)
                    connection.execute(CreateTable(table, if_not_exists=True))

    def is_alive(self) -> bool:
        """Проверяет, может ли приложение подключиться и выполнить запрос."""
        try:
            with self._engine.connect() as connection:
                connection.execute(select(1))
        except (exc.DBAPIError, exc.TimeoutError):
            return False
        return True

    def delete_db(self) -> None:
        self._engine.dispose()
        self._path.unlink()

    def insert(self, row: TableRaw) -> None:
        """Добавляет объявленные столбцы при первом значении и записывает строку."""
        # SAVEPOINT позволяет откатить ALTER TABLE и в legacy-режиме sqlite3.
        with self._engine.begin() as connection, connection.begin_nested():
            try:
                actual_table = self._read_table(inspect(connection), row.table_name)
            except exc.NoSuchTableError as error:
                raise KeyError(f"В базе нет таблицы {row.table_name!r}") from error
            declared_table = self._declared_tables.get(row.table_name)
            missing_fields = []
            if declared_table is not None:
                missing_fields = [
                    field
                    for field in declared_table.fields
                    if field.name in row.values
                    and not field.is_primary_key
                    and actual_table.get_field(field.name) is None
                ]

            target = TableDescribe(row.table_name, [*actual_table.fields, *missing_fields])
            SmartDBSchema([target]).check_rows([row])
            table = Table(
                row.table_name,
                MetaData(),
                *(Column(field.name, field.type_field.sql_type()) for field in target.fields),
            )
            values = {name: field.value for name, field in row.values.items()}
            for field in missing_fields:
                if values[field.name] is None:
                    del values[field.name]
                    continue
                table_name = connection.dialect.identifier_preparer.format_table(table)
                column = CreateColumn(table.c[field.name]).compile(dialect=connection.dialect)
                connection.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {column}")
            connection.execute(table.insert().values(values))

    def read_table(self, name: str) -> list[TableRaw]:
        """Возвращает все строки таблицы, упорядоченные по первичному ключу при его наличии."""
        with self._engine.connect() as connection:
            table = Table(name, MetaData(), autoload_with=connection, resolve_fks=False)
            field_types = {
                column.name: TypeField.from_sql_type(column.type) for column in table.columns
            }
            query = select(table).order_by(*table.primary_key.columns)
            rows = []
            for record in connection.execute(query).mappings():
                values = {
                    field_name: FieldValue(type_field, record[field_name])
                    for field_name, type_field in field_types.items()
                }
                rows.append(TableRaw(name, MappingProxyType(values)))
            return rows

    @property
    def declared_schema(self) -> DeclaredSchema:
        return DeclaredSchema(tables=list(self._declared_tables.values()))

    @staticmethod
    def _read_table(inspector: Inspector, name: str) -> ActualTable:
        columns = inspector.get_columns(name)
        primary_key = set(inspector.get_pk_constraint(name)["constrained_columns"])
        return ActualTable(
            name=name,
            fields=[
                ActualField(
                    name=column["name"],
                    type_field=TypeField.from_sql_type(column["type"]),
                    is_primary_key=column["name"] in primary_key,
                )
                for column in columns
            ],
        )

    def get_actual_schema(self) -> ActualSchema:
        with self._engine.connect() as connection:
            inspector = inspect(connection)
            return ActualSchema(
                tables=[
                    self._read_table(inspector, name)
                    for name in inspector.get_table_names()
                ]
            )
