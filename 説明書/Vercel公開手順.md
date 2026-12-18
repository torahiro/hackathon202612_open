# Vercel で公開する手順(Neon でデータを保存)

Vercel はサーバーが止まるたびに中のファイルが消えるので、
ログイン情報・チーム・チームボード・Revive の投稿は **Neon(Postgres)** に保存する。

- `DATABASE_URL` がある(Vercel 上)→ Neon に保存
- `DATABASE_URL` がない(手元の開発)→ 今までどおり SQLite ファイル(`users.db` など)

1つの Neon の中で、アプリごとに「スキーマ」を分けている(テーブル名がぶつからないように)。

| アプリ | スキーマ |
|---|---|
| ハッカソンを探す(/finder/) | `finder` |
| 探すの中のチームボード | `finder_baton` |
| バトン単体(/baton/) | `baton` |
| Revive(/showcase/) | `revive` |

テーブルは最初のアクセスで自動で作られる。

## 1. 最初の1回だけ

1. Vercel で使うプロジェクトを1つ決める(例: `g5-hakkason-202612-8cuq`)
2. そのプロジェクトの **Storage** タブ →「Create Database」→ **Neon** を選ぶ
   - 無料プランでOK。リージョンは Vercel の関数と近い場所(例: Washington, D.C. / iad1)
   - 「Connect Project」でこのプロジェクトにつなぐ(Production と Preview にチェック)
   - これで `DATABASE_URL` と `DATABASE_URL_UNPOOLED` が環境変数に自動で入る
3. **Settings → Environment Variables** で次を追加する(Production)

| 名前 | 値 |
|---|---|
| `SECRET_KEY` | 長いランダムな文字列(下のコマンドで作る) |
| `SESSION_COOKIE_SECURE` | `1` |
| `ANTHROPIC_API_KEY` | 「Claudeにもっと聞く」を使うときだけ |

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`SECRET_KEY` を入れ忘れても DB の接続情報から自動で同じ鍵を作るので動くが、入れておくほうが安全。
**一度決めたら変えない**(変えると全員ログアウトになる)。

4. **Deployments** タブ → 最新のデプロイの「…」→ **Redeploy**(環境変数を反映するため)
5. `https://<プロジェクト>.vercel.app/finder/` を開いて、登録 → チーム作成 → チーム開発ボード、を試す

## 2. 大会のサンプルを入れる(チーム作成には大会が1件以上必要)

画面の「大会を登録」から登録してもよい。サンプルを入れるなら、手元のパソコンで:

```bash
cd "開発(プログラミング)/ハッカソンを探す"
DATABASE_URL='Neon の接続文字列' flask --app app seed
```

接続文字列は Vercel の Storage → Neon の画面(または Settings → Environment Variables)で確認できる。
**GitHub やチャットには貼らない。**

## 3. 「Deployment Blocked」が出るとき

Vercel の無料(Hobby)プランは、**非公開リポジトリで Vercel アカウントの持ち主以外のコミット**をデプロイしない。
コードのエラーではない。次のどれかで解決する。

- **Vercel アカウントの持ち主(torahiro)が GitHub でマージする**(マージコミットの作者が持ち主になる)
- コミットに使っているメールアドレスを GitHub アカウントに登録・確認しておく
- リポジトリを公開(Public)にする
- Vercel を Pro プランにしてメンバーを追加する

また、同じリポジトリに Vercel プロジェクトが8個つながっていると、毎回8個分の通知が来る。
使わないプロジェクトは Settings → Git から接続を外すか削除する。

## 4. コードを更新したとき

GitHub の main に入れば Vercel が自動でデプロイする。データ(Neon)は消えない。

## 5. 困ったとき

- Vercel の **Logs** タブにエラーが出る
- 「DATABASE_URL がありません。Vercel ではデータが消えます」と出ていたら、手順1の Neon の接続ができていない
- Neon の中身は Vercel の Storage → Neon →「Open in Neon」→ SQL Editor で見られる
  (例: `SELECT * FROM finder.users;`)
