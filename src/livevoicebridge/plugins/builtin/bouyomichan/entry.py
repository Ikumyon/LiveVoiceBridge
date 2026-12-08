from livevoicebridge.integrations.processes.owned import OwnedProcess
from livevoicebridge.plugins.api import PluginContext
from livevoicebridge.plugins.contracts import EngineCapabilities, EngineConfig, SettingField
from livevoicebridge.plugins.provider import Provider

from .engine import BouyomiChanEngine, parse_bouyomichan_address, probe_bouyomichan


class BouyomiProvider(Provider):
    def __init__(self, context: PluginContext):
        self._context = context
        self._process = OwnedProcess()
        super().__init__(
            "bouyomichan",
            "棒読みちゃん",
            EngineCapabilities(frozenset({"speaker_id", "speed", "pitch", "volume"}), False, False),
            (
                SettingField("url", "接続先", default="127.0.0.1:50001"),
                SettingField("executable_path", "実行ファイル", "file"),
                SettingField("speed", "速度", "integer", -1, -1, 32767),
                SettingField("pitch", "音程", "integer", -1, -1, 32767),
                SettingField("volume", "音量", "integer", -1, -1, 32767),
            ),
            lambda config: BouyomiChanEngine(config, self._process),
        )

    def validate(self, config: EngineConfig) -> None:
        super().validate(config)
        parse_bouyomichan_address(str(config.settings["url"]))
        if not 0 <= int(config.speaker_id) <= 32767:
            raise ValueError("話者IDが範囲外です。")

    def configure(self, config: EngineConfig | None) -> None:
        if config is None:
            self._process.close()
            return
        address = parse_bouyomichan_address(str(config.settings["url"]))
        executable = str(config.settings["executable_path"]).strip()
        self._process.start_async(executable, lambda: probe_bouyomichan(address), self._context.notify, self.name)

    def close(self) -> None:
        self._process.close()


def register(context: PluginContext) -> None:
    context.register(BouyomiProvider(context))
