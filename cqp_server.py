"""
CQP MCP Server - Agent-Driven Corpus Linguistics
Expose CQP corpus query capabilities via MCP protocol for agent-driven corpus linguistics research

Supports two deployment modes:
- STDIO (default): local process, for single-user / development
- SSE: HTTP server, for multi-user remote deployment
"""

import json
import logging
import math
import os
import re
import subprocess
import sys

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

# Logging to stderr (required for STDIO-based MCP servers)
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("cqp-mcp-server")

# Audit logger — separate from operational logs for easy filtering
audit_logger = logging.getLogger("cqp-mcp-server.audit")

# Allowed hosts for DNS rebinding protection (comma-separated in env)
_allowed_hosts_str = os.environ.get("MCP_ALLOWED_HOSTS", "")
_allowed_hosts = [h.strip() for h in _allowed_hosts_str.split(",") if h.strip()] if _allowed_hosts_str else []

# Initialize MCP server
mcp = FastMCP(
    "cqp-corpus",
    host=os.environ.get("FASTMCP_HOST", "0.0.0.0"),
    port=int(os.environ.get("FASTMCP_PORT", "8000")),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=bool(_allowed_hosts),
        allowed_hosts=_allowed_hosts,
    ) if _allowed_hosts else TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)

# Configuration from environment variables
CQP_REGISTRY = os.environ.get("CQP_REGISTRY", "/data/cqpweb/data/registry")
CQP_DEFAULT_CORPUS = os.environ.get("CQP_CORPUS", "GUTENBERGTEST2")
MCP_AUTH_TOKEN = os.environ.get("MCP_AUTH_TOKEN", "")

# Multi-token support: JSON mapping of token -> user_id
# Format: MCP_AUTH_TOKENS='{"token1": "user_alice", "token2": "user_bob"}'
# Falls back to single MCP_AUTH_TOKEN for backward compatibility
_tokens_json = os.environ.get("MCP_AUTH_TOKENS", "")
if _tokens_json:
    try:
        MCP_AUTH_TOKENS: dict[str, str] = json.loads(_tokens_json)
    except json.JSONDecodeError:
        logger.error("MCP_AUTH_TOKENS is not valid JSON, falling back to single token")
        MCP_AUTH_TOKENS = {}
elif MCP_AUTH_TOKEN:
    MCP_AUTH_TOKENS = {MCP_AUTH_TOKEN: "default"}
else:
    MCP_AUTH_TOKENS = {}

# Corpus-specific configurations
CORPUS_PROFILES = {
    "GUTENBERGTEST2": {
        "field_mapping": """
## Positional Attributes (token-level)

| CQP Field   | Content                 | Example Values           | Query Example                |
|-------------|------------------------|--------------------------|------------------------------|
| word        | Word form              | very, the, running       | [word="very"]                |
| lemma       | Lemma                  | very, be, run            | [lemma="be"]                 |
| pos         | Coarse POS (spaCy)     | ADJ, ADV, NOUN, VERB     | [pos="ADJ"]                  |
| tag         | Fine POS (Penn TB)     | JJ, RB, NN, VBG, IN      | [tag="JJ"]                   |
| deprel      | Dependency relation    | advmod, amod, nsubj, ROOT | [deprel="advmod"]            |
| dep_head    | Head word (in dep)     | (the head word)           | [dep_head="go"]              |
| ent_type    | Named Entity (NER)     | PERSON, GPE, ORG          | [ent_type="PERSON"]          |
| word_rank   | Word frequency rank    | MS, HS, CET4              | [word_rank="MS"]             |

## Text-level Metadata
- text_id, text_author, text_category, text_language
- text_popularity, text_top_category, text_brown_category
- text_year — approximate publication/composition year (e.g. "1678", "1850", "unknown")
- text_period — historical period: ancient, medieval, early_modern, 18C, early_19C, late_19C, early_20C, late_20C, unknown

## Sentence-level Attributes
- s_clause_type, s_sentiment, s_subjectivity
- s_sen_type, s_sen_len, s_fact

## Common Query Patterns

```cql
// Intensifier + adjective
[word="very"] [pos="ADJ"]

// Search by lemma
[lemma="go"] [pos="ADV"]

// Restrict by metadata (use DOT in :: constraints)
[word="shall"] :: match.text_author="Dickens.*"

// Frequency count grouped by metadata (use SPACE in group commands)
group A matchend word by match text_category
```
""",
        "category_attr": "text_category",
        "notes": """- Corpus has ~5 million tokens
- Contains Project Gutenberg texts (English literature, multiple centuries)
- POS uses spaCy tagset (coarse: pos, fine: tag)
""",
    },
    "CLMET": {
        "field_mapping": """
## Positional Attributes (token-level)

| CQP Field | Content              | Example Values        | Query Example          |
|-----------|---------------------|-----------------------|------------------------|
| word      | Word form           | very, the, running    | [word="very"]          |
| pos       | POS (Penn Treebank) | JJ, RB, NN, VBG, IN  | [pos="JJ"]             |
| lemma     | Lemma               | very, be, run         | [lemma="be"]           |
| class     | Coarse word class   | ADJ, ADV, SUBST, VERB | [class="ADJ"]          |

Note: No dependency, NER, or word_rank attributes in this corpus.

## Text-level Metadata
- text_id, text_file
- text_author, text_gender, text_author_birth
- text_title, text_notes
- text_genre — Narrative fiction, Narrative non-fiction, Drama, LET, Treatise, Other
- text_subgenre — fict, treat, hist, let, bio, drama, travel, x, and combinations
- text_year, text_decade, text_quartcent
- text_period — 1710-1780, 1780-1850, 1850-1920

## Structural Boundaries
- s — sentence boundary
- p — paragraph boundary
- page — page boundary

## Common Query Patterns

```cql
// Adjective by Penn tag
[pos="JJ"]

// Intensifier + adjective
[word="very"] [pos="JJ"]

// Search by lemma
[lemma="go"] [pos="RB"]

// By genre (use DOT in :: constraints)
[word="shall"] :: match.text_genre="Drama"

// Frequency by genre (use SPACE in group commands)
group A matchend word by match text_genre

// By time period
[word="very"] [pos="JJ"] :: match.text_period="1710-1780"

// Frequency by period
group A matchend word by match text_period
```
""",
        "category_attr": "text_genre",
        "notes": """- CLMET 3.1: Corpus of Late Modern English Texts
- ~40 million tokens (~34 million non-punctuation)
- Time span: 1710-1920, three 70-year sub-periods
- 212 authors, 333 texts, 6 genres
- POS uses Penn Treebank tagset (pos=fine, class=coarse)
- Cite: De Smet, Flach, Tyrkko & Diller (2015)
""",
    },
    "EUROPARL": {
        "field_mapping": """
## Positional Attributes (token-level)

| CQP Field | Content              | Example Values        | Query Example          |
|-----------|---------------------|-----------------------|------------------------|
| word      | Word form           | very, the, Parliament | [word="very"]          |
| tag       | Fine POS (Penn TB)  | JJ, RB, NN, VBZ, IN  | [tag="JJ"]             |
| lemma     | Lemma               | very, be, run         | [lemma="be"]           |
| pos       | Coarse POS (spaCy)  | ADJ, ADV, NOUN, VERB  | [pos="ADJ"]            |
| deprel    | Dependency relation | advmod, nsubj, ROOT   | [deprel="advmod"]      |
| dep_head  | Head word (in dep)  | (the head word)       | [dep_head="go"]        |
| ner       | Named Entity (NER)  | PERSON, GPE, ORG      | [ner="PERSON"]         |

## Text-level Metadata
- text_id — unique speech segment ID (e.g. "ep_00_01_17_001")
- text_date — debate date (e.g. "2000-01-17")
- text_year — year (e.g. "2000", useful for diachronic queries)
- text_speaker — speaker name (e.g. "The President", "Martin Schulz")
- text_language — original language of the speech (EN, DE, FR, ES, IT, NL, etc.)
- text_chapter — chapter/topic number within a day's session

## Structural Boundaries
- s — sentence boundary

## Common Query Patterns

```cql
// Intensifier + adjective
[word="very"] [pos="ADJ"]

// Search by lemma
[lemma="democracy"]

// By speaker (use DOT in :: constraints)
[word="very"] [pos="ADJ"] :: match.text_speaker="The President"

// Frequency by year (use SPACE in group commands)
group A matchend word by match text_year

// Filter by year
[word="very"] [pos="ADJ"] :: match.text_year="2005"

// Only original English speeches (not translations)
[word="very"] [pos="ADJ"] :: match.text_language="EN"

// Frequency by speaker language (native vs translated)
group A matchend word by match text_language
```
""",
        "category_attr": "text_language",
        "notes": """- European Parliament Proceedings v7 (English)
- ~54 million tokens
- Time span: 1996-2011
- Formal political discourse (parliamentary debates)
- Metadata: speaker, date, original language
- text_language field enables translationese analysis (EN = original, others = translated)
- Cite: Koehn (2005). Europarl: A Parallel Corpus for Statistical Machine Translation. MT Summit.
""",
    },
}

# CQP syntax notes (shared across all corpora)
CQP_SYNTAX_NOTES = """
## CQP Syntax Notes

IMPORTANT: CQP uses DIFFERENT syntax for metadata in queries vs group commands:
- In query constraints (::), use DOT:  [word="very"] :: match.text_genre="Drama"
- In group commands, use SPACE:  group A match word by match text_genre
"""

# --- Validation helpers ---

# Regex to match CQP prompt prefixes like "GUTENBERGTEST2> " or "[no corpus]> "
_PROMPT_RE = re.compile(r"^(?:\[no corpus\]|[A-Z][A-Z0-9_]*)>\s?")

# Valid CQP corpus name: uppercase letters, digits, underscores
_CORPUS_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")

# Allowed CQP attribute names (alphanumeric + underscore)
_SAFE_ATTR_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _audit_log(tool_name: str, corpus: str, query: str = "", **kwargs):
    """Log a tool invocation for audit purposes."""
    parts = [f"tool={tool_name}", f"corpus={corpus}"]
    if query:
        parts.append(f"query={query!r}")
    extra = " ".join(f"{k}={v}" for k, v in kwargs.items() if v)
    if extra:
        parts.append(extra)
    audit_logger.info(" | ".join(parts))


def _validate_cqp_param(value: str, param_name: str) -> str | None:
    """Validate a CQP parameter to prevent command injection.
    Returns an error message if invalid, None if OK."""
    if ";" in value:
        return f"ERROR: '{param_name}' must not contain ';' (command separator)"
    return None


def _resolve_corpus(corpus: str) -> str:
    """Resolve and validate corpus name."""
    name = corpus.strip().upper() if corpus else CQP_DEFAULT_CORPUS
    if not _CORPUS_NAME_RE.match(name):
        raise CQPError(f"Invalid corpus name '{name}': must be uppercase letters, digits, underscores")
    # Verify corpus exists in registry
    registry_file = os.path.join(CQP_REGISTRY, name.lower())
    if os.path.isdir(CQP_REGISTRY) and not os.path.isfile(registry_file):
        available = [f.upper() for f in sorted(os.listdir(CQP_REGISTRY))
                     if os.path.isfile(os.path.join(CQP_REGISTRY, f))
                     and not f.startswith(".") and "__" not in f
                     and not f.endswith("~") and not f.endswith(".bak")]
        raise CQPError(
            f"Corpus '{name}' not found in registry. "
            f"Available: {', '.join(available)}"
        )
    return name


# --- CQP execution layer (local subprocess) ---

# CQP command keywords that get echoed back
_CMD_PREFIXES = ("set Context", "show +", "A =", "size A", "cat A",
                 "group A", "count A", "info ")


class CQPError(Exception):
    """Raised when CQP execution fails."""
    pass


# Regex to extract corpus size from `info` output
_CORPUS_SIZE_RE = re.compile(r"Size:\s*([\d,]+)")

# Cache for corpus sizes (token counts)
_corpus_size_cache: dict[str, int] = {}


def _get_corpus_size(corpus_name: str) -> int:
    """Get the total token count for a corpus. Results are cached."""
    if corpus_name in _corpus_size_cache:
        return _corpus_size_cache[corpus_name]

    result = _cqp_exec(f"{corpus_name}; info {corpus_name};")
    m = _CORPUS_SIZE_RE.search(result)
    if not m:
        raise CQPError(f"Could not determine size of corpus '{corpus_name}'")
    size = int(m.group(1).replace(",", ""))
    _corpus_size_cache[corpus_name] = size
    return size


def _cqp_exec(cqp_commands: str, timeout: int = 30) -> str:
    """Execute CQP commands via local subprocess.
    Raises CQPError on failure."""
    try:
        result = subprocess.run(
            ["cqp", "-e", "-r", CQP_REGISTRY],
            input=cqp_commands,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise CQPError("cqp binary not found — is CWB installed and in PATH?")
    except subprocess.TimeoutExpired:
        raise CQPError(f"CQP query timed out after {timeout}s")
    except Exception as e:
        raise CQPError(f"Failed to run cqp: {e}")

    # Log real stderr (filter out benign CQP messages)
    if result.stderr:
        real_errors = [
            line for line in result.stderr.strip().splitlines()
            if line.strip()
            and "Warning" not in line
            and "Done." not in line
        ]
        if real_errors:
            logger.warning(f"CQP stderr: {chr(10).join(real_errors)}")

    raw = result.stdout

    # Clean up CQP output
    lines = raw.strip().split("\n")
    cleaned = []
    for line in lines:
        # Strip CQP prompt prefix
        line = _PROMPT_RE.sub("", line)

        # Skip boilerplate
        if line.strip() in ("", "Done. Share and enjoy!"):
            continue

        # Skip echoed CQP command lines
        stripped = line.strip()
        if stripped.startswith(_CMD_PREFIXES):
            continue
        # Skip corpus selection echoes (e.g. "GUTENBERGTEST2;" or combined command echoes)
        first_part = stripped.split(";")[0].strip()
        if first_part and _CORPUS_NAME_RE.match(first_part) and ";" in stripped:
            continue
        # Skip truncated command echoes (start with < from prompt stripping)
        if stripped.startswith("<") and ("=" in stripped or ";" in stripped):
            continue

        # Skip sort pipe errors
        if "sort: write failed" in line or "sort: write error" in line:
            continue

        # Keep CQP error lines for debugging
        cleaned.append(line)

    return "\n".join(cleaned).strip()


def _parse_cqp_result(raw: str) -> tuple[int | None, str, str | None]:
    """Parse CQP output that starts with a size line.
    Returns (size, remaining_output, error_message).
    If size can't be parsed or CQP errors found, error_message is set."""
    lines = raw.strip().split("\n")

    # Check for CQP errors anywhere in output
    error_lines = [l for l in lines if "CQP Error:" in l or "CQP Syntax Error:" in l]
    if error_lines:
        return None, raw, "CQP error: " + "; ".join(error_lines)

    if not lines:
        return None, "", "Empty CQP output"

    # First line should be the size from `size A;`
    size_str = lines[0].strip()
    try:
        size = int(size_str)
    except ValueError:
        return None, raw, f"Unexpected first line (expected hit count): {size_str}"

    remaining = "\n".join(lines[1:])
    return size, remaining, None


# --- MCP Tools ---

@mcp.tool()
def list_corpora() -> str:
    """List all available corpora in the CQP registry.
    Call this to see which corpus names can be used with other tools."""
    _audit_log("list_corpora", "(all)")
    registry_path = CQP_REGISTRY
    if not os.path.isdir(registry_path):
        return f"ERROR: Registry directory not found: {registry_path}"

    corpora = []
    for filename in sorted(os.listdir(registry_path)):
        filepath = os.path.join(registry_path, filename)
        if not os.path.isfile(filepath) or filename.startswith("."):
            continue
        # Skip internal/derived corpora
        if "__" in filename or filename.endswith("~") or filename.endswith(".bak"):
            continue
        name = filename.upper()
        has_profile = "(*)" if name in CORPUS_PROFILES else ""
        corpora.append(f"- {name} {has_profile}")

    if not corpora:
        return "No corpora found in registry."

    return (
        f"Available corpora (registry: {registry_path}):\n"
        + "\n".join(corpora)
        + "\n\n(*) = has detailed field mapping profile"
        + f"\n\nDefault corpus: {CQP_DEFAULT_CORPUS}"
    )


@mcp.tool()
def corpus_info(corpus: str = "") -> str:
    """Get information about a CQP corpus, including field mapping, metadata,
    and query syntax. ALWAYS call this first before making queries, to understand
    the corpus structure and the correct field names.

    Args:
        corpus: Corpus name (e.g. "CLMET", "GUTENBERGTEST2").
            Leave empty to use the default corpus.
            Call list_corpora() to see available corpora.
    """
    try:
        corpus_name = _resolve_corpus(corpus)
    except CQPError as e:
        return f"ERROR: {e}"

    _audit_log("corpus_info", corpus_name)

    # Get corpus info
    try:
        size_result = _cqp_exec(f"{corpus_name}; info {corpus_name};")
    except CQPError as e:
        return f"ERROR: Failed to query corpus '{corpus_name}': {e}"

    # Use corpus-specific profile, or fall back to generic info
    profile = CORPUS_PROFILES.get(corpus_name)

    if profile:
        category_attr = profile["category_attr"]
        try:
            categories = _cqp_exec(
                f'{corpus_name}; A = [word="the"]; group A match word by match {category_attr};'
            )
        except CQPError as e:
            categories = f"(failed to query categories: {e})"
        field_mapping = profile["field_mapping"]
        notes = profile["notes"]
    else:
        categories = "(no profile for this corpus — category query skipped)"
        field_mapping = "(no field mapping available — use `info` output above)"
        notes = ""

    return f"""# Corpus: {corpus_name}

## Basic Info
{size_result}

## Genre / Category Distribution
{categories}

## Field Mapping
{field_mapping}

{CQP_SYNTAX_NOTES}

## Notes
{notes}"""


@mcp.tool()
def cqp_query(
    query: str,
    corpus: str = "",
    context_words: int = 10,
    show_attributes: str = "",
    max_results: int = 20,
    offset: int = 0,
    metadata_filter: str = "",
) -> str:
    """Execute a CQP query and return concordance results (KWIC format).

    Args:
        query: CQP query expression. Examples:
            - [word="very"] [pos="ADJ"]  (word + POS)
            - "shall" | "will"  (alternatives)
            - [lemma="go"] []{0,3} [pos="NOUN"]  (pattern with gap)
        corpus: Corpus name. Leave empty for default.
        context_words: Number of context words on each side (default 10)
        show_attributes: Space-separated attributes to show, e.g. "lemma pos tag".
            Leave empty for word-only display.
        max_results: Maximum number of concordance lines to return (default 20, max 200)
        offset: Start from this result number (for pagination)
        metadata_filter: Optional metadata constraint appended as :: clause.
            Examples: 'match.text_category="Poetry"'
                      'match.text_author="Dickens.*"'
            Multiple constraints: 'match.text_category="Poetry" & match.s_sentiment="PT"'
            Leave empty for no metadata filtering.
            Note: Available metadata fields vary by corpus. Call corpus_info() first
            to see the correct field names for the current corpus.
    """
    try:
        corpus_name = _resolve_corpus(corpus)
    except CQPError as e:
        return f"ERROR: {e}"

    max_results = min(max_results, 200)
    end = offset + max_results - 1

    # Validate inputs
    for val, name in [(query, "query"), (metadata_filter, "metadata_filter")]:
        if val and (err := _validate_cqp_param(val, name)):
            return err
    if show_attributes:
        for attr in show_attributes.split():
            if not _SAFE_ATTR_RE.match(attr):
                return f"ERROR: invalid attribute name '{attr}' in show_attributes"

    _audit_log("cqp_query", corpus_name, query,
               metadata_filter=metadata_filter,
               offset=str(offset), max_results=str(max_results))

    show_cmd = ""
    if show_attributes:
        show_cmd = " ".join(f"show +{attr};" for attr in show_attributes.split())

    # Resolve @subcorpus references and build query
    try:
        metadata_filter = _resolve_metadata_filter(metadata_filter, corpus_name)
    except CQPError as e:
        return f"ERROR: {e}"
    full_query = query
    if metadata_filter:
        full_query = f"{query} :: {metadata_filter}"

    cqp = f"""{corpus_name};
set Context {context_words} words;
{show_cmd}
A = {full_query};
size A;
cat A {offset} {end};"""

    try:
        result = _cqp_exec(cqp)
    except CQPError as e:
        return f"ERROR: {e}"

    size, body, error = _parse_cqp_result(result)
    if error:
        return f"ERROR: {error}\n\nRaw output:\n{result}"

    return f"Total hits: {size}\nShowing {offset}-{end}:\n\n{body}"


@mcp.tool()
def cqp_frequency(
    query: str,
    corpus: str = "",
    count_by: str = "word",
    anchor: str = "matchend",
    group_by: str = "",
    max_results: int = 50,
    metadata_filter: str = "",
    normalize: bool = False,
) -> str:
    """Execute a CQP query and return frequency counts.

    Args:
        query: CQP query expression. Examples:
            - [word="very"] [pos="ADJ"]
            - [lemma="go"]
        corpus: Corpus name. Leave empty for default.
        count_by: Which attribute of matched tokens to count.
            Use "word" for word forms, "lemma" for lemmas,
            "pos" for POS tags, "tag" for fine POS.
            Default: "word".
        anchor: Which matched token to count. Use "match" for the first matched
            token, "matchend" for the last. Default: "matchend".
            For single-token queries both are equivalent.
            Example: for [word="very"] [pos="ADJ"], "matchend" counts the adjective,
            "match" counts "very".
        group_by: Optional grouping attribute for cross-tabulation.
            Use text-level metadata like "match text_author" or "match text_category"
            (note: use SPACE not dot between match and attribute name).
            Available: text_author, text_category, text_top_category, text_brown_category,
            text_language, text_popularity, text_year, text_period.
            Sentence-level: match s_clause_type, match s_sentiment, match s_subjectivity.
            Leave empty for simple frequency count.
            Note: Available metadata fields vary by corpus. Call corpus_info() first
            to see the correct field names for the current corpus.
        max_results: Maximum number of frequency entries to return (default 50)
        metadata_filter: Optional metadata constraint appended as :: clause.
            Examples: 'match.text_category="Poetry"'
                      'match.text_author="Dickens.*"'
            Leave empty for no metadata filtering.
        normalize: If True, add normalized frequency per million tokens alongside
            raw counts. Essential for cross-corpus or cross-period comparisons.
    """
    try:
        corpus_name = _resolve_corpus(corpus)
    except CQPError as e:
        return f"ERROR: {e}"

    # Validate inputs
    if anchor not in ("match", "matchend"):
        return "ERROR: anchor must be 'match' or 'matchend'"
    for val, name in [(query, "query"), (count_by, "count_by"),
                      (group_by, "group_by"), (metadata_filter, "metadata_filter")]:
        if val and (err := _validate_cqp_param(val, name)):
            return err
    if not _SAFE_ATTR_RE.match(count_by):
        return f"ERROR: invalid attribute name '{count_by}' in count_by"

    _audit_log("cqp_frequency", corpus_name, query,
               count_by=count_by, anchor=anchor, group_by=group_by,
               metadata_filter=metadata_filter)

    # Resolve @subcorpus references and build query
    try:
        metadata_filter = _resolve_metadata_filter(metadata_filter, corpus_name)
    except CQPError as e:
        return f"ERROR: {e}"
    full_query = query
    if metadata_filter:
        full_query = f"{query} :: {metadata_filter}"

    if group_by:
        # Validate group_by format: "match <attr>" or "matchend <attr>"
        parts = group_by.split()
        if len(parts) != 2 or parts[0] not in ("match", "matchend"):
            return (
                "ERROR: group_by must be 'match <attribute>' or 'matchend <attribute>'. "
                "Example: 'match text_category', 'matchend pos'. "
                "Note: use SPACE between match/matchend and attribute name."
            )
        if not _SAFE_ATTR_RE.match(parts[1]):
            return f"ERROR: invalid attribute name '{parts[1]}' in group_by"
        freq_cmd = f"group A {anchor} {count_by} by {group_by}"
    else:
        freq_cmd = f"group A {anchor} {count_by}"

    cqp = f"""{corpus_name};
A = {full_query};
size A;
{freq_cmd} > "| sort -t\\t -k2 -rn | head -{max_results}";"""

    try:
        result = _cqp_exec(cqp, timeout=60)
    except CQPError as e:
        return f"ERROR: {e}"

    size, body, error = _parse_cqp_result(result)
    if error:
        return f"ERROR: {error}\n\nRaw output:\n{result}"

    header = f"Total hits: {size}\n"

    if normalize:
        try:
            corpus_size = _get_corpus_size(corpus_name)
        except CQPError as e:
            return f"Total hits: {size}\n(normalization failed: {e})\n\nFrequency counts (top {max_results}):\n\n{body}"

        # Parse tab-separated freq lines and append per-million values
        norm_lines = []
        for line in body.split("\n"):
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                try:
                    raw_count = int(parts[-1])
                    pmw = raw_count / corpus_size * 1_000_000
                    norm_lines.append(f"{line}\t{pmw:.2f}")
                except ValueError:
                    norm_lines.append(line)
            else:
                norm_lines.append(line)

        header += f"Corpus size: {corpus_size:,} tokens\n"
        header += f"Frequency counts (top {max_results}, last column = per million words):\n\n"
        return header + "\n".join(norm_lines)

    return header + f"Frequency counts (top {max_results}):\n\n{body}"


# --- Subcorpus definitions (in-memory) ---

# Named subcorpora: mapping of name -> {corpus, filter, description}
_subcorpora: dict[str, dict[str, str]] = {}

# Valid subcorpus name: lowercase alphanumeric + underscore/dash
_SUBCORPUS_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]*$")


@mcp.tool()
def define_subcorpus(
    name: str,
    corpus: str,
    metadata_filter: str,
    description: str = "",
) -> str:
    """Define a named subcorpus for reuse across queries.

    A subcorpus is a saved metadata filter that can be referenced by name
    in cqp_query, cqp_frequency, and cqp_collocation tools via the
    metadata_filter parameter using @name syntax.

    Args:
        name: Name for the subcorpus (alphanumeric, underscore, dash).
            Example: "poetry-18c", "dickens_novels"
        corpus: Which corpus this subcorpus belongs to.
        metadata_filter: The metadata constraint expression.
            Examples:
                'match.text_category="Poetry"'
                'match.text_period="18C" & match.text_category="Fiction"'
                'match.text_author="Dickens.*"'
        description: Optional human-readable description.
    """
    if not _SUBCORPUS_NAME_RE.match(name):
        return "ERROR: subcorpus name must start with a letter and contain only letters, digits, underscores, dashes"
    if len(name) > 50:
        return "ERROR: subcorpus name must be 50 characters or fewer"
    if err := _validate_cqp_param(metadata_filter, "metadata_filter"):
        return err
    if not metadata_filter.strip():
        return "ERROR: metadata_filter cannot be empty"

    try:
        corpus_name = _resolve_corpus(corpus)
    except CQPError as e:
        return f"ERROR: {e}"

    _audit_log("define_subcorpus", corpus_name, name=name, metadata_filter=metadata_filter)

    _subcorpora[name] = {
        "corpus": corpus_name,
        "filter": metadata_filter.strip(),
        "description": description,
    }
    return f"Subcorpus '{name}' defined for {corpus_name}: {metadata_filter}"


@mcp.tool()
def list_subcorpora() -> str:
    """List all defined subcorpora.

    Shows named subcorpora that can be referenced in queries using @name
    in the metadata_filter parameter.
    """
    _audit_log("list_subcorpora", "(all)")
    if not _subcorpora:
        return "No subcorpora defined. Use define_subcorpus() to create one."

    lines = []
    for name, info in sorted(_subcorpora.items()):
        desc = f" — {info['description']}" if info['description'] else ""
        lines.append(f"  @{name} [{info['corpus']}]: {info['filter']}{desc}")
    return "Defined subcorpora:\n" + "\n".join(lines) + \
        "\n\nUse @name in metadata_filter to apply, e.g. metadata_filter='@poetry-18c'"


def _resolve_metadata_filter(metadata_filter: str, corpus_name: str) -> str:
    """Resolve @subcorpus references in metadata_filter."""
    if not metadata_filter or not metadata_filter.strip().startswith("@"):
        return metadata_filter

    name = metadata_filter.strip()[1:]  # strip @
    if name not in _subcorpora:
        raise CQPError(
            f"Subcorpus '@{name}' not found. "
            f"Available: {', '.join('@' + n for n in sorted(_subcorpora)) or '(none)'}"
        )
    sub = _subcorpora[name]
    if sub["corpus"] != corpus_name:
        raise CQPError(
            f"Subcorpus '@{name}' is defined for {sub['corpus']}, "
            f"but current corpus is {corpus_name}"
        )
    return sub["filter"]


# Regex to strip XML/SGML tags from CQP output
_XML_TAG_RE = re.compile(r"<[^>]+>")


@mcp.tool()
def cqp_collocation(
    query: str,
    corpus: str = "",
    window: int = 5,
    min_freq: int = 3,
    statistic: str = "MI",
    max_results: int = 30,
    attribute: str = "word",
    metadata_filter: str = "",
) -> str:
    """Compute collocations (co-occurring words) for a CQP query.

    Calculates association strength between the query matches and words
    in the surrounding context. Essential for identifying significant
    word combinations and phraseological patterns.

    Args:
        query: CQP query for the node word/pattern. Examples:
            - [lemma="make"]
            - [word="very"]
        corpus: Corpus name. Leave empty for default.
        window: Context window size (words on each side). Default 5.
        min_freq: Minimum co-occurrence frequency to include. Default 3.
        statistic: Association measure to rank by. Options:
            - "MI" (Mutual Information) — favors rare but exclusive collocates
            - "t-score" — favors frequent collocates, good for typical usage
            - "Dice" — balanced measure, harmonic mean of conditional probs
            - "log-likelihood" — robust statistical significance test (G2)
            Default: "MI".
        max_results: Maximum collocates to return (default 30).
        attribute: Token attribute to count (default "word", also "lemma", "pos").
        metadata_filter: Optional metadata constraint (same as cqp_query).
    """
    try:
        corpus_name = _resolve_corpus(corpus)
    except CQPError as e:
        return f"ERROR: {e}"

    if statistic not in ("MI", "t-score", "Dice", "log-likelihood"):
        return "ERROR: statistic must be 'MI', 't-score', 'Dice', or 'log-likelihood'"
    if not _SAFE_ATTR_RE.match(attribute):
        return f"ERROR: invalid attribute name '{attribute}'"
    for val, name in [(query, "query"), (metadata_filter, "metadata_filter")]:
        if val and (err := _validate_cqp_param(val, name)):
            return err

    _audit_log("cqp_collocation", corpus_name, query,
               statistic=statistic, window=str(window),
               attribute=attribute, metadata_filter=metadata_filter)

    window = max(1, min(window, 10))

    # Resolve @subcorpus references and build query
    try:
        metadata_filter = _resolve_metadata_filter(metadata_filter, corpus_name)
    except CQPError as e:
        return f"ERROR: {e}"
    full_query = query
    if metadata_filter:
        full_query = f"{query} :: {metadata_filter}"

    # Step 1: Get corpus size and query hit count
    try:
        corpus_size = _get_corpus_size(corpus_name)
    except CQPError as e:
        return f"ERROR: {e}"

    # Step 2: Execute query, get context with window
    # Limit to 5000 matches for performance
    cqp = f"""{corpus_name};
set Context {window} words;
show +{attribute};
A = {full_query};
size A;
cat A 0 4999;"""

    try:
        result = _cqp_exec(cqp, timeout=60)
    except CQPError as e:
        return f"ERROR: {e}"

    size, body, error = _parse_cqp_result(result)
    if error:
        return f"ERROR: {error}\n\nRaw output:\n{result}"

    if size == 0:
        return "No matches found for query."

    sample_note = ""
    if size > 5000:
        sample_note = f"\n(Sampled first 5000 of {size} matches for collocation analysis)"

    # Step 3: Parse concordance lines to extract context words
    # CQP output format: left_context <<match>> right_context
    # With show +attr, tokens appear as "word/attr"
    node_freq = min(size, 5000)  # actual matches analyzed
    collocate_freq: dict[str, int] = {}

    for line in body.split("\n"):
        line = line.strip()
        if not line:
            continue
        # Remove XML tags
        line = _XML_TAG_RE.sub("", line)

        # Split on match markers
        parts = line.split("<<")
        if len(parts) < 2:
            continue
        left = parts[0]
        rest = parts[1].split(">>")
        if len(rest) < 2:
            continue
        right = rest[1]

        # Extract words from left and right context
        for ctx in (left, right):
            tokens = ctx.split()
            for token in tokens:
                # With show +attr, format is "word/attr" — take first part
                w = token.split("/")[0].strip() if attribute != "word" else token.strip()
                if not w or len(w) < 2:
                    continue
                # Skip punctuation-only tokens
                if all(c in '.,;:!?"\'-()[]{}' for c in w):
                    continue
                collocate_freq[w] = collocate_freq.get(w, 0) + 1

    # Filter by min_freq
    collocate_freq = {w: f for w, f in collocate_freq.items() if f >= min_freq}

    if not collocate_freq:
        return f"Total hits: {size}\nNo collocates found with min_freq >= {min_freq}."

    # Step 4: Get corpus frequencies for top candidate collocates
    # Sort by raw freq first, take top candidates
    candidates = sorted(collocate_freq.items(), key=lambda x: x[1], reverse=True)[:max_results * 3]

    # Batch query: get corpus frequency for each candidate
    collocate_corpus_freq: dict[str, int] = {}
    # Query in batches to avoid timeout
    batch_size = 20
    for i in range(0, len(candidates), batch_size):
        batch = candidates[i:i + batch_size]
        cmds = [f"{corpus_name};"]
        for w, _ in batch:
            # Escape special regex chars for CQP query
            escaped = w.replace("\\", "\\\\").replace('"', '\\"')
            cmds.append(f'B = [{attribute}="{escaped}"]; size B;')
        try:
            batch_result = _cqp_exec("\n".join(cmds), timeout=30)
        except CQPError:
            continue
        # Parse sizes from output
        sizes = [s.strip() for s in batch_result.strip().split("\n") if s.strip()]
        for j, (w, _) in enumerate(batch):
            if j < len(sizes):
                try:
                    collocate_corpus_freq[w] = int(sizes[j])
                except ValueError:
                    pass

    # Step 5: Calculate association measures
    N = corpus_size
    results = []
    for w, o11 in collocate_freq.items():
        if w not in collocate_corpus_freq:
            continue
        c1 = collocate_corpus_freq[w]  # corpus freq of collocate
        r1 = node_freq * window * 2    # expected window tokens
        e11 = r1 * c1 / N if N > 0 else 0

        if e11 == 0 or o11 == 0 or c1 == 0:
            continue

        if statistic == "MI":
            score = math.log2(o11 / e11) if e11 > 0 else 0
        elif statistic == "t-score":
            score = (o11 - e11) / math.sqrt(o11) if o11 > 0 else 0
        elif statistic == "Dice":
            score = 2 * o11 / (node_freq + c1) if (node_freq + c1) > 0 else 0
        elif statistic == "log-likelihood":
            # G2 log-likelihood
            o12 = r1 - o11
            o21 = c1 - o11
            o22 = N - r1 - o21
            score = 0
            for oij, eij in [
                (o11, e11),
                (o12, r1 - e11),
                (o21, c1 - e11),
                (o22, N - r1 - c1 + e11),
            ]:
                if oij > 0 and eij > 0:
                    score += 2 * oij * math.log(oij / eij)
        else:
            score = 0

        results.append((w, o11, c1, score))

    # Sort by score
    results.sort(key=lambda x: x[3], reverse=True)
    results = results[:max_results]

    if not results:
        return f"Total hits: {size}\nNo significant collocates found."

    # Format output
    lines = [f"{'Collocate':<20} {'Co-freq':>8} {'Corpus freq':>12} {statistic:>10}"]
    lines.append("-" * 54)
    for w, cofreq, corpfreq, score in results:
        lines.append(f"{w:<20} {cofreq:>8} {corpfreq:>12} {score:>10.3f}")

    header = f"Total hits: {size}{sample_note}\n"
    header += f"Collocations (window={window}, min_freq={min_freq}, measure={statistic}):\n\n"
    return header + "\n".join(lines)


# --- Auth middleware for SSE mode ---

class TokenAuthMiddleware:
    """Pure ASGI middleware for bearer token auth.
    Compatible with SSE streaming (unlike BaseHTTPMiddleware)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Extract Authorization header
        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode()

        if not auth_header.startswith("Bearer "):
            await self._send_error(send, 401, "Missing or invalid Authorization header")
            return

        token = auth_header[len("Bearer "):]
        user_id = MCP_AUTH_TOKENS.get(token)
        if user_id is None:
            await self._send_error(send, 403, "Invalid token")
            return

        # Store user identity in ASGI scope for downstream use
        scope.setdefault("state", {})["user_id"] = user_id

        return await self.app(scope, receive, send)

    @staticmethod
    async def _send_error(send, status: int, message: str):
        body = json.dumps({"error": message}).encode()
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        })
        await send({
            "type": "http.response.body",
            "body": body,
        })


def _create_auth_app(mcp_app):
    """Wrap the MCP ASGI app with token authentication."""
    return TokenAuthMiddleware(mcp_app)


# --- Entry point ---

if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "stdio")

    if transport == "sse" and MCP_AUTH_TOKENS:
        # SSE mode with token auth: build custom ASGI app
        import uvicorn

        host = os.environ.get("FASTMCP_HOST", "0.0.0.0")
        port = int(os.environ.get("FASTMCP_PORT", "8000"))

        # Get the raw ASGI app from FastMCP, then wrap with auth
        mcp_app = mcp.sse_app()
        app = _create_auth_app(mcp_app)

        logger.info(f"Starting CQP MCP server (SSE + auth) on {host}:{port}")
        uvicorn.run(app, host=host, port=port)
    else:
        # STDIO or SSE without auth
        mcp.run(transport=transport)
