import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from lxml import etree

from tools._common import XmlToolError, parse_xml, strip_namespaces

import re

_NCR = re.compile(r"&#(?:x([0-9A-Fa-f]+)|([0-9]+));")

def _unescape_non_ascii(s: str) -> str:
    def repl(m: re.Match) -> str:
        cp = int(m.group(1), 16) if m.group(1) else int(m.group(2))
        return chr(cp) if cp > 127 else m.group(0)
    return _NCR.sub(repl, s)


class XpathExtractTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        xml_content = tool_parameters.get("xml_content") or ""
        xpath = (tool_parameters.get("xpath") or "").strip()
        strip_ns = tool_parameters.get("strip_namespace", True)

        try:
            if not xpath:
                raise XmlToolError("XPath 表达式为空。")

            root = parse_xml(xml_content)
            if strip_ns:
                root = strip_namespaces(root)

            try:
                matched = root.xpath(xpath)
            except etree.XPathEvalError as e:
                raise XmlToolError(f"XPath 表达式无效: {e}") from e

        except XmlToolError as e:
            yield self.create_text_message(str(e))
            return
        except Exception as e:
            yield self.create_text_message(f"提取失败: {type(e).__name__}: {e}")
            return

        results = [self._to_value(m) for m in self._as_list(matched)]

        yield self.create_json_message({"count": len(results), "results": results})
        yield self.create_text_message(
            json.dumps(results, ensure_ascii=False, indent=2)
        )

    @staticmethod
    def _as_list(matched: Any) -> list:
        # XPath 可能返回标量（count()、string() 等），统一成列表
        return matched if isinstance(matched, list) else [matched]

    @staticmethod
    def _to_value(node: Any) -> Any:
        if isinstance(node, etree._Element):
            raw = etree.tostring(node, encoding="unicode", with_tail=False)
            return {
                "tag": node.tag,
                "text": (node.text or "").strip(),
                "attrib": dict(node.attrib),
                "xml": _unescape_non_ascii(raw),
            }
        # smart string（text()/@attr 的返回）、float、bool
        if isinstance(node, (float, bool, int)):
            return node
        return str(node).strip()
