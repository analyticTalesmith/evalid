"""The labelling tool's local HTTP API (DR-0017)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from evalid.adapters.labelling_api import create_labelling_app
from evalid.adapters.labelling_csv import CsvRatingsStore
from evalid.application.labelling import LabellingService
from evalid.cli import main
from evalid.domain.labelling import LabelCase, LabellingSetup

PORT = 8765
HEADERS = {"X-Evalid": "label"}
SETUP = LabellingSetup(("fail", "pass"), None, "adjudicated", frozenset({"judge-v1"}), 7)
CASES = (LabelCase("c1", "<b>soup</b> with cream", "dairy"), LabelCase("c2", "salad", None))


def _client(tmp_path: Path, static: Path | None = None) -> tuple[TestClient, Path]:
    ratings = tmp_path / "ratings.csv"
    ratings.write_text("case_id,rater,rating,case_type\nc1,judge-v1,fail,dairy\n", "utf-8")
    service = LabellingService(CASES, CsvRatingsStore(ratings, dimension=None), SETUP)
    app = create_labelling_app(service, static_dir=static, port=PORT)
    return TestClient(app, base_url=f"http://127.0.0.1:{PORT}"), ratings


def test_a_rater_labels_through_the_api(tmp_path: Path) -> None:
    client, ratings = _client(tmp_path)
    session = client.get("/api/session").json()
    assert session == {
        "labels": ["fail", "pass"],
        "dimension": None,
        "adjudicator": "adjudicated",
        "cases": 2,
    }
    queue = client.get("/api/queue", params={"rater": "Ann"}).json()
    assert sorted(queue["order"]) == ["c1", "c2"] and queue["labelled"] == {}
    assert queue["rater"] == "Ann" and queue["new"] is True
    case = client.get("/api/case", params={"rater": "Ann", "case_id": "c1"}).json()
    # case_type can hint at the answer, so raters never receive it (DR-0017).
    assert case == {
        "case_id": "c1",
        "content": "<b>soup</b> with cream",
        "label": None,
        "notes": "",
    }
    response = client.put(
        "/api/label",
        json={"rater": "Ann", "case_id": "c1", "label": "fail", "notes": "cream"},
        headers=HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["labelled"] == {"c1": "fail"}
    assert "c1,Ann,fail,dairy,cream" in ratings.read_text(encoding="utf-8")


def test_errors_map_to_clear_statuses(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    bad_label = client.put(
        "/api/label",
        json={"rater": "Ann", "case_id": "c1", "label": "maybe", "notes": ""},
        headers=HEADERS,
    )
    assert bad_label.status_code == 400 and "'maybe'" in bad_label.json()["detail"]
    missing = client.get("/api/case", params={"rater": "Ann", "case_id": "zz"})
    assert missing.status_code == 404
    reserved = client.get("/api/queue", params={"rater": "judge-v1"})
    assert reserved.status_code == 400


def test_a_locked_ratings_file_is_reported_not_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = _client(tmp_path)

    def refuse(_source: object, _target: object) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr("evalid.adapters.labelling_csv.os.replace", refuse)
    response = client.put(
        "/api/label",
        json={"rater": "Ann", "case_id": "c1", "label": "fail", "notes": ""},
        headers=HEADERS,
    )
    assert response.status_code == 409
    assert "Not saved" in response.json()["detail"]


def test_adjudication_through_the_api(tmp_path: Path) -> None:
    client, ratings = _client(tmp_path)
    for rater, label in (("Ann", "fail"), ("Bob", "pass")):
        client.put(
            "/api/label",
            json={"rater": rater, "case_id": "c1", "label": label, "notes": ""},
            headers=HEADERS,
        )
    for rater in ("Ann", "Bob"):
        client.put(
            "/api/label",
            json={"rater": rater, "case_id": "c2", "label": "pass", "notes": ""},
            headers=HEADERS,
        )
    items = client.get("/api/adjudication").json()["items"]
    assert [(i["case_id"], i["agreed"]) for i in items] == [("c1", False), ("c2", True)]
    assert "judge-v1" not in str(items)
    assert items[0]["content"] == "<b>soup</b> with cream"
    put = client.put(
        "/api/reference", json={"case_id": "c1", "label": "fail", "notes": ""}, headers=HEADERS
    )
    assert put.status_code == 200
    adopted = client.post("/api/adopt-agreed", headers=HEADERS).json()
    assert adopted == {"adopted": 1}
    text = ratings.read_text(encoding="utf-8")
    assert "c1,adjudicated,fail" in text and "c2,adjudicated,pass" in text


def test_foreign_hosts_are_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    for host in ("evil.example", f"evil.example:{PORT}", "127.0.0.1:9999", "localhost.evil"):
        response = client.get("/api/session", headers={"Host": host})
        assert response.status_code == 400, host
    assert client.get("/api/session", headers={"Host": f"localhost:{PORT}"}).status_code == 200


def test_changes_need_the_tool_header(tmp_path: Path) -> None:
    client, ratings = _client(tmp_path)
    before = ratings.read_text(encoding="utf-8")
    response = client.put(
        "/api/label", json={"rater": "Ann", "case_id": "c1", "label": "fail", "notes": ""}
    )
    assert response.status_code == 403
    assert client.post("/api/adopt-agreed").status_code == 403
    assert ratings.read_text(encoding="utf-8") == before


def test_no_cross_origin_headers_are_sent(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    response = client.options(
        "/api/label",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "PUT"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_the_built_interface_is_served_or_its_absence_explained(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    missing = client.get("/")
    assert missing.status_code == 503 and "npm run build" in missing.text
    static = tmp_path / "web"
    static.mkdir()
    (static / "index.html").write_text("<!doctype html><title>Labelling</title>", "utf-8")
    built, _ = _client(tmp_path, static)
    page = built.get("/")
    assert page.status_code == 200 and "Labelling" in page.text
    assert page.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in page.headers["content-security-policy"]


def test_cli_refuses_bad_inputs_before_serving(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = tmp_path / "cases.csv"
    cases.write_text("case_id,content\nc1,a\n", "utf-8")
    ratings = tmp_path / "ratings.csv"
    ratings.write_text("case_id,rater,rating\nc1,Ann,unsure\n", "utf-8")
    code = main(
        ["label", "--cases", str(cases), "--ratings", str(ratings), "--labels", "fail,pass"]
    )
    assert code == 2
    assert "'unsure'" in capsys.readouterr().err
    code = main(["label", "--cases", str(cases), "--ratings", str(ratings), "--labels", "fail"])
    assert code == 2
    assert "at least two" in capsys.readouterr().err


def test_cli_checks_the_files_then_serves_on_loopback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = tmp_path / "cases.csv"
    cases.write_text("case_id,content\nc1,a\nc2,b\n", "utf-8")
    served: list[int] = []

    def serve(_app: object, port: int) -> None:
        served.append(port)

    # A fresh clone has no built page; what is under test is the command, not the page.
    page = tmp_path / "page"
    page.mkdir()
    (page / "index.html").write_text("<!doctype html>", "utf-8")
    monkeypatch.setattr("evalid.composition.LABELLING_WEB", page)
    monkeypatch.setattr("evalid.cli.serve_labelling", serve)
    code = main(
        [
            "label",
            "--cases",
            str(cases),
            "--ratings",
            str(tmp_path / "new" / "ratings.csv"),
            "--labels",
            "fail, pass",
            "--hidden-rater",
            "judge-v1",
            "--port",
            "8799",
        ]
    )
    assert code == 0 and served == [8799]
    assert "http://127.0.0.1:8799/" in capsys.readouterr().out


def test_a_file_changed_on_disk_is_reported_and_left_alone(tmp_path: Path) -> None:
    client, ratings = _client(tmp_path)
    ratings.write_text(ratings.read_text(encoding="utf-8") + "c2,Cat,pass,\n", "utf-8")
    response = client.put(
        "/api/label",
        json={"rater": "Ann", "case_id": "c1", "label": "fail", "notes": ""},
        headers=HEADERS,
    )
    assert response.status_code == 409
    assert "changed on disk" in response.json()["detail"]
    assert "Ann" not in ratings.read_text(encoding="utf-8")
