from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from lxml import etree

from tools._common import XmlToolError, parse_xml


class XmlValidateTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        xml_content = tool_parameters.get("xml_content") or ""
        xsd_content = tool_parameters.get("xsd_content") or ""

        try:
            if not xsd_content.strip():
                raise XmlToolError("XSD schema 为空。")

            doc = parse_xml(xml_content)
            schema_root = parse_xml(xsd_content)

            try:
                schema = etree.XMLSchema(etree.ElementTree(schema_root))
            except etree.XMLSchemaParseError as e:
                raise XmlToolError(f"XSD schema 无效: {e}") from e

            is_valid = schema.validate(etree.ElementTree(doc))
            errors = [
                {
                    "line": err.line,
                    "column": err.column,
                    "message": err.message,
                }
                for err in schema.error_log
            ]

        except XmlToolError as e:
            yield self.create_text_message(str(e))
            return
        except Exception as e:
            yield self.create_text_message(f"校验失败: {type(e).__name__}: {e}")
            return

        summary = "校验通过。" if is_valid else f"校验未通过，共 {len(errors)} 处错误。"
        yield self.create_json_message({"valid": is_valid, "errors": errors})
        yield self.create_text_message(
            summary + "".join(
                f"\n  第 {e['line']} 行: {e['message']}" for e in errors[:20]
            )
        )
