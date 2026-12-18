# PythonAnywhere で公開する手順

Vercel はサーバーが止まるたびに `/tmp` が消えるので、ログイン情報やチームが毎回リセットされていた。
PythonAnywhere はディスクが消えないので、今の SQLite のまま使える。

公開後のURL: `https://USERNAME.pythonanywhere.com/`(/finder/ /baton/ /showcase/ も同じ)

## 1. 最初の1回だけ

1. https://www.pythonanywhere.com でアカウントを作る(無料の Beginner でOK)
2. 「Consoles」→「Bash」を開いて、次を順に実行する

```bash
git clone https://github.com/torahiro/g5-hakkason-202612.git
mkvirtualenv --python=python3.12 g5venv
cd g5-hakkason-202612
pip install -r requirements.txt
```

3. 「Web」タブ →「Add a new web app」→「Manual configuration」→「Python 3.12」を選ぶ
4. 同じ「Web」タブで次を設定する
   - **Virtualenv**: `/home/USERNAME/.virtualenvs/g5venv`
   - **WSGI configuration file** のリンクを開き、中身を全部消して `pythonanywhere_wsgi.py` の中身を貼り付け、`USERNAME` を自分のユーザー名に直して保存
   - **Force HTTPS** を ON
5. 緑の「Reload」ボタンを押す → `https://USERNAME.pythonanywhere.com/finder/` を開いて確認
6. チームを作るには大会が1件以上必要。最初は Bash で大会のサンプルを入れておく
   (または画面の「大会を登録」から自分で登録する)

```bash
cd ~/g5-hakkason-202612/開発\(プログラミング\)/ハッカソンを探す
workon g5venv
flask --app app seed
```

## 2. コードを更新したとき

```bash
cd ~/g5-hakkason-202612
git pull
pip install -r requirements.txt   # requirements.txt を変えたときだけ
```

そのあと「Web」タブの「Reload」を押す。
DB(`*.db`)と秘密鍵(`.flask-secret-key`)は .gitignore に入っているので、`git pull` しても消えない。

## 3. 注意

- 無料プランは3か月ごとに「Web」タブの「Run until 3 months from today」を押さないと止まる
- 無料プランは外部への通信が許可リスト制なので、「Claudeにもっと聞く」(Anthropic API)は動かないことがある
- Claude 機能を使うときは、WSGI ファイルの `ANTHROPIC_API_KEY` の行の `#` を外してキーを入れる(GitHub には書かない)
- 今は Vercel + Neon で公開する方針(`説明書/Vercel公開手順.md`)。こちらは予備の手順で、DATABASE_URL を設定しなければ SQLite のまま PythonAnywhere でも動く
- 困ったら「Web」タブの **Error log** を見る
