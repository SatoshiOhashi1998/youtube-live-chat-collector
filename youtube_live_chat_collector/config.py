import os
from pathlib import Path

from dotenv import load_dotenv

from myutils.youtube_api.youtube_db import YouTubeDB

from .channel import Channel

load_dotenv()

YOUTUBE_DB_PATH = os.getenv("YOUTUBE_DB_PATH", "youtube.db")
COMMENTS_DB_PATH = os.getenv("COMMENTS_DB_PATH", "data/comments.db")

JSON_DIRECTORY = Path(os.getenv("JSON_DIRECTORY", "data/live_chat"))
FILTERED_DATA = os.getenv("FILTERED_DATA", "data/comments.csv")

PUBLISHED_AFTER_DATE = os.getenv("PUBLISHED_AFTER_DATE")
PUBLISHED_BEFORE_DATE = os.getenv("PUBLISHED_BEFORE_DATE")

# 例: COMMENT_KEYWORD=かわいい,草,面白い
COMMENT_KEYWORD = os.getenv("COMMENT_KEYWORD", "")
COMMENT_KEYWORDS = [
    keyword.strip()
    for keyword in COMMENT_KEYWORD.split(",")
    if keyword.strip()
]

SUB_KEYWORD = os.getenv("SUB_KEYWORD", "")
SUB_DATAS = os.getenv("SUB_DATAS", "data/sub_comments.csv")

COOKIES_FILE = os.getenv("COOKIES_FILE", "cookies.txt")


def validate() -> None:
    if not COMMENT_KEYWORDS:
        raise ValueError(
            "COMMENT_KEYWORD is required. "
            "Specify one or more keywords separated by commas."
        )


def get_channels(
    db_path: str | Path | None = None,
    *,
    tag: str | None = None,
) -> list[Channel]:
    """YOUTUBE_DB_PATH の channels テーブルからチャンネル一覧を取得する。

    tag が指定された場合は、そのタグが登録されたチャンネルだけを返す。
    """
    target_path = Path(db_path or YOUTUBE_DB_PATH)
    if not target_path.is_file():
        raise FileNotFoundError(
            f"YouTube DBが見つかりません: {target_path} "
            "(YOUTUBE_DB_PATHを確認してください)"
        )

    db = YouTubeDB(db_path=str(target_path))
    channels = db.list_all_channels()
    if tag is not None:
        channels = [
            channel
            for channel in channels
            if tag in channel.get("tags", [])
        ]

    return [
        Channel(
            channel_name=channel["channel_title"],
            channel_id=channel["channel_id"],
        )
        for channel in channels
    ]


def find_channels_by_name(
    partial_name: str,
    db_path: str | Path | None = None,
) -> list[Channel]:
    """DBに登録されたチャンネルを名前の部分一致で検索する。"""
    channels = get_channels(db_path)

    return [
        channel
        for channel in channels
        if partial_name.casefold() in channel.channel_name.casefold()
    ]
