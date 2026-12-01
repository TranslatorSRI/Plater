"""
Checks applied to caller-supplied Cypher before it is sent to the graph backend.

LOAD CSV makes the database fetch a URL (or read a local file) and return the contents. Neo4j Community has no
setting to disable it, so it is rejected here instead.

APOC procedures and functions that run Cypher given to them as text, or that read files, URLs, other systems or the
server configuration, are rejected as well. Without that, LOAD CSV could be hidden from the scan inside a string
(apoc.cypher.run) or replaced by an equivalent (apoc.load.json). The Graph Data Science library (gds.*) is rejected
entirely: gds.graph.project.cypher also runs Cypher given to it as text, and Plater does not use GDS.
This is a second layer: the database should also restrict what it loads with dbms.security.procedures.allowlist.

This is a text scan, not a Cypher parser. It is written to err towards rejecting: a query is scanned in every form
the database could plausibly read it in, and is rejected if any of them contains LOAD CSV or a blocked procedure.
"""
import re

# Things that can contain the words "LOAD CSV" without being a LOAD CSV clause. Matched in one left-to-right pass,
# so a quote inside a comment (or a comment marker inside a string) is not misread. Unterminated strings and comments
# do not match, which leaves their contents in place to be scanned.
_NON_CODE = re.compile(
    r"""
      '(?:\\.|[^'\\])*'      # single-quoted string
    | "(?:\\.|[^"\\])*"      # double-quoted string
    | `(?:``|[^`])*`         # backtick-quoted identifier
    | /\*.*?\*/              # block comment
    | //[^\n\r]*             # line comment
    """,
    re.DOTALL | re.VERBOSE,
)

# \s is unicode-aware for str patterns, it covers the non-ASCII whitespace Neo4j accepts between keywords (e.g. NBSP).
# U+180E (Mongolian vowel separator) is listed as whitespace in the Cypher grammar but is not in Python's \s, so it is
# added here. Neo4j 5.26.1 and 5.26.34 reject it between LOAD and CSV, this is a precaution for other versions.
# It is written with chr() so that the source does not contain an invisible character.
_WHITESPACE = r"[\s" + chr(0x180E) + "]"

# A digit is deliberately allowed directly before LOAD, in case a parser lets a number literal end right where the
# keyword starts (LIMIT 1LOAD CSV ...). Neo4j 5.26.1 and 5.26.34 reject that as a syntax error, so this is also a
# precaution. The cost is rejecting a name like x1load followed by a name starting with csv.
_LOAD_CSV = re.compile(r"(?<![A-Za-z_$])LOAD" + _WHITESPACE + r"+CSV(?![A-Za-z0-9_])", re.IGNORECASE)

# Neo4j replaces \uXXXX escapes before it tokenizes a query, anywhere in the text, not only inside strings.
# That means an escape can spell part of a keyword (an escaped C in CSV), stand in for the space between LOAD and
# CSV, end a line comment (an escaped newline) or close a string, block comment or backtick-quoted name (an escaped
# quote, asterisk or backtick). All of these ran as LOAD CSV on Neo4j 5.26.1 and 5.26.34.
# The escapes are described in words here on purpose: written out, they risk being decoded by an editor or tool.
# Neo4j ignores the escape when the backslash is itself escaped, that is the "strict" form here.
# The "naive" form decodes every escape regardless, in case a backend or version does not make that distinction.
_UNICODE_ESCAPE_STRICT = re.compile(r"(?<!\\)((?:\\\\)*)\\u([0-9a-fA-F]{4})")
_UNICODE_ESCAPE_NAIVE = re.compile(r"\\u+([0-9a-fA-F]{4})")


def _readings(query: str):
    """The forms in which a backend might read the query text."""
    yield query
    yield _UNICODE_ESCAPE_STRICT.sub(lambda m: m.group(1) + chr(int(m.group(2), 16)), query)
    yield _UNICODE_ESCAPE_NAIVE.sub(lambda m: chr(int(m.group(1), 16)), query)


def contains_load_csv(query: str) -> bool:
    """
    Returns True if the query contains a LOAD CSV clause, or could be read by the database as containing one.
    The words appearing inside a string literal, a comment or a backtick-quoted name do not count.
    """
    return any(_LOAD_CSV.search(_NON_CODE.sub(" ", reading)) for reading in _readings(query))


# APOC namespaces (core and extended) that must not be reachable from caller-supplied Cypher:
# - they run Cypher passed to them as text, which the LOAD CSV scan can't see into:
#   cypher, periodic, do, when, case, trigger, custom, graph (fromCypher), systemdb
# - they read or write files, URLs or other systems:
#   load, import, export, xml, bolt, es, mongo, mongodb, couchbase, redis, model, dv, ml, nlp, vectordb, gephi,
#   spatial (geocode), log, metrics
# - they expose server configuration or stored values: config, static, get
# A whole namespace is blocked even when only some of its members are a problem.
_BLOCKED_APOC_NAMESPACES = (
    "cypher", "periodic", "do", "when", "case", "trigger", "custom", "graph", "systemdb",
    "load", "import", "export", "xml", "bolt", "es", "mongo", "mongodb", "couchbase", "redis", "model", "dv", "ml",
    "nlp", "vectordb", "gephi", "spatial", "log", "metrics",
    "config", "static", "get",
)

# Libraries that are blocked entirely, whatever comes after the first dot.
# gds: gds.graph.project.cypher runs Cypher passed to it as text. On Neo4j 5.26.1 with GDS 2.13.2 it ran a LOAD CSV
# hidden in its node query, in a read session. Plater does not use GDS, so nothing of it needs to be reachable.
# The cost is rejecting a query that uses gds as a variable name and reads a property from it (gds.name).
_BLOCKED_LIBRARIES = ("gds",)

# Whitespace (and comments, which are replaced by a space before this is applied) is allowed around the dot.
# The name is matched anywhere, not only after CALL, because some of these are functions (apoc.cypher.runFirstColumn*).
_BLOCKED_PROCEDURE = re.compile(
    r"(?<![A-Za-z0-9_$])(?:"
    r"apoc" + _WHITESPACE + r"*\." + _WHITESPACE + r"*(?:" + "|".join(_BLOCKED_APOC_NAMESPACES) + r")(?![A-Za-z0-9_])"
    r"|(?:" + "|".join(_BLOCKED_LIBRARIES) + r")" + _WHITESPACE + r"*\."
    r")",
    re.IGNORECASE,
)


def _strip_non_code_keep_names(match: re.Match) -> str:
    """
    Replaces strings and comments with a space, but keeps the contents of backtick-quoted names, because a procedure
    name can be written quoted (`apoc`.`cypher`.run). The name is padded with spaces so that it can't join up with
    the text next to it (CALL`apoc`.cypher.run is valid without any whitespace).
    """
    text = match.group(0)
    if text.startswith("`"):
        return " " + text[1:-1].replace("``", "`") + " "
    return " "


def contains_blocked_procedure(query: str) -> bool:
    """
    Returns True if the query refers to an APOC procedure or function in one of the blocked namespaces, or to anything
    in a blocked library (gds), or could be read by the database as doing so. The name appearing inside a string
    literal or a comment does not count.
    """
    return any(_BLOCKED_PROCEDURE.search(_NON_CODE.sub(_strip_non_code_keep_names, reading))
               for reading in _readings(query))


# Labels and relationship types are placed into queries inside backticks, they can't be passed as query parameters.
# Biolink categories and predicates only need these characters. Anything else, in particular a backtick or a
# backslash (see the unicode escapes above), could end the quoted name and continue as Cypher.
_SAFE_NAME = re.compile(r"[A-Za-z0-9_:.\-]+", re.ASCII)


def is_safe_name(name: str) -> bool:
    """Returns True if name can be placed inside backticks in a query as a label or relationship type."""
    return bool(_SAFE_NAME.fullmatch(name))
