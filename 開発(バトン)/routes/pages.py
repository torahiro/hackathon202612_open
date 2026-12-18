"""画面(HTML)を返すルート"""
from urllib.parse import urlencode

from flask import Blueprint, current_app, redirect, render_template, request
from flask_wtf.csrf import generate_csrf

from models import Member, Project

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html", baton_csrf_token=generate_csrf())


@bp.get("/to-revive")
def to_revive():
    # 「Reviveに投稿」ボタン:チームの情報を入れた状態で投稿フォームを開く
    project = Project.query.filter_by(workspace_id=None).first()
    name = project.name if project else ""
    title, _, hackathon = name.partition(" / ")
    members = Member.query.filter_by(workspace_id=None).order_by(Member.sort).all()
    team = "、".join(f"{m.name}({m.role})" if m.role else m.name for m in members)
    query = urlencode({
        "title": title,
        "hackathon": hackathon,
        "description": f"【チーム】{team}" if team else "",
        "baton_url": request.url_root,
    })
    return redirect(current_app.config["REVIVE_URL"].rstrip("/") + "/apps/new?" + query)
