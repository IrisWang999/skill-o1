#!/usr/bin/env python3
"""Publish pre-formatted HTML to WeChat Official Account.

Adapted from WeChat Article Publisher 1.0.0 for the chadan-auto workflow.
Accepts already-styled HTML (from template.html) without re-formatting.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None
    BeautifulSoup = None

TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"
DRAFT_ADD_URL = "https://api.weixin.qq.com/cgi-bin/draft/add"
PUBLISH_SUBMIT_URL = "https://api.weixin.qq.com/cgi-bin/freepublish/submit"
PUBLISH_GET_URL = "https://api.weixin.qq.com/cgi-bin/freepublish/get"
MATERIAL_ADD_URL = "https://api.weixin.qq.com/cgi-bin/material/add_material"


class WeChatPublishError(RuntimeError):
    pass


def ensure_dependencies() -> None:
    if not all([requests, BeautifulSoup]):
        raise RuntimeError(
            "依赖未安装。请运行: pip install -r scripts/requirements.txt"
        )


def install_dependencies() -> None:
    req = Path(__file__).resolve().parent / "requirements.txt"
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(req)])


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise RuntimeError(f"配置文件不存在: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data.get("wechat"), dict):
        return data
    raise RuntimeError("配置文件缺少 wechat 配置")


def trim_utf8_bytes(text: str, max_bytes: int) -> str:
    raw = (text or "").encode("utf-8")
    if len(raw) <= max_bytes:
        return text or ""
    return raw[:max_bytes].decode("utf-8", errors="ignore")


def extract_digest(html: str) -> str:
    """Extract plain-text digest from HTML for the article summary."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:120]


class WeChatClient:
    def __init__(self, app_id: str, app_secret: str, timeout: int = 30):
        self.app_id = app_id
        self.app_secret = app_secret
        self.timeout = timeout

    def get_token(self) -> str:
        resp = requests.get(
            TOKEN_URL,
            params={
                "grant_type": "client_credential",
                "appid": self.app_id,
                "secret": self.app_secret,
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"get_token failed: {data}")
        token = data.get("access_token", "")
        if not token:
            raise WeChatPublishError("get_token: missing access_token")
        return token

    def _post_json(self, url: str, params: dict, payload: dict) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        resp = requests.post(
            url,
            params=params,
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return json.loads(resp.content.decode("utf-8"))

    def upload_image_from_path(self, token: str, image_path: Path) -> str:
        with image_path.open("rb") as fh:
            files = {"media": (image_path.name, fh, "image/jpeg")}
            resp = requests.post(
                MATERIAL_ADD_URL,
                params={"access_token": token, "type": "image"},
                files=files,
                timeout=self.timeout,
            )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"upload image failed: {data}")
        return data.get("media_id", "")

    def upload_image_from_url(self, token: str, image_url: str) -> str:
        img = requests.get(image_url, timeout=self.timeout)
        img.raise_for_status()
        content_type = img.headers.get("Content-Type", "image/jpeg")
        files = {"media": ("thumb.jpg", img.content, content_type)}
        resp = requests.post(
            MATERIAL_ADD_URL,
            params={"access_token": token, "type": "image"},
            files=files,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"upload image from url failed: {data}")
        return data.get("media_id", "")

    def add_draft(
        self,
        token: str,
        title: str,
        author: str,
        digest: str,
        content_html: str,
        thumb_media_id: str,
    ) -> str:
        safe_title = title[:64].strip() or "未命名文章"
        safe_author = trim_utf8_bytes(author, 16)
        safe_digest = re.sub(r"\s+", " ", digest).strip()[:120]

        payload = {
            "articles": [
                {
                    "title": safe_title,
                    "author": safe_author,
                    "digest": safe_digest,
                    "content": content_html,
                    "content_source_url": "",
                    "thumb_media_id": thumb_media_id,
                    "need_open_comment": 1,
                    "only_fans_can_comment": 0,
                }
            ]
        }
        data = self._post_json(DRAFT_ADD_URL, {"access_token": token}, payload)
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"draft add failed: {data}")
        media_id = data.get("media_id", "")
        if not media_id:
            raise WeChatPublishError("draft add: missing media_id")
        return media_id

    def submit_publish(self, token: str, media_id: str) -> str:
        data = self._post_json(
            PUBLISH_SUBMIT_URL,
            {"access_token": token},
            {"media_id": media_id},
        )
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"publish submit failed: {data}")
        return data.get("publish_id", "")

    def get_publish_status(self, token: str, publish_id: str) -> dict:
        data = self._post_json(
            PUBLISH_GET_URL,
            {"access_token": token},
            {"publish_id": publish_id},
        )
        if data.get("errcode", 0) != 0:
            raise WeChatPublishError(f"publish get failed: {data}")
        return data


def generate_cover_image(title: str, output_path: Path) -> Path | None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None

    width, height = 900, 383
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    top, bottom = (91, 130, 109), (214, 168, 65)
    for y in range(height):
        r = y / max(1, height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * r) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)

    font = ImageFont.load_default()
    for candidate in [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "C:\\Windows\\Fonts\\msyhbd.ttc",
    ]:
        try:
            font = ImageFont.truetype(candidate, 48)
            break
        except Exception:
            continue

    line = title[:20] + ("..." if len(title) > 20 else "")
    draw.text((50, 150), line, fill=(255, 255, 255), font=font)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "JPEG", quality=92)
    return output_path


def parse_args() -> argparse.Namespace:
    default_config = Path(__file__).resolve().parent.parent / "config.json"
    parser = argparse.ArgumentParser(
        description="Publish pre-formatted HTML to WeChat Official Account"
    )
    parser.add_argument("--html-file", required=True, help="Pre-formatted HTML file")
    parser.add_argument("--title", required=True, help="Article title")
    parser.add_argument("--config", default=str(default_config))
    parser.add_argument("--author", default="")
    parser.add_argument("--cover-image", default="", help="Local cover image path")
    parser.add_argument("--cover-url", default="", help="Cover image URL (mmbiz.qpic.cn)")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--install", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.install:
        install_dependencies()
        print(json.dumps({"success": True, "installed": True}, ensure_ascii=False))
        return

    ensure_dependencies()

    html_path = Path(args.html_file).resolve()
    if not html_path.exists():
        raise RuntimeError(f"HTML 文件不存在: {html_path}")

    content_html = html_path.read_text(encoding="utf-8")
    title = args.title.strip()[:64] or "未命名文章"
    digest = extract_digest(content_html)

    if args.dry_run:
        print(json.dumps({
            "success": True,
            "mode": "dry-run",
            "title": title,
            "digest": digest,
            "html_file": str(html_path),
            "html_length": len(content_html),
        }, ensure_ascii=False))
        return

    cfg = load_config(Path(args.config))
    wechat_cfg = cfg["wechat"]
    app_id = (wechat_cfg.get("app_id") or "").strip()
    app_secret = (wechat_cfg.get("app_secret") or "").strip()
    if not app_id or not app_secret:
        raise RuntimeError("配置缺少 wechat.app_id 或 wechat.app_secret")

    author = (args.author or wechat_cfg.get("author") or "").strip()
    client = WeChatClient(app_id=app_id, app_secret=app_secret, timeout=args.timeout)
    token = client.get_token()

    thumb_media_id = ""
    if args.cover_image:
        cover_path = Path(args.cover_image).resolve()
        if cover_path.exists():
            thumb_media_id = client.upload_image_from_path(token, cover_path)
    elif args.cover_url:
        thumb_media_id = client.upload_image_from_url(token, args.cover_url)

    if not thumb_media_id:
        generated = generate_cover_image(
            title,
            html_path.parent / "assets" / "generated_cover.jpg",
        )
        if generated and generated.exists():
            thumb_media_id = client.upload_image_from_path(token, generated)

    if not thumb_media_id:
        raise RuntimeError(
            "无法获取封面素材，请通过 --cover-image 或 --cover-url 指定封面图"
        )

    draft_media_id = client.add_draft(
        token=token,
        title=title,
        author=author,
        digest=digest,
        content_html=content_html,
        thumb_media_id=thumb_media_id,
    )

    result: dict[str, Any] = {
        "success": True,
        "title": title,
        "draft_media_id": draft_media_id,
    }

    if args.publish:
        publish_id = client.submit_publish(token, draft_media_id)
        result["publish_id"] = publish_id
        if args.status:
            result["status"] = client.get_publish_status(token, publish_id)

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps(
            {"success": False, "error": str(exc), "type": type(exc).__name__},
            ensure_ascii=False,
        ))
        sys.exit(1)
