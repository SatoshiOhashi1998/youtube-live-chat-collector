from pathlib import Path

import pytest

from youtube_live_chat_collector.channel import Channel
from youtube_live_chat_collector.comments_db import CommentsDB
from youtube_live_chat_collector.live_chat import DownloadResult
import youtube_live_chat_collector.pipeline as pipeline


def video(video_id="video1", *, is_live_broadcast=True):
    return {
        "video_id": video_id,
        "title": f"動画 {video_id}",
        "channel_id": "channel1",
        "channel": "テストチャンネル",
        "published_at": "2026-09-01T00:00:00Z",
        "duration": 120,
        "is_live_broadcast": is_live_broadcast,
        "url": f"https://www.youtube.com/watch?v={video_id}",
    }


def setup_common(monkeypatch, videos):
    monkeypatch.setattr(
        pipeline,
        "get_target_videos",
        lambda *args, **kwargs: videos,
    )
    monkeypatch.setattr(
        pipeline,
        "JSON_DIRECTORY",
        Path("json-output"),
    )
    monkeypatch.setattr(
        pipeline,
        "COOKIES_FILE",
        "cookies.txt",
    )


def test_process_channel_excludes_non_live_video(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video("video1", is_live_broadcast=False)])

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 1, "retry": 0}
    assert db.is_excluded("video1")


def test_process_channel_skips_completed_job(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    db.mark_completed("video1")
    setup_common(monkeypatch, [video("video1")])

    download = lambda *args, **kwargs: (_ for _ in ()).throw(
        AssertionError("download should not be called")
    )
    monkeypatch.setattr(pipeline, "download_live_chat", download)

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 1, "excluded": 0, "retry": 0}


def test_process_channel_skips_excluded_job(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    db.mark_excluded("video1")
    setup_common(monkeypatch, [video("video1")])

    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("download should not be called")
        ),
    )

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 1, "retry": 0}


def test_process_channel_marks_no_chat_as_excluded(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video()])
    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: DownloadResult(pipeline.NO_CHAT, error="no chat"),
    )

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 1, "retry": 0}
    assert db.is_excluded("video1")


def test_process_channel_keeps_retryable_job_pending(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video()])
    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: DownloadResult(
            pipeline.RETRY,
            error="temporary error",
        ),
    )

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 0, "retry": 1}
    assert not db.is_completed("video1")
    assert not db.is_excluded("video1")


def test_process_channel_saves_comments_deletes_json_and_completes(
    monkeypatch,
    tmp_path,
):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video()])

    json_path = tmp_path / "video1.json"
    json_path.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: DownloadResult(
            pipeline.SUCCESS,
            json_path=json_path,
        ),
    )

    comments = [
        {
            "video_id": "video1",
            "timestamp": "00:00:01",
            "comment": "かわいい",
            "author_name": "太郎",
            "title": "動画 video1",
            "channel": "テストチャンネル",
            "url": "https://www.youtube.com/watch?v=video1",
            "date": "2026-09-01T00:00:00Z",
        }
    ]
    monkeypatch.setattr(pipeline, "extract_comments", lambda *args: comments)
    deleted = []
    monkeypatch.setattr(
        pipeline,
        "delete_video_json",
        lambda video_id, output_dir: deleted.append((video_id, Path(output_dir))),
    )

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 1, "excluded": 0, "retry": 0}
    assert db.is_completed("video1")
    assert not db.is_excluded("video1")
    assert db.get_all_comments()[0]["comment"] == "かわいい"
    assert deleted == [("video1", Path("json-output"))]


def test_process_channel_keeps_job_pending_on_processing_error(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video()])

    json_path = tmp_path / "video1.json"
    json_path.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: DownloadResult(
            pipeline.SUCCESS,
            json_path=json_path,
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "extract_comments",
        lambda *args: (_ for _ in ()).throw(RuntimeError("parse failed")),
    )
    delete = lambda *args: (_ for _ in ()).throw(
        AssertionError("JSON must not be deleted after failed processing")
    )
    monkeypatch.setattr(pipeline, "delete_video_json", delete)

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 0, "retry": 1}
    assert not db.is_completed("video1")
    assert not db.is_excluded("video1")
    assert json_path.exists()


def test_process_channel_handles_unknown_download_status(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    setup_common(monkeypatch, [video()])
    monkeypatch.setattr(
        pipeline,
        "download_live_chat",
        lambda *args, **kwargs: DownloadResult("unknown"),
    )

    result = pipeline.process_channel(
        "channel1",
        "2026-09-01",
        "2026-09-01",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 1, "completed": 0, "excluded": 0, "retry": 1}


def test_process_channels_aggregates_stats(monkeypatch, tmp_path):
    db = CommentsDB(tmp_path / "comments.db")
    channels = [
        Channel("チャンネルA", "UC001"),
        Channel("チャンネルB", "UC002"),
    ]

    calls = []
    stats = {
        "UC001": {"total": 2, "completed": 1, "excluded": 1, "retry": 0},
        "UC002": {"total": 3, "completed": 2, "excluded": 0, "retry": 1},
    }

    def fake_process_channel(**kwargs):
        calls.append(kwargs)
        return stats[kwargs["channel_id"]]

    monkeypatch.setattr(pipeline, "process_channel", fake_process_channel)

    result = pipeline.process_channels(
        channels,
        "2026-09-01",
        "2026-09-02",
        keywords=["かわいい"],
        db=db,
    )

    assert result == {"total": 5, "completed": 3, "excluded": 1, "retry": 1}
    assert [call["channel_id"] for call in calls] == ["UC001", "UC002"]
    assert all(call["db"] is db for call in calls)
    assert all(call["keywords"] == ["かわいい"] for call in calls)


def test_get_target_channels_uses_database_channels(monkeypatch):
    channels = [
        Channel("チャンネルA", "UC001"),
        Channel("チャンネルB", "UC002"),
    ]
    calls = []
    monkeypatch.setattr(
        pipeline,
        "get_channels",
        lambda **kwargs: calls.append(kwargs) or channels,
    )

    with pytest.raises(ValueError, match="channel_id または tag"):
        pipeline._get_target_channels()
    assert calls == []


def test_get_target_channels_filters_by_channel_id(monkeypatch):
    channels = [
        Channel("チャンネルA", "UC001"),
        Channel("チャンネルB", "UC002"),
    ]
    monkeypatch.setattr(pipeline, "get_channels", lambda **kwargs: channels)

    assert pipeline._get_target_channels("UC002") == [
        ("UC002", "チャンネルB")
    ]


def test_get_target_channels_rejects_unknown_channel_id(monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "get_channels",
        lambda **kwargs: [Channel("チャンネルA", "UC001")],
    )

    with pytest.raises(ValueError, match="YouTube DBに登録されていません"):
        pipeline._get_target_channels("UNKNOWN")


def test_get_target_channels_rejects_blank_channel_id(monkeypatch):
    monkeypatch.setattr(pipeline, "get_channels", lambda **kwargs: [])

    with pytest.raises(ValueError, match="空文字列"):
        pipeline._get_target_channels("   ")


def test_get_target_channels_filters_current_by_tag(monkeypatch):
    channels = [Channel("ぶいすぽA", "UC001"), Channel("その他", "UC002")]
    calls = []

    def fake_get_channels(*, tag=None):
        calls.append(tag)
        return channels[:1] if tag == "ぶいすぽ" else []

    monkeypatch.setattr(pipeline, "get_channels", fake_get_channels)

    assert pipeline._get_target_channels(tag="ぶいすぽ") == [("UC001", "ぶいすぽA")]
    assert calls == ["ぶいすぽ"]


def test_process_historical_channels_requires_channel_id():
    with pytest.raises(ValueError, match="--channel-id"):
        pipeline.process_historical_channels("2026-01-01", "2026-01-02")


def test_process_current_channels_uses_vspo_tag(monkeypatch):
    monkeypatch.setattr(pipeline, "_get_target_channels", lambda **kwargs: (
        [("UC001", "ぶいすぽA")] if kwargs == {"tag": "ぶいすぽ"} else []
    ))
    monkeypatch.setattr(pipeline, "CommentsDB", lambda: object())
    monkeypatch.setattr(pipeline, "create_youtube_api", lambda: object())
    monkeypatch.setattr(
        pipeline,
        "sync_current_channel",
        lambda **kwargs: type("SyncResult", (), {"success": True, "start_date": None, "end_date": None})(),
    )

    result = pipeline.process_current_channels()

    assert result["total"] == 1
    assert result["completed"] == 1


def test_process_historical_channels_refreshes_then_processes_chats(monkeypatch):
    api = object()
    db = object()
    calls = []

    monkeypatch.setattr(
        pipeline,
        "_get_target_channels",
        lambda channel_id: [("UC001", "テストチャンネル")],
    )
    monkeypatch.setattr(pipeline, "CommentsDB", lambda: db)
    monkeypatch.setattr(pipeline, "create_youtube_api", lambda: api)

    def refresh(**kwargs):
        calls.append(("refresh", kwargs))
        return True

    def process(**kwargs):
        calls.append(("process", kwargs))
        return {"total": 3, "completed": 2, "excluded": 1, "retry": 0}

    monkeypatch.setattr(pipeline, "refresh_historical_channel", refresh)
    monkeypatch.setattr(pipeline, "process_channel", process)

    result = pipeline.process_historical_channels(
        "2026-01-01",
        "2026-12-01",
        channel_id="UC001",
    )

    assert result == {
        "total": 1,
        "completed": 1,
        "failed": 0,
        "videos_total": 3,
        "videos_completed": 2,
        "videos_excluded": 1,
        "videos_retry": 0,
    }
    assert calls[0][0] == "refresh"
    assert calls[0][1]["api"] is api
    assert calls[1][0] == "process"
    assert calls[1][1]["api"] is api
    assert calls[1][1]["db"] is db
    assert calls[1][1]["sync_metadata"] is False


def test_process_historical_channels_marks_video_retries_as_failure(monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "_get_target_channels",
        lambda channel_id: [("UC001", "テストチャンネル")],
    )
    monkeypatch.setattr(pipeline, "CommentsDB", lambda: object())
    monkeypatch.setattr(pipeline, "create_youtube_api", lambda: object())
    monkeypatch.setattr(pipeline, "refresh_historical_channel", lambda **kwargs: True)
    monkeypatch.setattr(
        pipeline,
        "process_channel",
        lambda **kwargs: {
            "total": 2, "completed": 1, "excluded": 0, "retry": 1
        },
    )

    result = pipeline.process_historical_channels(
        "2026-01-01",
        "2026-12-01",
        channel_id="UC001",
    )

    assert result["completed"] == 0
    assert result["failed"] == 1
    assert result["videos_retry"] == 1


def test_process_historical_channels_skips_chat_processing_when_refresh_fails(
    monkeypatch,
):
    monkeypatch.setattr(
        pipeline,
        "_get_target_channels",
        lambda channel_id: [("UC001", "テストチャンネル")],
    )
    monkeypatch.setattr(pipeline, "CommentsDB", lambda: object())
    monkeypatch.setattr(pipeline, "create_youtube_api", lambda: object())
    monkeypatch.setattr(pipeline, "refresh_historical_channel", lambda **kwargs: False)
    monkeypatch.setattr(
        pipeline,
        "process_channel",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("chat processing must not run after refresh failure")
        ),
    )

    result = pipeline.process_historical_channels(
        "2026-01-01",
        "2026-12-01",
        channel_id="UC001",
    )

    assert result["failed"] == 1
    assert result["videos_total"] == 0
