import socket
import struct
from urllib.parse import urlparse

from livevoicebridge.core.speech.models import EngineConfig, Speaker, SpeechControls
from livevoicebridge.integrations.processes.owned import OwnedProcess


def parse_bouyomichan_address(raw: str) -> tuple[str, int]:
    address = urlparse(raw if "://" in raw else f"tcp://{raw}")
    if not address.hostname or not address.port:
        raise ValueError("棒読みちゃんの接続先はhost:portで指定してください。")
    return (address.hostname, address.port)


def probe_bouyomichan(address: tuple[str, int]) -> bool:
    try:
        with socket.create_connection(address, timeout=1):
            return True
    except OSError:
        return False


class BouyomiChanEngine:
    def __init__(self, config: EngineConfig, process: OwnedProcess):
        self._address = parse_bouyomichan_address(str(config.settings["url"]))
        self._executable = str(config.settings["executable_path"]).strip()
        self._process = process

    def _probe(self) -> bool:
        return probe_bouyomichan(self._address)

    def ensure_ready(self) -> None:
        self._process.ensure(self._executable, self._probe)

    def speakers(self) -> tuple[Speaker, ...]:
        return tuple(
            Speaker(str(index), name)
            for index, name in enumerate(
                ("デフォルト", "女性1", "女性2", "男性1", "男性2", "中性", "ロボット", "暗黒", "機械")
            )
        )

    def send(self, text: str, controls: SpeechControls, config: EngineConfig) -> None:
        speed = int(controls.speed * 100) if controls.speed is not None else int(str(config.settings["speed"]))
        pitch = (
            int(controls.pitch / 0.15 * 100 + 100) if controls.pitch is not None else int(str(config.settings["pitch"]))
        )
        volume = int(controls.volume * 100) if controls.volume is not None else int(str(config.settings["volume"]))
        voice = int(controls.speaker_id) if controls.speaker_id is not None else int(config.speaker_id)
        content = text.encode("utf-8")
        header = struct.pack("<hhhhhbI", 1, speed, pitch, volume, voice, 0, len(content))
        with socket.create_connection(self._address, timeout=2) as connection:
            connection.sendall(header + content)

    def close(self) -> None:
        """Process lifetime is owned by the provider."""
