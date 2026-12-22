from typing import Literal, get_args

EmojiReaction = Literal[
    # "😂", "😎", "😮", "😢", "😡", "👏", "❤️", "🔥", "💪", "🤔", "🎉", "😀"
    "😂", "😡"
]
REACTIONS: tuple[str, ...] = get_args(EmojiReaction)
