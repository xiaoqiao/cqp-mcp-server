"""Run all intensifier queries for diachronic analysis."""
from mcp_client import call_tool
import json

def freq_query(query, label, count_by="word", anchor="match"):
    """Run a frequency query grouped by time period, normalized."""
    print(f"\n{'='*60}")
    print(f"## {label}")
    print(f"   Query: {query}")
    print(f"{'='*60}")
    result = call_tool("cqp_frequency", {
        "query": query,
        "corpus": "CLMET",
        "count_by": count_by,
        "anchor": anchor,
        "group_by": "match text_period",
        "max_results": 50,
        "normalize": True
    })
    if result and "result" in result:
        for item in result["result"].get("content", []):
            if item.get("type") == "text":
                print(item["text"])
    else:
        print(f"ERROR: {json.dumps(result, indent=2)}")

def colloc_query(query, label, metadata_filter="", statistic="t-score"):
    """Run a collocation query."""
    print(f"\n{'='*60}")
    print(f"## {label}")
    print(f"   Query: {query}")
    if metadata_filter:
        print(f"   Filter: {metadata_filter}")
    print(f"{'='*60}")
    args = {
        "query": query,
        "corpus": "CLMET",
        "window": 1,
        "min_freq": 2,
        "statistic": statistic,
        "max_results": 20,
        "attribute": "word"
    }
    if metadata_filter:
        args["metadata_filter"] = metadata_filter
    result = call_tool("cqp_collocation", args)
    if result and "result" in result:
        for item in result["result"].get("content", []):
            if item.get("type") == "text":
                print(item["text"])
    else:
        print(f"ERROR: {json.dumps(result, indent=2)}")

def concordance_query(query, label, metadata_filter="", max_results=10):
    """Run a concordance query for examples."""
    print(f"\n{'='*60}")
    print(f"## {label}")
    print(f"{'='*60}")
    args = {
        "query": query,
        "corpus": "CLMET",
        "context_words": 8,
        "show_attributes": "pos",
        "max_results": max_results
    }
    if metadata_filter:
        args["metadata_filter"] = metadata_filter
    result = call_tool("cqp_query", args)
    if result and "result" in result:
        for item in result["result"].get("content", []):
            if item.get("type") == "text":
                print(item["text"])

# ========================================
# PART 1: Total frequency of intensifiers across periods
# ========================================
print("\n" + "#"*60)
print("# PART 1: Diachronic frequency of intensifiers (normalized per million words)")
print("#"*60)

# Bleaching candidates
bleaching_words = ["terribly", "awfully", "pretty", "really", "dreadfully", "horribly", "sadly"]
for w in bleaching_words:
    freq_query(f'[word="{w}"]', f"Total freq: {w}")

# Control group (stable intensifiers)
control_words = ["very", "extremely", "exceedingly"]
for w in control_words:
    freq_query(f'[word="{w}"]', f"Total freq (control): {w}")

# ========================================
# PART 2: Intensifier + Adjective pattern frequency
# ========================================
print("\n" + "#"*60)
print("# PART 2: Frequency change of intensifier + adjective patterns")
print("#"*60)

for w in bleaching_words:
    freq_query(f'[word="{w}"] [pos="JJ"]', f"ADJ pattern: {w} + JJ")

for w in control_words:
    freq_query(f'[word="{w}"] [pos="JJ"]', f"ADJ pattern (control): {w} + JJ")

# ========================================
# PART 3: Collocation analysis by period
# ========================================
print("\n" + "#"*60)
print("# PART 3: Collocation analysis by period")
print("#"*60)

key_words = ["terribly", "awfully", "pretty"]
periods = ["1710-1780", "1780-1850", "1850-1920"]

for w in key_words:
    for p in periods:
        colloc_query(
            f'[word="{w}"] [pos="JJ"]',
            f"Collocates of '{w} + ADJ' in {p}",
            metadata_filter=f'match.text_period="{p}"',
            statistic="t-score"
        )

# ========================================
# PART 4: Manner adverb vs intensifier ratio
# ========================================
print("\n" + "#"*60)
print("# PART 4: Manner adverb vs intensifier usage ratio")
print("#"*60)

# terribly/awfully + verb (manner adverb use) vs + adjective (intensifier use)
for w in ["terribly", "awfully", "dreadfully", "horribly"]:
    freq_query(f'[word="{w}"] [class="VERB"]', f"VERB pattern (manner): {w} + VERB")
    freq_query(f'[word="{w}"] [pos="JJ"]', f"ADJ pattern (intensifier): {w} + ADJ")

# ========================================
# PART 5: Sample concordances
# ========================================
print("\n" + "#"*60)
print("# PART 5: Sample concordances")
print("#"*60)

concordance_query('[word="terribly"] [pos="JJ"]', "terribly + ADJ examples (early)",
                  metadata_filter='match.text_period="1710-1780"', max_results=5)
concordance_query('[word="terribly"] [pos="JJ"]', "terribly + ADJ examples (late)",
                  metadata_filter='match.text_period="1850-1920"', max_results=5)

print("\n\nDONE.")
