import socket, smtplib, tempfile
from pathlib import Path
from email.message import EmailMessage
from aiosmtpd.controller import Controller
from backend.app.services import mail


def test_genuine_local_smtp_acceptance(monkeypatch):
    class Sink:
        received = []

        async def handle_DATA(self, server, session, envelope):
            self.received.append(envelope.original_content)
            return "250 Accepted locally"

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    sink = Sink()
    controller = Controller(sink, hostname="127.0.0.1", port=port)
    controller.start()
    try:
        monkeypatch.setenv("EMAIL_TRANSPORT", "local_smtp")
        monkeypatch.setenv("LOCAL_SMTP_PORT", str(port))
        monkeypatch.setattr(mail, "DATA", Path(tempfile.mkdtemp()))
        msg = EmailMessage()
        msg["From"] = "sentinel@localhost"
        msg["To"] = "ops@example.test"
        msg["Subject"] = "Local acceptance"
        msg.set_content("Actual SMTP transport test")
        assert mail.deliver(msg, 999) == "accepted_by_local_smtp"
        assert b"Actual SMTP transport test" in sink.received[0]
    finally:
        controller.stop()


def test_smtp_sink_persists_and_deduplicates(monkeypatch, tmp_path):
    import asyncio
    from types import SimpleNamespace
    from tools.local_mail_receiver import main as receiver

    monkeypatch.setattr(receiver, "DATA", tmp_path)
    msg = EmailMessage()
    msg["From"] = "sentinel@localhost"
    msg["To"] = "ops@example.test"
    msg["Subject"] = "Actual sink persistence"
    msg["Message-ID"] = "<test-only-unique@localhost>"
    msg.set_content("Persistent body")
    envelope = SimpleNamespace(
        original_content=msg.as_bytes(),
        mail_from="sentinel@localhost",
        rcpt_tos=["ops@example.test"],
    )
    sink = receiver.Sink()
    assert asyncio.run(sink.handle_DATA(None, None, envelope)).startswith("250")
    assert asyncio.run(sink.handle_DATA(None, None, envelope)).startswith("250")
    assert len(list((tmp_path / "smtp-inbox").glob("*.eml"))) == 1
    assert len(list((tmp_path / "smtp-inbox").glob("*.json"))) == 1
