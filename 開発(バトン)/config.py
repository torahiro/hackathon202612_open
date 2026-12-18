"""アプリの設定。値は環境変数か .env ファイルで上書きできる"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv が入っていなくても動くようにする
    pass

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# リポジトリ直下の dbcompat.py(SQLite / Postgres 切り替え部品)を読めるようにする
import sys  # noqa: E402

if os.path.dirname(BASE_DIR) not in sys.path:
    sys.path.append(os.path.dirname(BASE_DIR))
import dbcompat  # noqa: E402

# Vercel はプログラムのフォルダに書き込めないので、作業用ファイルだけ /tmp に置く(データは DATABASE_URL の DB に置く)
DEFAULT_INSTANCE_PATH = (
    Path(os.environ["BATON_INSTANCE_PATH"])
    if os.environ.get("BATON_INSTANCE_PATH")
    else Path("/tmp/g5-hakkason/baton")
    if os.environ.get("VERCEL")
    else Path(BASE_DIR) / "instance"
)
SECRET_FILE = DEFAULT_INSTANCE_PATH / ".flask-secret-key"


def _flag(name, default):
    return os.environ.get(name, default).lower() in ("1", "true", "yes", "on")


def _file_secret_key():
    try:
        SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        SECRET_FILE.touch(mode=0o600, exist_ok=True)
        if SECRET_FILE.stat().st_size == 0:
            SECRET_FILE.write_text(os.urandom(32).hex(), encoding="utf-8")
            SECRET_FILE.chmod(0o600)
        return SECRET_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return os.urandom(32).hex()


class Config:
    SECRET_KEY = dbcompat.stable_secret_key("baton", _file_secret_key)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE", "0")
    WTF_CSRF_TIME_LIMIT = int(os.environ.get("WTF_CSRF_TIME_LIMIT", "3600"))

    # データベース(デフォルトは instance/baton.db のSQLite)
    # SQLite のときの保存先(Vercel では /tmp。読み取り専用のプログラムのフォルダには書けない)
    DEFAULT_DATABASE_PATH = os.environ.get("BATON_DATABASE_PATH") or str(
        DEFAULT_INSTANCE_PATH / "baton.db"
    )
    # DATABASE_URL が Postgres(Neon)なら baton スキーマに保存する。無ければ SQLite ファイル
    if dbcompat.using_postgres():
        SQLALCHEMY_DATABASE_URI, SQLALCHEMY_ENGINE_OPTIONS = dbcompat.sqlalchemy_settings(
            os.environ.get("BATON_DB_SCHEMA", "baton"), DEFAULT_DATABASE_PATH
        )
    else:
        SQLALCHEMY_DATABASE_URI = os.environ.get(
            "DATABASE_URL", "sqlite:///" + DEFAULT_DATABASE_PATH
        )
        SQLALCHEMY_ENGINE_OPTIONS = {}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # 初回起動時にサンプルデータを入れるか
    SEED_SAMPLE = _flag("BATON_SEED_SAMPLE", "0")

    # 起動するアドレス。同じWi-Fiのメンバーにも見せるときは 0.0.0.0 にする
    HOST = os.environ.get("BATON_HOST", "127.0.0.1")
    PORT = int(os.environ.get("BATON_PORT", "5000"))
    DEBUG = _flag("BATON_DEBUG", "0")

    # Revive(継続開発アプリ)のURL。「Reviveに投稿」ボタンの行き先
    # Vercel(入口ページ経由)では同じサイトの /showcase。手元で単体起動するときは5001番
    REVIVE_URL = os.environ.get(
        "REVIVE_URL",
        "/showcase" if os.environ.get("VERCEL") else "http://127.0.0.1:5001",
    )

    # 「Claudeにもっと聞く」機能(APIキーがあるときだけ有効)
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
    CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    ANTHROPIC_API_KEY = ""
    SEED_SAMPLE = True
