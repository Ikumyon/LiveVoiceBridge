from dataclasses import replace

from livevoicebridge.plugins.api import PluginContext
from livevoicebridge.plugins.builtin.voicevox.entry import CAPABILITIES, FIELDS, HttpProvider


def register(context: PluginContext) -> None:
    fields = tuple(
        replace(field, default="http://127.0.0.1:50121") if field.key == "url" else field for field in FIELDS
    )
    context.register(HttpProvider(context, "voicevox_nemo", "VOICEVOX Nemo", CAPABILITIES, fields, "10000"))
