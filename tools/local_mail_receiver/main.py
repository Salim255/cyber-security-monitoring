"""Optional offline SMTP sink. Never relays messages."""

import asyncio, json, signal, time, uuid, hashlib, os
from email import policy
from email.parser import BytesParser
from pathlib import Path
from aiosmtpd.controller import Controller

ROOT = Path(__file__).resolve().parents[2]
setting = Path(os.environ.get("APP_DATA_DIR", "data"))
DATA = (setting if setting.is_absolute() else ROOT / setting).resolve()


class Sink:
    async def handle_DATA(self, server, session, envelope):
        folder = DATA / "smtp-inbox"
        folder.mkdir(parents=True, exist_ok=True)
        msg = BytesParser(policy=policy.default).parsebytes(envelope.original_content)
        id = hashlib.sha256(
            str(msg.get("Message-ID") or uuid.uuid4()).encode()
        ).hexdigest()
        if (folder / (id + ".eml")).exists():
            return "250 Already stored locally"
        (folder / (id + ".eml")).write_bytes(envelope.original_content)
        (folder / (id + ".json")).write_text(
            json.dumps(
                {
                    "sender": envelope.mail_from,
                    "recipients": envelope.rcpt_tos,
                    "subject": str(msg["subject"]),
                    "received": time.time(),
                }
            )
        )
        return "250 Stored locally; no relay"


async def main():
    controller = Controller(
        Sink(), hostname="127.0.0.1", port=1025, data_size_limit=262144
    )
    controller.start()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in [signal.SIGINT, signal.SIGTERM]:
        signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))
    try:
        await stop.wait()
    finally:
        controller.stop()


if __name__ == "__main__":
    asyncio.run(main())
