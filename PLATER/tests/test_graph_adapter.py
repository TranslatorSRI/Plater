from PLATER.services.util.graph_backends.base import GraphInterface
from PLATER.services.util.graph_backends.neo4j_adapter import Neo4jBackend, convert_http_response_to_dict
from PLATER.services.util.graph_backends.memgraph_adapter import MemgraphBackend
from pytest_httpx import HTTPXMock
import pytest

# TODO - implement these tests for Bolt

"""
@pytest.mark.asyncio
async def test_neo4j_http_driver_ping_success(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=200)
    driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
    await driver.connect_to_neo4j()


@pytest.mark.asyncio
async def test_neo4j_http_driver_ping_fail(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=500)
    try:
        driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
        await driver.connect_to_neo4j()
        assert False
    except RuntimeError:
        assert True


@pytest.mark.asyncio
async def test_neo4j_http_driver_run_cypher(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=200)
    driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
    await driver.connect_to_neo4j()

    test_response = {"some": "response"}
    query = "some test cypher"
    httpx_mock.add_response(url=driver._full_transaction_path, method='POST', json=test_response,
                            match_content=json.dumps({"statements": [{"statement": f"{query}"}]}).encode('utf-8'))
    response = await driver.run(query)
    assert response == test_response
    # test sync runner
    httpx_mock.add_response(url=driver._full_transaction_path, method='POST', json=test_response,
                            match_content=json.dumps({"statements": [{"statement": f"{query}"}]}).encode('utf-8'))
    response = driver.run_sync(query)
    assert response == test_response


@pytest.mark.asyncio
@pytest.mark.httpx_mock(assert_all_requests_were_expected=False)
async def test_neo4j_http_driver_run_cypher_fail(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
    await driver.connect_to_neo4j()
    test_response = {"errors": "some_error"}
    query = "some test cypher"

    httpx_mock.add_response(url=driver._full_transaction_path, method='POST', json=test_response,
                            match_content=json.dumps({"statements": [{"statement": f"{query}"}]}).encode('utf-8'),
                            status_code=500)
    try:
        response = await driver.run(query)
    except:
        assert True

    httpx_mock.add_response(url=driver._full_transaction_path, method='POST', json=test_response,
                            match_content=json.dumps({"statements": [{"statement": f"{query}"}]}).encode('utf-8'),
                            status_code=500)
    response = await driver.run(query, return_errors=True)
    assert response == test_response
    # test sync runner
    try:
        response = driver.run_sync(query)
    except:
        assert True

@pytest.mark.asyncio
async def test_neo4j_http_driver_apoc(httpx_mock: HTTPXMock):
    query = 'call apoc.help("meta")'
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=200,
                            match_content=json.dumps({
                                "statements": [
                                    {
                                        "statement": f"{query}"
                                    }
                                ]
                            }).encode('utf-8'), json={}
                            )
    driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
    await driver.connect_to_neo4j()
    assert driver.check_apoc_support() is True

    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=500,
                            match_content=json.dumps({
                                "statements": [
                                    {
                                        "statement": f"{query}"
                                    }
                                ]
                            }).encode('utf-8'), json={"errors": "apoc not supported"})
    driver = Neo4jHTTPDriver(host='localhost', port='7474', auth=('neo4j', 'somepass'))
    await driver.connect_to_neo4j()
    assert driver.check_apoc_support() is False
    
@pytest.mark.asyncio
async def test_graph_interface_get_schema(httpx_mock: HTTPXMock):
    query_schema = "MATCH (a)-[x]->(b) RETURN DISTINCT labels(a) as source_labels, type(x) as predicate, labels(b) as target_labels"
                
    httpx_mock.add_response(url="http://localhost:7474/", method="GET", status_code=200)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=200)

    gi = GraphInterface('localhost', '7474', auth=('neo4j', ''), protocol='bolt')
    await gi.connect_to_neo4j()
    with open(os.path.join(os.path.dirname(__file__), 'data', 'schema_cypher_response.json'))as f:
        get_schema_response_json = json.load(f)
    httpx_mock.add_response(url="http://localhost:7474/db/neo4j/tx/commit", method="POST", status_code=200,
                            match_content=json.dumps({
                                "statements": [
                                    {
                                        "statement": f"{query_schema}"
                                    }
                                ]
                            }).encode('utf-8'), json=get_schema_response_json)

    # lets pretend we already have summary
    # gi.instance.summary = True
    schema = gi.get_schema()
    expected = defaultdict(lambda: defaultdict(set))
    expected['biolink:Disease']['biolink:Disease'] = {'biolink:has_phenotype'}
    expected['biolink:PhenotypicFeature']['biolink:Disease'] = set()
    expected['biolink:Disease']['biolink:PhenotypicFeature'] = {'biolink:has_phenotype'}

    assert schema == expected
    GraphInterface.instance = None  
    
"""

@pytest.mark.asyncio
async def test_driver_convert_to_dict():
    sample_resp = {
          "results": [
            {
              "columns": [
                "count(n)"
              ],
              "data": [
                {
                  "row": [
                    82513
                  ],
                  "meta": []
                }
              ]
            }
          ],
          "errors": []
    }
    expected = [{"count(n)": 82513}]
    assert convert_http_response_to_dict(sample_resp) == expected


@pytest.mark.asyncio
async def test_graph_interface_biolink_leaves(httpx_mock: HTTPXMock):
    graph_backend = Neo4jBackend(host='localhost', port='7474', auth=('neo4j', ''))
    gi = GraphInterface(graph_backend)
    set_1 = frozenset([
      "biolink:SmallMolecule",
      "biolink:MolecularEntity",
      "biolink:ChemicalEntity",
      "biolink:PhysicalEssence",
      "biolink:NamedThing",
      "biolink:Entity",
      "biolink:PhysicalEssenceOrOccurrent"]
    )
    assert gi.find_biolink_leaves(set_1) == set(["biolink:SmallMolecule"])
    include_mixins = frozenset(["biolink:SmallMolecule",
                                "biolink:MolecularEntity",
                                "biolink:ChemicalOrDrugOrTreatment"])
    assert gi.find_biolink_leaves(include_mixins) == set(["biolink:SmallMolecule"])
    GraphInterface.instance = None

@pytest.mark.asyncio
async def test_graph_interface_predicate_inverse(httpx_mock: HTTPXMock):
    graph_backend = Neo4jBackend(host='localhost', port='7474', auth=('neo4j', ''))
    gi = GraphInterface(graph_backend)
    non_exist_predicate = "biolink:some_predicate"
    assert gi.invert_predicate(non_exist_predicate) is None
    symmetric_predicate = "biolink:related_to"
    assert gi.invert_predicate(symmetric_predicate) == symmetric_predicate
    predicate_with_inverse = "biolink:part_of"
    assert gi.invert_predicate(predicate_with_inverse) == "biolink:has_part"
    predicate_no_inverse_and_not_symmetric = "biolink:has_part"
    assert gi.invert_predicate(predicate_no_inverse_and_not_symmetric) is None
    GraphInterface.instance = None

def test_memgraph_backend_capabilities():
    backend = MemgraphBackend(host="localhost", port="7687")
    assert backend.supports_element_id is False
    assert backend.supports_apoc() is False


class RecordingBackend:
    """A backend that records the query text and parameters it is given instead of running them."""
    supports_element_id = True

    def __init__(self, response):
        self.response = response
        self.calls = []

    async def run(self, query, query_parameters=None, **kwargs):
        self.calls.append((query, query_parameters))
        return self.response


# ids as a caller could send them in a TRAPI message, written to break out of a quoted string in a query
HOSTILE_IDS = ["x'] RETURN 1 //", 'x"] RETURN 1 //', "x" + chr(92) + "u0027] RETURN 1 //", "x`"]


@pytest.mark.asyncio
async def test_apoc_cover_ids_are_parameters():
    from PLATER.services.util.graph_backends.base import GraphInterface
    backend = RecordingBackend(response=[{'apoc_cover_edges': []}])
    graph_interface = GraphInterface._GraphInterface(backend)
    await graph_interface.run_apoc_cover(HOSTILE_IDS)
    query, parameters = backend.calls[0]
    assert parameters == {'ids': HOSTILE_IDS}
    assert '$ids' in query
    assert 'RETURN 1' not in query


@pytest.mark.asyncio
async def test_get_nodes_inputs_are_parameters():
    from PLATER.services.util.graph_backends.base import GraphInterface
    backend = RecordingBackend(response=[{'result': {}}])
    graph_interface = GraphInterface._GraphInterface(backend)
    attribute_types = {"x'}] RETURN 1 //": "biolink:Attribute"}
    await graph_interface.get_nodes(HOSTILE_IDS, ["x'] RETURN 1 //"], attribute_types, convert_to_dict=True)
    query, parameters = backend.calls[0]
    assert parameters == {'node_ids': HOSTILE_IDS,
                          'core_attributes': ["x'] RETURN 1 //"],
                          'attr_types': attribute_types}
    assert 'RETURN 1' not in query


@pytest.mark.asyncio
async def test_mini_schema_ids_are_parameters():
    from PLATER.services.util.graph_backends.base import GraphInterface
    backend = RecordingBackend(response=[])
    graph_interface = GraphInterface._GraphInterface(backend)
    await graph_interface.get_mini_schema('x"}) RETURN 1 //', None)
    query, parameters = backend.calls[0]
    assert parameters == {'source_id': 'x"}) RETURN 1 //'}
    assert 'RETURN 1' not in query
