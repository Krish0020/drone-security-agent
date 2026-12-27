"""Runs the real dashboard without a browser, on a temporary database."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import drone_agent.__main__ as cli
from drone_agent import paths
from drone_agent.index import Index

APP = str(Path(__file__).resolve().parent.parent / "app.py")
REAL_DEMO = cli.DEMO_DATABASE


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "output" / "index.db"
    demo = tmp_path / "results" / "index.db"
    # The command line and the dashboard each read their own module, so patch both.
    for module in (cli, paths):
        monkeypatch.setattr(module, "DATABASE", path)
        monkeypatch.setattr(module, "DEMO_DATABASE", demo)
    return path


@pytest.fixture
def app(database):
    cli.run()
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    return app


def metrics(app):
    return {m.label: m.value for m in app.metric}


def test_shows_saved_numbers(app):
    assert metrics(app) == {"Frames": "24", "Open alerts": "9",
                            "Need a second look": "1", "Frames not checked": "0"}


def test_confirm_button_saves_the_human_decision(app, database):
    app.button(key="confirm_1").click().run()
    assert not app.exception
    assert metrics(app)["Open alerts"] == "8"
    index = Index(database)
    assert [a["status"] for a in index.alerts()][:2] == ["confirmed", "open"]
    index.close()


def test_moving_the_slider_changes_the_frame(app):
    app.slider(key="position").set_value(19).run()
    assert "Frame 19" in [s.value for s in app.subheader]
    assert "restricted zone" in app.error[0].value


def test_play_moves_forward_and_stops_at_the_end(app):
    app.toggle(key="playing").set_value(True).run()
    assert app.session_state.position == 2
    app.slider(key="position").set_value(24).run()
    assert not app.exception
    assert app.session_state.position == 24


def test_search(app):
    app.text_input[0].set_value("truck").run()
    assert "3 frames found" in [c.value for c in app.caption]


def test_missing_database_gives_a_clear_message(database):
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    assert "python -m drone_agent run" in app.error[0].value


def test_deployed_app_gives_each_visitor_a_private_copy(database, monkeypatch):
    cli.run()
    monkeypatch.setattr(cli, "ROOT", database.parent.parent)
    cli.save_demo()
    database.unlink()  # the server has only the saved demo results

    first = AppTest.from_file(APP, default_timeout=20).run()
    assert "Demo with saved results" in first.info[0].value
    first.button(key="confirm_1").click().run()
    assert not first.exception
    assert metrics(first)["Open alerts"] == "8"

    second = AppTest.from_file(APP, default_timeout=20).run()
    assert metrics(second)["Open alerts"] == "9"


def test_committed_demo_results_cover_every_frame(database):
    """Fails if frames.jsonl changed but save-demo was forgotten.

    The committed demo can come from either vision step (a keyword run for a
    quick check, or a Gemini run for the real AI summary), so this cannot
    compare alerts or object detections one-for-one against a fresh keyword
    run -- the two steps read the same frames differently on purpose. What
    must always hold is that every frame in frames.jsonl was looked at, and
    none of them errored out.
    """
    cli.run()
    fresh, saved = Index(database), Index(REAL_DEMO)
    assert len(saved.frames()) == len(fresh.frames())
    assert saved.failed_frames() == []
    fresh.close()
    saved.close()


def test_without_a_key_the_ask_tab_says_so_instead_of_breaking(app, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    page = AppTest.from_file(APP, default_timeout=20).run()
    assert not page.exception
    said = " ".join(str(c.value) for c in page.info)
    assert "no API key" in said
    assert not any("Ask about this patrol" in str(i.label) for i in page.text_input)


def test_with_a_key_the_question_box_appears(app, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key-just-for-this-test")
    page = AppTest.from_file(APP, default_timeout=20).run()
    assert not page.exception
    assert any("Ask about this patrol" in str(i.label) for i in page.text_input)


def test_a_saved_summary_is_shown(app, database):
    index = Index(database)
    index.set_note("summary", "A quiet patrol with one person in the restricted yard.")
    index.close()
    page = AppTest.from_file(APP, default_timeout=20).run()
    assert not page.exception
    assert any("quiet patrol" in str(s.value) for s in page.success)
