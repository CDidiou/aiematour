"""Types récursifs des valeurs compatibles avec JSON."""

from typing import TypeAlias

from pydantic import JsonValue

JSONValue: TypeAlias = JsonValue
JSONObject: TypeAlias = dict[str, JSONValue]
