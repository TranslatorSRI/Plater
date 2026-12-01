"""
Checks applied to caller-supplied Cypher before it is sent to the graph backend.

LOAD CSV makes the database fetch a URL (or read a local file) and return the contents. Neo4j Community has no
setting to disable it, so it is rejected here instead.

This is a text scan, not a Cypher parser. It is written to err towards rejecting: a query is scanned in every form
the database could plausibly read it in, and is rejected if any of them contains LOAD CSV.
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


# Labels and relationship types are placed into queries inside backticks, they can't be passed as query parameters.
# Biolink categories and predicates only need these characters. Anything else, in particular a backtick or a
# backslash (see the unicode escapes above), could end the quoted name and continue as Cypher.
_SAFE_NAME = re.compile(r"[A-Za-z0-9_:.\-]+", re.ASCII)


def is_safe_name(name: str) -> bool:
    """Returns True if name can be placed inside backticks in a query as a label or relationship type."""
    return bool(_SAFE_NAME.fullmatch(name))
