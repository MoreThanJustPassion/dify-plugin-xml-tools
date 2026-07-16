"""共用工具函数：安全解析、命名空间处理、大小限制。

安全说明
--------
解析来自 ERP / MES / 供应商的 XML 报文属于处理不可信输入，必须防三类攻击：

1. XXE（外部实体注入）—— <!ENTITY xxe SYSTEM "file:///etc/passwd">
2. SSRF —— 外部实体指向内网地址，把插件变成跳板
3. Billion Laughs —— 实体递归展开撑爆内存

对应措施：
- lxml: XMLParser(resolve_entities=False, no_network=True, huge_tree=False, dtd_validation=False)
- xmltodict: parse(..., disable_entities=True)
- 入口处做长度硬限制
"""

from __future__ import annotations

import re

from lxml import etree

# 单次调用允许的最大 XML 体积（字节）。ERP 报文超过这个量级
# 就不该走 LLM workflow，应该在上游拆分。
MAX_XML_BYTES = 10 * 1024 * 1024


class XmlToolError(Exception):
    """工具层可预期的错误，会被转成友好提示回给 LLM。"""


def check_size(xml_content: str) -> None:
    size = len(xml_content.encode("utf-8"))
    if size > MAX_XML_BYTES:
        raise XmlToolError(
            f"XML 体积 {size} 字节，超过上限 {MAX_XML_BYTES} 字节。"
            "请在上游拆分报文后再调用。"
        )


def make_safe_parser(recover: bool = False) -> etree.XMLParser:
    """构造一个禁用了外部实体和网络访问的解析器。

    recover=True 时容忍轻微格式错误（部分老系统的报文确实不合规）。
    """
    return etree.XMLParser(
        resolve_entities=False,   # 关键：禁用实体解析，堵死 XXE
        no_network=True,          # 关键：禁止解析器发起网络请求
        huge_tree=False,          # 关键：保留 libxml2 的深度/体积保护
        dtd_validation=False,
        load_dtd=False,
        recover=recover,
        remove_blank_text=False,
    )


def parse_xml(xml_content: str, recover: bool = False) -> etree._Element:
    check_size(xml_content)
    if not xml_content or not xml_content.strip():
        raise XmlToolError("XML 内容为空。")

    # lxml 拒绝对已带 encoding 声明的 str 解析，统一转 bytes
    payload = xml_content.encode("utf-8")
    try:
        return etree.fromstring(payload, parser=make_safe_parser(recover=recover))
    except etree.XMLSyntaxError as e:
        raise XmlToolError(f"XML 格式错误: {e}") from e


_NS_PATTERN = re.compile(r"^\{.*?\}")


def strip_namespaces(root: etree._Element) -> etree._Element:
    """就地剥离所有命名空间前缀。

    SAP IDoc / SOAP 报文的命名空间会让 XPath 写起来极其痛苦，
    而对 LLM 来说命名空间几乎总是噪音。
    """
    for elem in root.iter():
        if isinstance(elem.tag, str):
            elem.tag = _NS_PATTERN.sub("", elem.tag)
        for key in list(elem.attrib):
            new_key = _NS_PATTERN.sub("", key)
            if new_key != key:
                elem.attrib[new_key] = elem.attrib.pop(key)
    etree.cleanup_namespaces(root)
    return root


def strip_key_namespaces(obj, attr_prefix: str = "@"):
    """递归剥离 xmltodict 输出中 key 上的命名空间前缀（ns:tag -> tag）。

    同时丢弃命名空间声明属性（xmlns / xmlns:*）。既然调用方要求剥离命名空间，
    保留声明就是自相矛盾，而且对 LLM 来说是纯噪音。

    注意 attr_prefix 是可配置的，判断声明属性时必须用实参而不是硬编码 "@"，
    否则 attr_prefix="_" 时 "_xmlns:soap" 会被剥成 "soap"，在报文里凭空
    造出一个看起来像业务字段的键。
    """
    if isinstance(obj, dict):
        result = {}
        for k, v in obj.items():
            bare = k[len(attr_prefix):] if k.startswith(attr_prefix) else k
            if bare == "xmlns" or bare.startswith("xmlns:"):
                continue  # 丢弃命名空间声明
            new_key = k.split(":", 1)[-1] if ":" in k else k
            if k.startswith(attr_prefix) and ":" in k:
                new_key = attr_prefix + k.split(":", 1)[-1]  # 保住属性前缀
            result[new_key] = strip_key_namespaces(v, attr_prefix)
        return result
    if isinstance(obj, list):
        return [strip_key_namespaces(i, attr_prefix) for i in obj]
    return obj
