"""前端第 10 步：後端直接提供建置好的 Flutter 網頁。"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path: Path, web_dir: Path) -> TestClient:
    return TestClient(create_app(f"sqlite:///{tmp_path / 'test.db'}", str(web_dir)))


def test_serves_index_and_assets(tmp_path: Path) -> None:
    """有 index.html 時，/ 回傳網頁，其他檔案也拿得到。"""
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>flutter</html>", encoding="utf-8")
    (web / "main.dart.js").write_text("// js", encoding="utf-8")
    with _client(tmp_path, web) as client:
        assert "flutter" in client.get("/").text
        assert client.get("/main.dart.js").text == "// js"


def test_api_still_wins_over_web(tmp_path: Path) -> None:
    """網頁掛在 / 不會蓋掉 API 與健康檢查。"""
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html></html>", encoding="utf-8")
    with _client(tmp_path, web) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert "clock" in client.get("/api/state").json()
        with client.websocket_connect("/ws") as ws:
            assert "household" in ws.receive_json()


def test_hint_when_not_built(tmp_path: Path) -> None:
    """還沒 flutter build web 時，/ 回傳提示文字。"""
    with _client(tmp_path, tmp_path / "missing") as client:
        assert "flutter build web" in client.get("/").json()["message"]
