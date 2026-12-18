"""DBの切り替え部品(3つのアプリで共通)

- 環境変数 DATABASE_URL(Neon などの Postgres)があれば Postgres を使う
- なければ今までどおり SQLite ファイルを使う(手元での開発用)

アプリ側は sqlite3 と同じ書き方(? のプレースホルダー、row["name"]、
cursor.lastrowid、sqlite3.IntegrityError)のまま動くように、ここで違いを吸収する。
アプリごとに Postgres の「スキーマ」(フォルダのようなもの)を分けて、
同じ名前のテーブル(users など)がぶつからないようにしている。
"""
import hashlib
import hmac
import os
import re
import sqlite3
import sys
from decimal import Decimal

URL_ENV_NAMES = (
    # Vercel の Neon 連携が作る変数。プール無し(直接接続)を優先する
    "DATABASE_URL_UNPOOLED",
    "POSTGRES_URL_NON_POOLING",
    "DATABASE_URL",
    "POSTGRES_URL",
)


def database_url():
    for name in URL_ENV_NAMES:
        value = os.environ.get(name, "").strip()
        if value.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            return value
    return None


def using_postgres():
    return database_url() is not None


def plain_url(url=None):
    url = url or database_url()
    for prefix in ("postgresql+psycopg://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql://" + url[len(prefix):]
    return url


def sqlalchemy_settings(schema, sqlite_path):
    """Flask-SQLAlchemy 用の (URI, ENGINE_OPTIONS)"""
    if not using_postgres():
        return f"sqlite:///{sqlite_path}", {}
    ensure_schema(schema)
    from sqlalchemy.pool import NullPool

    uri = "postgresql+psycopg://" + plain_url().split("://", 1)[1]
    # Vercel は処理ごとにサーバーが止まるので、接続を使い回さない(NullPool)
    return uri, {
        "poolclass": NullPool,
        "connect_args": {"options": f"-c search_path={schema}"},
    }


def stable_secret_key(name, fallback):
    """SECRET_KEY が無いときの鍵。

    Vercel ではサーバーごとにファイルが別なので、ファイルに保存した鍵は使えない。
    Postgres を使うときは DB の接続文字列(パスワード入り)から、どのサーバーでも同じ鍵を作る。
    """
    configured = os.environ.get("SECRET_KEY")
    if configured:
        return configured
    url = database_url()
    if url:
        return hmac.new(url.encode(), f"flask-secret:{name}".encode(), hashlib.sha256).hexdigest()
    return fallback()


_ready_schemas = set()


def ensure_schema(schema):
    if schema in _ready_schemas:
        return
    import psycopg

    with psycopg.connect(plain_url(), autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
    _ready_schemas.add(schema)


def connect(sqlite_path, schema):
    """sqlite3.connect の代わり。row_factory と外部キーも設定済みで返す"""
    if using_postgres():
        return PgConnection(schema)
    connection = sqlite3.connect(sqlite_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# ---------------------------------------------------------------- Postgres


class Row(tuple):
    """sqlite3.Row と同じく row[0] でも row["name"] でも読める行"""

    def __new__(cls, keys, values):
        row = super().__new__(cls, values)
        row._keys = keys
        return row

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return tuple.__getitem__(self, self._keys.index(key))
            except ValueError:
                lowered = [k.lower() for k in self._keys]
                if key.lower() in lowered:
                    return tuple.__getitem__(self, lowered.index(key.lower()))
                raise IndexError(f"No item with that key: {key}") from None
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._keys)


def _clean(value):
    # SUM() などは Decimal で返るので、SQLite と同じ int / float にそろえる
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def _row_factory(cursor):
    keys = [column.name for column in cursor.description or []]

    def make_row(values):
        return Row(keys, [_clean(value) for value in values])

    return make_row


_NOW_TEXT = "(to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))"
_PRAGMA_TABLE_INFO = re.compile(r"^\s*PRAGMA\s+table_info\((\w+)\)\s*;?\s*$", re.I)
_PRAGMA_OTHER = re.compile(r"^\s*PRAGMA\b", re.I)
_INSERT_OR_IGNORE = re.compile(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", re.I)
_IS_INSERT = re.compile(r"^\s*INSERT\b", re.I)
_IS_WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.I)
_IS_DDL = re.compile(r"^\s*(CREATE|ALTER|DROP)\b", re.I)

# 文字列リテラルの外側だけに適用する置き換え
_OUTSIDE_RULES = [
    (re.compile(r"\bINTEGER\s+PRIMARY\s+KEY(\s+AUTOINCREMENT)?\b", re.I), "SERIAL PRIMARY KEY"),
    (re.compile(r"\bDATETIME\b", re.I), "TEXT"),
    (re.compile(r"\bVARCHAR\s*\(\s*\d+\s*\)", re.I), "TEXT"),
    (re.compile(r"\bCURRENT_TIMESTAMP\b", re.I), _NOW_TEXT),
    (re.compile(r"\bGROUP_CONCAT\s*\(", re.I), "STRING_AGG("),
    (re.compile(r"(?<!I)\bLIKE\b", re.I), "ILIKE"),  # SQLite の LIKE は大文字小文字を区別しない
]


def _split_literals(sql):
    """SQL を [(文字列リテラルか, 部分)] に分ける"""
    parts, buffer, in_literal, i = [], "", False, 0
    while i < len(sql):
        char = sql[i]
        if char == "'":
            if in_literal and i + 1 < len(sql) and sql[i + 1] == "'":
                buffer += "''"
                i += 2
                continue
            if in_literal:
                parts.append((True, buffer + "'"))
                buffer = ""
            else:
                parts.append((False, buffer))
                buffer = "'"
            in_literal = not in_literal
        else:
            buffer += char
        i += 1
    parts.append((in_literal, buffer))
    return parts


def translate(sql):
    """SQLite 向けの SQL を Postgres 向けに直す"""
    output = []
    for is_literal, text in _split_literals(sql):
        if is_literal:
            output.append(text.replace("%", "%%"))
            continue
        text = text.replace("%", "%%").replace("?", "%s")
        for pattern, replacement in _OUTSIDE_RULES:
            text = pattern.sub(replacement, text)
        output.append(text)
    sql = "".join(output)

    ignore = bool(_INSERT_OR_IGNORE.search(sql))
    if ignore:
        sql = _INSERT_OR_IGNORE.sub("INSERT INTO", sql)
    if _IS_INSERT.match(sql):
        body = sql.rstrip().rstrip(";")
        if ignore:
            body += " ON CONFLICT DO NOTHING"
        if not re.search(r"\bRETURNING\b", body, re.I):
            body += " RETURNING *"  # lastrowid を取るため
        sql = body
    return sql


def split_script(script):
    statements, current = [], ""
    for is_literal, text in _split_literals(script):
        if is_literal:
            current += text
            continue
        pieces = text.split(";")
        current += pieces[0]
        for piece in pieces[1:]:
            statements.append(current)
            current = piece
    statements.append(current)
    return [s for s in statements if s.strip() and not all(
        line.strip().startswith("--") or not line.strip() for line in s.splitlines()
    )]


class _EmptyCursor:
    rowcount = 0
    lastrowid = None
    description = None

    def fetchone(self):
        return None

    def fetchall(self):
        return []

    def __iter__(self):
        return iter(())


class PgCursor:
    def __init__(self, cursor, is_insert):
        self._cursor = cursor
        self.rowcount = cursor.rowcount
        self.description = cursor.description
        self.lastrowid = None
        self._buffer = None
        if is_insert and cursor.description:
            # RETURNING * の行は lastrowid 用。アプリ側の fetch には返さない
            rows = cursor.fetchall()
            if rows:
                try:
                    self.lastrowid = rows[-1]["id"]
                except IndexError:
                    self.lastrowid = None
            self._buffer = []
            self.description = None

    def fetchone(self):
        if self._buffer is not None:
            return None
        return self._cursor.fetchone()

    def fetchall(self):
        if self._buffer is not None:
            return []
        return self._cursor.fetchall()

    def __iter__(self):
        return iter(self.fetchall())


class PgConnection:
    """sqlite3.Connection と同じ使い方ができる Postgres 接続"""

    def __init__(self, schema):
        import psycopg

        ensure_schema(schema)
        self._psycopg = psycopg
        self.schema = schema
        self._connection = psycopg.connect(
            plain_url(),
            autocommit=False,
            row_factory=_row_factory,
            options=f"-c search_path={schema}",
        )

    # sqlite3 と同じく、失敗した1文だけを取り消してトランザクションは続ける
    def execute(self, sql, params=()):
        pragma = _PRAGMA_TABLE_INFO.match(sql)
        if pragma:
            return self._run(
                """
                SELECT ordinal_position - 1 AS cid, column_name AS name,
                       data_type AS type
                FROM information_schema.columns
                WHERE table_schema = current_schema() AND table_name = %s
                ORDER BY ordinal_position
                """,
                (pragma.group(1).lower(),),
                is_insert=False,
            )
        if _PRAGMA_OTHER.match(sql):
            return _EmptyCursor()
        params = tuple(int(p) if isinstance(p, bool) else p for p in (params or ()))
        translated = translate(sql)
        guarded = bool(_IS_WRITE.match(sql) or _IS_DDL.match(sql))
        return self._run(translated, params, is_insert=bool(_IS_INSERT.match(sql)), guarded=guarded)

    def _run(self, sql, params, is_insert, guarded=False):
        cursor = self._connection.cursor()
        try:
            if guarded:
                cursor.execute("SAVEPOINT dbcompat")
            cursor.execute(sql, params, prepare=False)
            if guarded:
                result = PgCursor(cursor, is_insert)
                self._connection.execute("RELEASE SAVEPOINT dbcompat")
                return result
        except self._psycopg.errors.IntegrityError as error:
            self._rollback_statement(guarded)
            raise sqlite3.IntegrityError(str(error)) from error
        except self._psycopg.Error as error:
            self._rollback_statement(guarded)
            raise sqlite3.OperationalError(f"{error}\nSQL: {sql}") from error
        return PgCursor(cursor, is_insert)

    def _rollback_statement(self, guarded):
        if guarded:
            self._connection.execute("ROLLBACK TO SAVEPOINT dbcompat")
        else:
            self._connection.rollback()

    def executemany(self, sql, seq_of_params):
        cursor = None
        for params in seq_of_params:
            cursor = self.execute(sql, params)
        return cursor or _EmptyCursor()

    def executescript(self, script):
        for statement in split_script(script):
            self.execute(statement)
        self.commit()

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        return False


def warn_if_vercel_without_database(app_name):
    if os.environ.get("VERCEL") and not using_postgres():
        print(
            f"[{app_name}] DATABASE_URL がありません。Vercel ではデータが消えます。"
            "Vercel の Storage から Neon をつないでください。",
            file=sys.stderr,
        )
