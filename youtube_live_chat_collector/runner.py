"""CLIなどから呼び出す実行入口。"""

from .config import validate
from .pipeline import process_current_channels


def run_current(
) -> dict[str, int]:
    """最新動画の同期と、その新規同期範囲のライブチャット取得を実行する。

    Args:
        channel_id: 指定した場合はそのチャンネルのみ処理する。
            常にYouTube DBでタグ「ぶいすぽ」が付いたチャンネルを処理する。

    Returns:
        チャンネル単位の同期状況と動画単位のチャット処理統計。
    """
    validate()
    stats = process_current_channels()

    print("\n=== Current sync and live-chat collection ===")
    print("channels:        tag=ぶいすぽ")
    print(f"channel success: {stats['completed']}")
    print(f"channel failed:  {stats['failed']}")
    print(f"channel total:   {stats['total']}")
    print(f"videos found:    {stats['videos_total']}")
    print(f"videos complete: {stats['videos_completed']}")
    print(f"videos excluded: {stats['videos_excluded']}")
    print(f"videos retry:    {stats['videos_retry']}")

    return stats
