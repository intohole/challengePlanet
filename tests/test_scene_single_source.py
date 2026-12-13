from __future__ import annotations

from app.services.scene_service import QUICK_TEMPLATES, SceneService


def test_quit_template_is_counter_root() -> None:
    scene = SceneService().get_scene("quit")
    assert scene is not None
    assert scene.task_type == "counter"
    assert scene.unit == "根"


def test_diet_template_present() -> None:
    scene = SceneService().get_scene("diet")
    assert scene is not None
    assert scene.task_type == "diet"
    assert scene.unit == "千卡"


def test_list_scenes_public_fields() -> None:
    scenes = SceneService().list_scenes()
    assert len(scenes) >= 15
    ids = {s["id"] for s in scenes}
    assert {"quit", "diet", "custom"} <= ids
    allowed = {"id", "name", "icon", "color", "task_type", "unit", "desc", "default_target", "samples", "steps"}
    for s in scenes:
        assert set(s.keys()) <= allowed
        assert s["desc"]


def test_quick_templates_six_with_quit_first() -> None:
    assert len(QUICK_TEMPLATES) == 6
    quit_quick = next(t for t in QUICK_TEMPLATES if t["scene"] == "quit")
    assert quit_quick["days"] == 42
    assert quit_quick["category"] == "quit"


def test_scene_payload_shape_matches_frontend_contract() -> None:
    scenes = SceneService().list_scenes()
    first = scenes[0]
    for key in ("id", "name", "icon", "color", "task_type", "unit", "desc", "default_target", "samples", "steps"):
        assert key in first
    assert isinstance(first["samples"], list)
    assert isinstance(first["steps"], list)
