from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from lxml import etree

from tools._common import XmlToolError, check_size, make_safe_parser


class XmlFormatTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        xml_content = tool_parameters.get("xml_content") or ""
        mode = tool_parameters.get("mode") or "pretty"
        recover = tool_parameters.get("recover", False)

        try:
            check_size(xml_content)
            if not xml_content.strip():
                raise XmlToolError("XML 内容为空。")

            # minify 需要先丢掉可忽略空白，所以单独建 parser
            parser = make_safe_parser(recover=recover)
            if mode == "minify":
                parser = etree.XMLParser(
                    resolve_entities=False,
                    no_network=True,
                    huge_tree=False,
                    load_dtd=False,
                    recover=recover,
                    remove_blank_text=True,
                )

            try:
                root = etree.fromstring(xml_content.encode("utf-8"), parser=parser)
            except etree.XMLSyntaxError as e:
                raise XmlToolError(f"XML 格式错误: {e}") from e

            if root is None:
                raise XmlToolError("XML 无法解析出根节点。")

            result = etree.tostring(
                root,
                pretty_print=(mode == "pretty"),
                encoding="unicode",
            )
            if mode == "minify":
                result = result.strip()

        except XmlToolError as e:
            yield self.create_text_message(str(e))
            return
        except Exception as e:
            yield self.create_text_message(f"格式化失败: {type(e).__name__}: {e}")
            return

        yield self.create_text_message(result)
        yield self.create_json_message({"mode": mode, "result": result})
