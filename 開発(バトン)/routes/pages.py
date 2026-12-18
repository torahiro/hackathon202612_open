"""画面(HTML)を返すルート"""
from urllib.parse import urlencode

from flask import Blueprint, redirect, render_template, request, current_app
from flask_wtf.csrf import generate_csrf

from models import Item, Member
from .helpers import current_workspace_id

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html", baton_csrf_token=generate_csrf())


@bp.get("/to-revive")
def to_revive():
    workspace = current_workspace_id()
    title = "共有アプリ"
    if workspace is not None:
        members = Member.query.filter_by(workspace_id=workspace).order_by(Member.sort).all()
        items = Item.query.filter_by(workspace_id=workspace).order_by(Item.ts).all()
    else:
        members = Member.query.all()
        items = Item.query.all()

    team_lines = [
        "【チーム】",
        *[f"- {member.name}" + (f"（{member.role}）" if member.role else "") for member in members],
    ]
    item_lines = [
        f"- {item.text or item.done or item.next_step or item.wip or item.stuck}"
        for item in items
        if item.text or item.done or item.next_step or item.wip or item.stuck
    ]
    description = "\n".join(team_lines + ["", "【決定事項・次にやること】", *(item_lines or ["- （記録なし）"])])

    revive_url = str(current_app.config["REVIVE_URL"]).rstrip("/") + "/apps/new"
    baton_url = request.url_root.rstrip("/") + (
        f"/?workspace={workspace}" if workspace is not None else "/"
    )
    params = {
        "title": title,
        "hackathon": "ハッカソン",
        "description": description,
        "baton_url": baton_url,
    }
    return redirect(f"{revive_url}?{urlencode(params)}")
