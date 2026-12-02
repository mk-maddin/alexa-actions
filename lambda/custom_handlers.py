"""Fork-specific intents: room selection and PC commands.

Kept apart from handlers.py so that upstream updates merge cleanly.
The intents work as an answer to a pending question and as a one-shot
command ("Alexa, ask <invocation name> to ..."), which has no question.
"""

from ask_sdk_core.dispatch_components import AbstractRequestHandler
from ask_sdk_core.utils import is_intent_name

import prompts
from handlers import ClientHandler, _handle_response
from schemas import HaState

# Event ID of one-shot commands; HA automations filter on it.
GENERIC_EVENT_ID = "alexa_action_generic"

RESPONSE_ROOM = "ResponseRoom"
RESPONSE_START_COMPUTER = "StartComputer"
RESPONSE_EXECUTE_PROGRAM = "ExecuteProgram"


class CustomIntentHandler(ClientHandler, AbstractRequestHandler):
    intent_name = ""

    def can_handle(self, handler_input):
        return is_intent_name(self.intent_name)(handler_input)

    def _client(self, handler_input):
        client = self.client_factory(handler_input)
        session = handler_input.request_envelope.session
        if client.ha_state is None and not client.completed and session is not None and session.new:
            # Deliberately not read from the HA helper: it may hold an unrelated question.
            client.ha_state = HaState(event_id=GENERIC_EVENT_ID, text="")
        return client

    @staticmethod
    def _slot(client, name):
        value = client.get_value_for_slot(name)
        if not value:
            raise ValueError(f"{name} slot is missing or unresolved")
        return value


class RoomIntentHandler(CustomIntentHandler):
    intent_name = "SelectRoom"

    def handle(self, handler_input):
        client = self._client(handler_input)
        speak_output = client.post_ha_event(self._slot(client, "Room"), RESPONSE_ROOM)
        return _handle_response(handler_input, speak_output)


class StartComputerIntentHandler(CustomIntentHandler):
    intent_name = "StartComputer"

    def handle(self, handler_input):
        client = self._client(handler_input)
        person = self._slot(client, "Person")
        speak_output = client.post_ha_event(person, RESPONSE_START_COMPUTER)
        if client.completed and speak_output:
            speak_output = client.language_strings[prompts.START_COMPUTER].format(person)
        return _handle_response(handler_input, speak_output)


class StartProgramIntentHandler(CustomIntentHandler):
    intent_name = "StartProgram"

    def handle(self, handler_input):
        client = self._client(handler_input)
        response = self._slot(client, "Person") + "§" + self._slot(client, "Program")
        speak_output = client.post_ha_event(response, RESPONSE_EXECUTE_PROGRAM)
        return _handle_response(handler_input, speak_output)
