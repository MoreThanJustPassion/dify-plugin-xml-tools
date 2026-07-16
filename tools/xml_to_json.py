import json
from collections.abc import Generator
from typing import Any

import xmltodict
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools._common import XmlToolError, check_size, strip_key_namespaces


class XmlToJsonTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        xml_content = tool_parameters.get("xml_content") or ""
        strip_ns = tool_parameters.get("strip_namespace", True)
        attr_prefix = tool_parameters.get("attr_prefix") or "@"

        try:
            check_size(xml_content)
            if not xml_content.strip():
                raise XmlToolError("XML 内容为空。")

            data = xmltodict.parse(
                xml_content,
                disable_entities=True,   # 关键：堵死 XXE / billion laughs
                attr_prefix=attr_prefix,
                cdata_key="#text",
            )
            if strip_ns:
                data = strip_key_namespaces(data, attr_prefix)

        except XmlToolError as e:
            yield self.create_text_message(str(e))
            return
        except Exception as e:
            yield self.create_text_message(f"XML 解析失败: {type(e).__name__}: {e}")
            return

        yield self.create_json_message(data)
        yield self.create_text_message(
            json.dumps(data, ensure_ascii=False, indent=2)
        )
