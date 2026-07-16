from typing import Any

from dify_plugin import ToolProvider


class XmlToolsProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        # 纯本地工具，无需任何凭据
        return
