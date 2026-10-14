import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
from astrbot.api.message_components import Image, Plain, Reply

spec = importlib.util.spec_from_file_location(
    "quote_telegram_test", Path(__file__).resolve().parents[1] / "main.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.mark.asyncio
async def test_telegram_reply_preserves_sender_text_and_local_image(tmp_path):
    path = tmp_path / "image.png"
    path.write_bytes(b"image")
    reply = Reply(
        id="1", sender_id="123", sender_nickname="Owner",
        message_str="quoted text", chain=[Plain("quoted text"), Image.fromFileSystem(str(path))],
    )
    event = SimpleNamespace(
        get_platform_name=lambda: "telegram",
        message_obj=SimpleNamespace(message=[reply]),
    )
    plugin = module.QuoteImagePlugin.__new__(module.QuoteImagePlugin)
    text, name, uid, image, title, timestamp = await plugin._get_target_info(event)
    assert (text, name, uid) == ("quoted text", "Owner", "123")
    assert image.startswith("data:image/png;base64,")
    assert timestamp
