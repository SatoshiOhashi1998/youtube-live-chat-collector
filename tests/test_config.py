import pytest

from myutils.youtube_api.youtube_db import YouTubeDB

import youtube_live_chat_collector.config as config


def create_youtube_db(path, channels):
    db = YouTubeDB(db_path=str(path))
    for channel in channels:
        db.upsert_channel(channel)
    return db


def test_get_channels_reads_youtube_database(tmp_path):
    db_path = tmp_path / "youtube.db"
    create_youtube_db(
        db_path,
        [
            {
                "channel_id": "UC001",
                "channel_title": "チャンネルA",
            },
            {
                "channel_id": "UC002",
                "channel_title": "チャンネルB",
            },
        ],
    )

    channels = config.get_channels(db_path)

    assert channels == [
        config.Channel("チャンネルA", "UC001"),
        config.Channel("チャンネルB", "UC002"),
    ]


def test_get_channels_includes_channels_without_cached_videos(tmp_path):
    db_path = tmp_path / "youtube.db"
    create_youtube_db(
        db_path,
        [
            {
                "channel_id": "UC001",
                "channel_title": "動画あり",
            },
            {
                "channel_id": "UC002",
                "channel_title": "動画なし",
            },
        ],
    )

    channels = config.get_channels(db_path)

    assert [channel.channel_id for channel in channels] == ["UC001", "UC002"]


def test_find_channels_by_name_is_case_insensitive(tmp_path):
    db_path = tmp_path / "youtube.db"
    create_youtube_db(
        db_path,
        [
            {
                "channel_id": "UC001",
                "channel_title": "Python Channel",
            },
            {
                "channel_id": "UC002",
                "channel_title": "Another Channel",
            },
            {
                "channel_id": "UC003",
                "channel_title": "python live",
            },
        ],
    )

    result = config.find_channels_by_name("PYTHON", db_path)

    assert [channel.channel_id for channel in result] == ["UC001", "UC003"]


def test_find_channels_by_name_returns_empty_when_not_found(tmp_path):
    db_path = tmp_path / "youtube.db"
    create_youtube_db(
        db_path,
        [
            {
                "channel_id": "UC001",
                "channel_title": "チャンネルA",
            },
        ],
    )

    assert config.find_channels_by_name("存在しない", db_path) == []


def test_validate_succeeds_when_keywords_exist(monkeypatch):
    monkeypatch.setattr(config, "COMMENT_KEYWORDS", ["かわいい"])

    config.validate()


def test_validate_raises_when_keywords_are_empty(monkeypatch):
    monkeypatch.setattr(config, "COMMENT_KEYWORDS", [])

    with pytest.raises(ValueError, match="COMMENT_KEYWORD is required"):
        config.validate()



def test_get_channels_raises_when_database_is_missing(tmp_path):
    missing_db = tmp_path / "missing.db"

    with pytest.raises(FileNotFoundError, match="YOUTUBE_DB_PATH"):
        config.get_channels(missing_db)


def test_get_channels_filters_by_exact_tag(tmp_path):
    db_path = tmp_path / "youtube.db"
    db = create_youtube_db(
        db_path,
        [
            {"channel_id": "UC001", "channel_title": "ぶいすぽA"},
            {"channel_id": "UC002", "channel_title": "その他"},
            {"channel_id": "UC003", "channel_title": "ぶいすぽB"},
        ],
    )
    db.update_channel_tags("UC001", ["ぶいすぽ", "ゲーム"])
    db.update_channel_tags("UC002", ["ゲーム"])
    db.update_channel_tags("UC003", ["ぶいすぽ"])

    channels = config.get_channels(db_path, tag="ぶいすぽ")

    assert [channel.channel_id for channel in channels] == ["UC001", "UC003"]
