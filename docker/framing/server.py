"""Single-consumer inference worker. Only the private Unix socket is shared with Row 9."""
import argparse
import logging
import socket
import socketserver
import struct
from pathlib import Path

from siglip import SiglipFramer


class FrameRequest(socketserver.StreamRequestHandler):
    timeout = 6

    def handle(self):
        # R9F1, one face-presence byte, then exactly one 384-square RGB image.
        header = self.rfile.read(5)
        if header not in (b"R9F1\x00", b"R9F1\x01"):
            return
        rgb = self.rfile.read(384 * 384 * 3)
        if len(rgb) != 384 * 384 * 3:
            return
        box = self.server.framer.region(rgb, bool(header[4]))
        self.wfile.write(struct.pack("!4f", *box))


def serve(path, framer):
    if path.is_socket():
        # Remove a stale socket after a hard stop, never a live listener or regular file.
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as check:
            check.settimeout(1)
            try:
                check.connect(str(path))
            except ConnectionRefusedError:
                path.unlink()
            else:
                raise RuntimeError("Framing worker already running")
    with socketserver.UnixStreamServer(str(path), FrameRequest) as server:
        server.framer = framer
        # Row 9 may run under another UID. Only share this volume with that container.
        path.chmod(0o666)
        logging.info("Row 9 framing ready")
        try:
            server.serve_forever()
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("/model"))
    parser.add_argument("--socket", type=Path, default=Path("/run/row9-framing/frame.sock"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    serve(args.socket, SiglipFramer(args.model))
