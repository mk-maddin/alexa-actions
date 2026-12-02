"""Fork-specific intents, dispatched through the real ASK SDK."""

import pytest

from conftest import envelope, invoke, skill

ROOM = ("SelectRoom", {"Room": "kueche"}, "ResponseRoom", "kueche")
COMPUTER = ("StartComputer", {"Person": "user_a", "Computer": "PC"}, "StartComputer", "user_a")
PROGRAM = (
    "StartProgram",
    {"Person": "user_a", "Computer": "PC", "Program": "run browser"},
    "ExecuteProgram",
    "user_a§run browser",
)


def resolved_slots(values):
    return {
        name: {
            "name": name,
            "value": "spoken " + name,
            "confirmationStatus": "NONE",
            "resolutions": {
                "resolutionsPerAuthority": [
                    {
                        "authority": "test",
                        "status": {"code": "ER_SUCCESS_MATCH"},
                        "values": [{"value": {"name": value, "id": value}}],
                    }
                ]
            },
        }
        for name, value in values.items()
    }


def one_shot(intent, slots, **kwargs):
    request = envelope(kind="IntentRequest", intent=intent, slots=slots, **kwargs)
    request["session"]["new"] = True
    return skill.lambda_handler(request, None)


def speech(result):
    return result["response"].get("outputSpeech", {}).get("ssml", "")


@pytest.mark.parametrize("intent,values,response_type,response", [ROOM, COMPUTER, PROGRAM])
def test_answer_uses_pending_question(fake_ha, intent, values, response_type, response):
    attributes = invoke()["sessionAttributes"]
    result = invoke(kind="IntentRequest", intent=intent, slots=resolved_slots(values), attributes=attributes)
    assert fake_ha.events == [{"event_id": "test_a", "event_response": response, "event_response_type": response_type}]
    assert result["response"]["shouldEndSession"] is True


@pytest.mark.parametrize("intent,values,response_type,response", [ROOM, COMPUTER, PROGRAM])
def test_one_shot_command_uses_generic_event_without_reading_helper(fake_ha, intent, values, response_type, response):
    result = one_shot(intent, resolved_slots(values))
    assert fake_ha.events == [
        {"event_id": "alexa_action_generic", "event_response": response, "event_response_type": response_type}
    ]
    assert [method for method, *_ in fake_ha.calls] == ["POST"]
    assert result["response"]["shouldEndSession"] is True


def test_start_computer_speaks_localized_reply(fake_ha):
    result = one_shot(COMPUTER[0], resolved_slots(COMPUTER[1]), locale="de-DE")
    assert "Ich starte user_a computer" in speech(result)


@pytest.mark.parametrize("intent,values", [ROOM[:2], COMPUTER[:2], PROGRAM[:2]])
def test_failed_post_reports_error(fake_ha, intent, values):
    fake_ha.post_status = 401
    result = one_shot(intent, resolved_slots(values))
    assert "Error 401" in speech(result)
    assert not fake_ha.events


def test_unresolved_room_repeats_pending_question(fake_ha):
    attributes = invoke()["sessionAttributes"]
    result = invoke(kind="IntentRequest", intent="SelectRoom", attributes=attributes)
    assert "Test question?" in speech(result)
    assert result["response"]["shouldEndSession"] is False
    assert not fake_ha.events


def test_missing_program_sends_nothing(fake_ha):
    one_shot("StartProgram", resolved_slots({"Person": "user_a"}))
    assert not fake_ha.events


def test_mid_session_without_question_sends_nothing(fake_ha):
    invoke(kind="IntentRequest", intent="SelectRoom", slots=resolved_slots(ROOM[1]))
    assert not fake_ha.events
