import json
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread
from urllib.parse import quote

from rig_state_fsm import web


def test_large_csv_is_streamed_to_disk(tmp_path, monkeypatch):
    source = tmp_path / "large.csv"
    with source.open("wb") as stream:
        stream.write(b"TIMESTAMP,Value\n")
        line = b"2026-01-01,123456789\n"
        block = line * 50_000
        for _ in range(28):
            stream.write(block)
    assert source.stat().st_size > 25 * 1024 * 1024

    def check_upload(options, run_dir):
        assert options == {"mode": "stage2", "well": "FORGE – test"}
        with source.open("rb") as expected, (run_dir / "input.csv").open("rb") as received:
            while chunk := expected.read(1024 * 1024):
                assert received.read(len(chunk)) == chunk
            assert not received.read(1)
        return {"status": "complete"}

    monkeypatch.setattr(web, "analyze", check_upload)
    with HTTPServer(("127.0.0.1", 0), web.WorkbenchHandler) as server:
        server.output_root = tmp_path
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with source.open("rb") as body:
                connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                try:
                    connection.request("POST", "/analyze", body, headers={
                        "Content-Type": "text/csv",
                        "Content-Length": str(source.stat().st_size),
                        "X-FSM-Options": quote(json.dumps({"mode": "stage2", "well": "FORGE – test"})),
                    })
                    response = connection.getresponse()
                    result = json.loads(response.read())
                    assert response.status == 200, result
                    assert result["status"] == "complete"
                    assert not (tmp_path / result["run"] / "input.csv").exists()
                finally:
                    connection.close()
        finally:
            server.shutdown()
            thread.join()
