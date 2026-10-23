"""Modelo Strands guionizado para tests: cada turno es una lista de StreamEvents."""

from collections.abc import AsyncIterable
from typing import Any

from strands.models.model import Model


def text_turn(*chunks: str) -> list[dict]:
    ev: list[dict] = [{"messageStart": {"role": "assistant"}}, {"contentBlockStart": {"start": {}}}]
    ev += [{"contentBlockDelta": {"delta": {"text": c}}} for c in chunks]
    ev += [{"contentBlockStop": {}}, {"messageStop": {"stopReason": "end_turn"}}]
    return ev


def tool_turn(tool_use_id: str, name: str, input_json: str) -> list[dict]:
    half = len(input_json) // 2
    return [
        {"messageStart": {"role": "assistant"}},
        {"contentBlockStart": {"start": {"toolUse": {"toolUseId": tool_use_id, "name": name}}}},
        {"contentBlockDelta": {"delta": {"toolUse": {"input": input_json[:half]}}}},
        {"contentBlockDelta": {"delta": {"toolUse": {"input": input_json[half:]}}}},
        {"contentBlockStop": {}},
        {"messageStop": {"stopReason": "tool_use"}},
    ]


class ScriptedModel(Model):
    def __init__(self, turns: list[list[dict]]):
        self._turns = list(turns)
        self.calls = 0

    def update_config(self, **model_config: Any) -> None: ...

    def get_config(self) -> Any:
        return {}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        raise NotImplementedError
        yield  # pragma: no cover

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs) -> AsyncIterable[dict]:
        self.calls += 1
        for ev in self._turns.pop(0):
            yield ev
