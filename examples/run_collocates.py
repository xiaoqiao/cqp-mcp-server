"""Get adjective collocates of intensifiers by period."""
from mcp_client import call_tool
import json

def adj_freq(word, period):
    """Get frequency of adjectives following an intensifier in a specific period."""
    print(f"\n--- {word} + ADJ in {period} ---")
    result = call_tool("cqp_frequency", {
        "query": f'[word="{word}"] [pos="JJ"]',
        "corpus": "CLMET",
        "count_by": "word",
        "anchor": "matchend",
        "group_by": "",
        "max_results": 15,
        "metadata_filter": f'match.text_period="{period}"',
        "normalize": False
    })
    if result and "result" in result:
        for item in result["result"].get("content", []):
            if item.get("type") == "text":
                print(item["text"])

words = ["terribly", "awfully", "really", "pretty"]
periods = ["1710-1780", "1780-1850", "1850-1920"]

for w in words:
    for p in periods:
        adj_freq(w, p)

print("\nDONE.")
