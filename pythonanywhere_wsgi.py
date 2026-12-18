# PythonAnywhere 用の入口ファイル
# 使い方: PythonAnywhere の「Web」タブ →「WSGI configuration file」を開き、
#         中身を全部消してこのファイルの中身を貼り付ける(USERNAME は自分のユーザー名に)
#
# Vercel と違い PythonAnywhere のディスクは消えないので、
# users.db / baton.db / revive.db と秘密鍵(instance/.flask-secret-key)はそのまま残る
import os
import sys

PROJECT = "/home/USERNAME/g5-hakkason-202612"

# 「Reviveに投稿」ボタンの行き先を同じサイトの /showcase にする
os.environ.setdefault("REVIVE_URL", "/showcase")

# HTTPS で公開するので Cookie を HTTPS 限定にする
os.environ.setdefault("SESSION_COOKIE_SECURE", "1")

# 「Claudeにもっと聞く」を使うときだけ、キーを入れる
# os.environ["ANTHROPIC_API_KEY"] = "sk-ant-..."

if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)
os.chdir(PROJECT)

from portal_app import application  # noqa: E402
