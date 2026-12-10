"""Optional offline SMTP sink. Never relays messages."""
import asyncio, json, signal, time, uuid
from email import policy
from email.parser import BytesParser
from pathlib import Path
from aiosmtpd.controller import Controller
ROOT=Path(__file__).resolve().parents[2]
class Sink:
    async def handle_DATA(self,server,session,envelope):
        folder=ROOT/'data'/'smtp-inbox';folder.mkdir(parents=True,exist_ok=True)
        id=str(uuid.uuid4());msg=BytesParser(policy=policy.default).parsebytes(envelope.original_content)
        (folder/(id+'.eml')).write_bytes(envelope.original_content)
        (folder/(id+'.json')).write_text(json.dumps({'sender':envelope.mail_from,'recipients':envelope.rcpt_tos,'subject':str(msg['subject']),'received':time.time()}))
        return '250 Stored locally; no relay'
async def main():
    controller=Controller(Sink(),hostname='127.0.0.1',port=1025);controller.start()
    stop=asyncio.Event();loop=asyncio.get_running_loop()
    for sig in [signal.SIGINT,signal.SIGTERM]: loop.add_signal_handler(sig,stop.set)
    try: await stop.wait()
    finally: controller.stop()
if __name__=='__main__': asyncio.run(main())
