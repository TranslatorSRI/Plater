import pytest

from PLATER.services.util.cypher_guard import contains_blocked_procedure, contains_load_csv, is_safe_name

# A literal backslash followed by u, as it would appear in query text sent by a caller. It is built with chr() so
# that no editor, tool or copy/paste step can turn the escapes below into the characters they stand for, which
# would silently make these cases test plain text instead (see test_escape_cases_contain_escapes).
ESC = chr(92) + "u"
MONGOLIAN_VOWEL_SEPARATOR = chr(0x180E)

REJECTED = [
    "LOAD CSV FROM 'https://example.com' AS l RETURN l LIMIT 1",
    "load csv with headers from 'file:///etc/passwd' as l return l",
    "LOAD\n\tCSV FROM 'x' AS l RETURN l",
    "LOAD\N{NO-BREAK SPACE}CSV FROM 'x' AS l RETURN l",
    "LOAD" + MONGOLIAN_VOWEL_SEPARATOR + "CSV FROM 'x' AS l RETURN l",
    "LOAD /* hi */ CSV FROM 'x' AS l RETURN l",
    "LOAD // hi\n CSV FROM 'x' AS l RETURN l",
    "CYPHER 5 LOAD CSV FROM 'x' AS l RETURN l",
    "MATCH (n) WITH n LIMIT 1 CALL { LOAD CSV FROM 'x' AS l RETURN l } RETURN l",
    "// ' \n LOAD CSV FROM 'x' AS l RETURN l //'",
    "RETURN 'a' AS x UNION LOAD CSV FROM \"x\" AS l RETURN l AS x",
    "/* unterminated LOAD CSV FROM 'x' AS l RETURN l",
    "RETURN 'unterminated LOAD CSV FROM x AS l RETURN l",
    # a number literal ending right where the keyword starts
    "MATCH (n) WITH n LIMIT 1LOAD CSV FROM 'x' AS l RETURN l",
    "RETURN 1 AS x UNION WITH 0.5LOAD CSV FROM 'x' AS l RETURN 2 AS x",
]

# Unicode escapes, the backslash-u sequences are literally in the query text.
# Checked on Neo4j 5.26.1 and 5.26.34: the escaped C, space, newline, quote, asterisk and NBSP cases ran as LOAD CSV.
# The escaped L at the very start of the query, the repeated u and the escaped U+180E were syntax errors there,
# they are rejected here anyway as a precaution.
REJECTED_ESCAPED = [
    # an escape spelling part of the keyword
    ESC + "004cOAD CSV FROM 'x' AS l RETURN l",
    "LOAD " + ESC + "0043SV FROM 'x' AS l RETURN l",
    # an escape as the whitespace between the keywords
    "LOAD" + ESC + "0020CSV FROM 'x' AS l RETURN l",
    # an escaped newline ending a line comment
    "RETURN 1 AS x // hi " + ESC + "000a UNION LOAD CSV FROM 'x' AS l RETURN 2 AS x",
    # an escaped quote closing a string
    "RETURN 'a " + ESC + "0027 AS x UNION LOAD CSV FROM \"x\" AS l RETURN \"b\" AS x",
    # an escaped asterisk closing a block comment
    "RETURN 1 AS x /* " + ESC + "002a/ UNION LOAD CSV FROM 'x' AS l RETURN 2 AS x //*/",
    # repeated u, as Java accepts
    ESC + "u004cOAD CSV FROM 'x' AS l RETURN l",
    # escaped whitespace that Python's \s does not cover
    "LOAD" + ESC + "180eCSV FROM 'x' AS l RETURN l",
    "LOAD" + ESC + "00a0CSV FROM 'x' AS l RETURN l",
]

ALLOWED = [
    "MATCH (n) RETURN count(n)",
    "MATCH (n {name: 'load csv'}) RETURN n",
    'MATCH (n) WHERE n.name = "LOAD CSV FROM" RETURN n',
    "MATCH (n) RETURN n // load csv is blocked",
    "MATCH (n) /* LOAD CSV */ RETURN n",
    "MATCH (n:`LOAD CSV`) RETURN n",
    "MATCH (n) RETURN n.load, n.csv",
    "MATCH (n) WHERE n.id = 'it" + chr(92) + "'s LOAD CSV' RETURN n",
    "MATCH (payload)-[:csv_loader]->(m) RETURN m",
    "MATCH (n) RETURN n.upload csv_count",
    "MATCH (n) WHERE n.name = 'café' RETURN n",
]

ALLOWED_ESCAPED = [
    # an escape that has nothing to do with LOAD CSV
    "MATCH (n) WHERE n.name = 'caf" + ESC + "00e9' RETURN n",
    # the words stay inside the string, the escapes decode to letters and not to a quote
    "MATCH (n) WHERE n.name = '" + ESC + "004cOAD CSV' RETURN n",
]


@pytest.mark.parametrize("query", REJECTED + REJECTED_ESCAPED)
def test_load_csv_rejected(query):
    assert contains_load_csv(query)


@pytest.mark.parametrize("query", ALLOWED + ALLOWED_ESCAPED)
def test_other_queries_allowed(query):
    assert not contains_load_csv(query)


@pytest.mark.parametrize("query", REJECTED_ESCAPED + ALLOWED_ESCAPED)
def test_escape_cases_contain_escapes(query):
    # guards the test data itself: these cases are only meaningful if the escape is still an escape
    assert ESC in query
    assert len(ESC) == 2


def test_escaped_keyword_is_not_spelled_out():
    # LOAD CSV must be found by decoding, not because the words are already in the text
    for query in REJECTED_ESCAPED[:3]:
        assert "LOAD CSV" not in query.upper()


BLOCKED_PROCEDURES = [
    # LOAD CSV inside a string, where contains_load_csv does not look
    "CALL apoc.cypher.run(\"LOAD CSV FROM 'https://example.com' AS l RETURN l\", {}) YIELD value RETURN value",
    # the same fetch without LOAD CSV
    "CALL apoc.load.json('https://example.com') YIELD value RETURN value",
    "CALL apoc.import.csv([{fileName: 'x'}], [], {})",
    "CALL apoc.export.csv.all('x', {})",
    "CALL apoc.periodic.iterate('MATCH (n) RETURN n', 'RETURN 1', {})",
    "CALL apoc.do.when(true, 'RETURN 1', '', {}) YIELD value RETURN value",
    "CALL apoc.when(true, 'RETURN 1') YIELD value RETURN value",
    "CALL apoc.config.list()",
    # a function, there is no CALL
    "RETURN apoc.cypher.runFirstColumnSingle('RETURN 1', {})",
    "call APOC.Cypher.Run('RETURN 1', {})",
    # whitespace, comments and quoting inside the name
    "CALL apoc . cypher . run('RETURN 1', {})",
    "CALL apoc./* hi */cypher.run('RETURN 1', {})",
    "CALL apoc.\n// hi\ncypher.run('RETURN 1', {})",
    "CALL `apoc`.`cypher`.`run`('RETURN 1', {})",
    "CALL`apoc`.cypher.run('RETURN 1', {})",
    "CALL apoc.`load`.json('x')",
    # unicode escapes
    "CALL " + ESC + "0061poc.cypher.run('RETURN 1', {})",
    "CALL apoc" + ESC + "002ecypher.run('RETURN 1', {})",
    "RETURN 1 AS x // hi " + ESC + "000a UNION CALL apoc.load.json('x') YIELD value RETURN 2 AS x",
    # GDS is blocked entirely. The first of these ran the hidden LOAD CSV on Neo4j 5.26.1 with GDS 2.13.2.
    "CALL gds.graph.project.cypher('g', \"LOAD CSV FROM 'https://example.com' AS l RETURN 1 AS id\", "
    "'RETURN 1 AS source, 1 AS target LIMIT 0') YIELD nodeCount RETURN nodeCount",
    "CALL gds.graph.list()",
    "CALL gds.graph.list",
    "RETURN gds.version()",
    "MATCH (a)-->(b) RETURN gds.graph.project('g', a, b)",
    "CALL gds . graph . list()",
    "CALL `gds`.`graph`.`list`()",
    "CALL gds./* hi */graph.list()",
    "CALL " + ESC + "0067ds.graph.list()",
]

ALLOWED_PROCEDURES = [
    "MATCH (n) RETURN count(n)",
    "CALL apoc.version()",
    "RETURN apoc.version()",
    "MATCH (n) WITH collect(n) AS nodes CALL apoc.algo.cover(nodes) YIELD rel RETURN rel",
    "RETURN apoc.map.fromLists(['a'], [1])",
    "RETURN apoc.coll.subtract([1, 2], [1])",
    "CALL apoc.warmup.run(True, True, True)",
    "MATCH (n {name: 'apoc.cypher.run'}) RETURN n",
    "MATCH (n) RETURN n // apoc.load.json is blocked",
    "MATCH (n) /* apoc.cypher.run */ RETURN n",
    "MATCH (n) RETURN n.load, n.cypher",
    # names that only start with a blocked namespace
    "RETURN apoc.loadable.thing()",
    "RETURN myapoc.load.thing()",
    # gds only as part of another name, as a property, or in a string
    "MATCH (n) RETURN n.gds",
    "RETURN gdsx.thing()",
    "RETURN mygds.thing()",
    "MATCH (n {name: 'gds.graph.list'}) RETURN n",
]


@pytest.mark.parametrize("query", BLOCKED_PROCEDURES)
def test_blocked_procedures_rejected(query):
    assert contains_blocked_procedure(query)


@pytest.mark.parametrize("query", ALLOWED_PROCEDURES + ALLOWED + ALLOWED_ESCAPED)
def test_other_procedures_allowed(query):
    assert not contains_blocked_procedure(query)


@pytest.mark.parametrize("name", ["biolink:treats", "biolink:ChemicalEntity", "biolink:has_part"])
def test_safe_names(name):
    assert is_safe_name(name)


@pytest.mark.parametrize("name", ["biolink:x`]-(m) RETURN 1 //", "biolink:x`", "biolink:x y", "biolink:x\n",
                                  "biolink:x" + ESC + "0060", ""])
def test_unsafe_names(name):
    assert not is_safe_name(name)
