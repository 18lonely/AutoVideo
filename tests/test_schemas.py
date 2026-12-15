import pytest
from pydantic import ValidationError

from helpers import PLATFORM, REVIEW, SCRIPT, timeline
from videoauto.schemas import PlatformChoice, Script, ScriptReview, Timeline


def test_valid_samples():
    PlatformChoice.model_validate(PLATFORM)
    Script.model_validate(SCRIPT)
    ScriptReview.model_validate(REVIEW)
    assert Timeline.model_validate(timeline()).duration() == 4


def test_platform_must_match_preset_and_be_user_choice():
    with pytest.raises(ValidationError, match="khác preset"):
        PlatformChoice.model_validate({**PLATFORM, "width": 1920, "height": 1080})
    with pytest.raises(ValidationError, match="approved_by_user"):
        PlatformChoice.model_validate({**PLATFORM, "approved_by_user": False})
    with pytest.raises(ValidationError, match="không có trong"):
        PlatformChoice.model_validate({**PLATFORM, "platform_id": "myspace"})


def test_script_first_segment_is_hook():
    bad = {**SCRIPT, "segments": list(reversed(SCRIPT["segments"]))}
    with pytest.raises(ValidationError, match="hook"):
        Script.model_validate(bad)


def test_review_rules():
    with pytest.raises(ValidationError, match="Thiếu tiêu chí"):
        ScriptReview.model_validate({**REVIEW, "criteria": {"hook": {"score": 8, "comment": ""}}})
    with pytest.raises(ValidationError, match="trung bình"):
        ScriptReview.model_validate({**REVIEW, "total": 9})
    low_hook = {**REVIEW, "criteria": {**REVIEW["criteria"], "hook": {"score": 5, "comment": ""}}}
    low_hook["total"] = round((8 * 11 + 5) / 12, 2)
    with pytest.raises(ValidationError, match="verdict pass"):
        ScriptReview.model_validate(low_hook)


def test_timeline_rules():
    tl = timeline()
    tl["tracks"][1]["items"][0]["id"] = "bg1"
    with pytest.raises(ValidationError, match="trùng"):
        Timeline.model_validate(tl)
    tl = timeline()
    tl["tracks"][0]["items"].append({"id": "v", "type": "video", "start": 0, "duration": 1})
    with pytest.raises(ValidationError, match="cần src"):
        Timeline.model_validate(tl)
