"""Read-only Amazon Bedrock Knowledge Bases tool for a TillTalk Strands Agent."""

import re
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from strands import tool

DATASET_ID = "tilltalk_health_yplt_en_v2"
RECORD_CODE = re.compile(
    r"(?<![\w-])(?:C(?:0[1-9]|1[0-2])|KH(?:0[1-9]|1[0-5])|"
    r"YPLT-(?:QC-(?:[0-9]{2}|INTRO|APP-[12])|(?:N|Y|KH|L|T|QT)[0-9]{2}|"
    r"TD-APP-[IV]+|C-(?:EDITORIAL|BOUNDARIES)|KHA-RULES|"
    r"KHB-(?:PRINCIPLES|MATRIX|EVALUATION)))(?![\w-])",
    re.IGNORECASE,
)
SYSTEM_PROMPT = Path(__file__).with_name("system_prompt_en.md").read_text(encoding="utf-8")


def create_health_kb_tool(*, knowledge_base_id: str, region_name: str):
    """Create a Strands tool for an existing S3-backed vector knowledge base."""
    if not knowledge_base_id.strip() or not region_name.strip():
        raise ValueError("Provide both the Bedrock Knowledge Base ID and AWS region.")

    client = boto3.client("bedrock-agent-runtime", region_name=region_name)

    @tool
    def search_tilltalk_health_knowledge_en(query: str) -> dict:
        """Find English-language source passages about YPLT and community health education.

        Args:
            query: A short topic or terminology question without personal identifiers
                or confidential health details.
        """
        query = query.strip()
        if not 1 <= len(query) <= 500:
            return {"status": "invalid_query", "sources": []}
        filters = [{"equals": {"key": "dataset_id", "value": DATASET_ID}}]
        codes = {code.upper() for code in RECORD_CODE.findall(query)}
        if len(codes) == 1:
            filters.append({"equals": {"key": "record_id", "value": next(iter(codes))}})
        search_filter = filters[0] if len(filters) == 1 else {"andAll": filters}
        try:
            response = client.retrieve(
                knowledgeBaseId=knowledge_base_id,
                retrievalQuery={"text": query},
                retrievalConfiguration={
                    "vectorSearchConfiguration": {
                        "numberOfResults": 5,
                        "filter": search_filter,
                    },
                },
            )
        except (BotoCoreError, ClientError):
            return {"status": "retrieval_unavailable", "sources": []}

        sources = []
        for item in response.get("retrievalResults", []):
            passage = item.get("content", {}).get("text", "").strip()
            info = item.get("metadata", {})
            if not passage or not info.get("record_id"):
                continue
            sources.append({
                "record_id": info["record_id"],
                "source_id": info.get("source_id"),
                "source_ref": info.get("source_ref"),
                "source_pages": info.get("source_pages"),
                "source_status": info.get("source_status"),
                "text": passage,
            })
        return {"status": "ok" if sources else "no_results", "sources": sources}

    return search_tilltalk_health_knowledge_en
