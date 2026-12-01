import asyncio
from httpx import AsyncClient, ASGITransport
import pytest
import json
from functools import reduce
from PLATER.services.util.graph_backends.base import GraphInterface
from PLATER.services.util.metadata import GraphMetadata
import os

from PLATER.services.app_trapi import APP, get_graph_interface, get_graph_metadata


class MockGraphInterface(GraphInterface):
    def __init__(self, *args, **kwargs):
        pass

    def get_schema(self):
        graph_schema_file_path = os.path.join(os.path.dirname(__file__), 'data', 'graph_schema.json')
        with open(graph_schema_file_path) as j_file:
            return json.load(j_file)

    async def get_mini_schema(self, source_id, target_id):
        #this function is only used by simple_spec endpoint
        # we could assert that its being called appropriately
        if source_id:
            assert source_id == 'SOME:CURIE'
        if target_id:
            assert target_id == 'SOME:CURIE'

        schema = self.get_schema()
        # flatten the schema, to mimic
        # MATCH (a)-[e]->(b) return labels(a) as source_label, type(e) as predicate, labels(b) as target_label
        flat_schema = []
        for source_type in schema:
            for target_type in schema[source_type]:
                for edge_type in schema[source_type][target_type]:
                    flat_schema.append({
                        'source_label': [source_type],
                        'predicate': edge_type,
                        'target_label': [target_type]})
        return flat_schema

    async def get_node(self, curie):
        # TODO node_list.json is no longer a valid representation of what this function returns
        # that's not exactly what these tests test anyway but we might want to fix it for future tests
        node_list_file_path = os.path.join(os.path.dirname(__file__), 'data', 'node_list.json')
        with open(node_list_file_path) as j_file:
            return json.load(j_file)

    async def get_single_hops(self,
                              curie: str,
                              category: str = None,
                              predicate: str = None,
                              limit: int = None,
                              offset: int = None):
        # TODO single_hop_triplets.json is no longer a valid representation of what this function returns
        # that's not exactly what these tests test anyway but we might want to fix it for future tests
        single_hop_triplets_file_path = os.path.join(os.path.dirname(__file__), 'data', 'single_hop_triplets.json')
        with open(single_hop_triplets_file_path) as j_file:
            return json.load(j_file)

    async def run_cypher(self, cypher, return_errors=False):

        return {
            'results': [],
            "errors": []
        }


def _graph_interface():
    return MockGraphInterface('host', 'port', ('neo4j', 'pass'))


@pytest.fixture()
def graph_interface():
    return _graph_interface()


class MockGraphMetadata(GraphMetadata):
    def __init__(self, *args, **kwargs):
        pass

    # TODO this isn't super useful for testing full_simple_spec processing, it skips the interesting part,
    #  it'd be better to generate it from a fake meta_kg
    def get_full_simple_spec(self):
        full_simple_spec_file = os.path.join(os.path.dirname(__file__), 'data', 'full_simple_spec.json')
        with open(full_simple_spec_file) as s_file:
            full_simple_spec = json.load(s_file)
        return full_simple_spec


def _graph_metadata():
    return MockGraphMetadata()


@pytest.fixture()
def graph_metadata():
    return _graph_metadata()


APP.dependency_overrides[get_graph_interface] = _graph_interface
APP.dependency_overrides[get_graph_metadata] = _graph_metadata


@pytest.mark.asyncio
async def test_node_response(graph_interface):
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        response = await ac.get("/node/curie")
    assert response.status_code == 200
    graph_response = await graph_interface.get_node('curie')
    assert response.json() == graph_response


@pytest.mark.asyncio
async def test_one_hop_response(graph_interface):
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        response = await ac.get("/edges/CHEBI:11492")
    assert response.status_code == 200
    graph_response = await graph_interface.get_single_hops('CHEBI:11492')
    assert response.json() == graph_response


@pytest.mark.asyncio
async def test_cypher_response(graph_interface):
    query = 'MATCH (n) return n limit 1'
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        response = await ac.post("/cypher", json={
            "query": query
        })
    assert response.status_code == 200
    graph_resp = await graph_interface.run_cypher(query)
    assert response.json() == graph_resp


# @pytest.mark.asyncio
# async def test_graph_schema_response(graph_interface):
#     async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
#         response = await ac.get("/graph/schema")
#     assert response.status_code == 200
#     assert response.json() == graph_interface.get_schema()

"""
@pytest.mark.asyncio
async def test_simple_one_hop_spec_response(graph_interface):
    # with out parameters it should return all the questions based on that
    # send source parameter, target parameter
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        response = await ac.get("/simple_spec")
        assert response.status_code == 200
        specs = response.json()
        schema = graph_interface.get_schema()
        source_types = set(schema.keys())
        target_types = set(reduce(lambda acc, source: acc + list(schema[source].keys()), schema, []))
        spec_len = 0
        for source in schema:
            for target in schema[source]:
                spec_len += len(schema[source][target])
        assert len(specs) == spec_len

        for item in specs:
            assert item['source_type'] in source_types
            assert item['target_type'] in target_types
            
        # test source param
        response = await ac.get("/simple_spec?source=SOME:CURIE")
        assert response.status_code == 200
        response = await ac.get("/simple_spec?source=SOME:CURIE")
        assert response.status_code == 200
"""


@pytest.mark.asyncio
async def test_simple_one_hop_spec_response(graph_interface, graph_metadata):

    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        # test source param
        response = await ac.get("/simple_spec?source=SOME:CURIE")
        assert response.status_code == 200
        # test two params
        response = await ac.get("/simple_spec?source=SOME:CURIE&target=SOME:CURIE")
        assert response.status_code == 200
        # test empty params
        response = await ac.get("/simple_spec")
        assert response.status_code == 200
        specs = response.json()
        assert len(specs) == 3
        for item in specs:
            assert item['source_type']
            assert item['target_type']



@pytest.mark.asyncio
async def test_cypher_load_csv_rejected(monkeypatch):
    queries_sent_to_graph = []

    async def record_query(self, cypher, return_errors=False):
        queries_sent_to_graph.append(cypher)
        return {'results': [], 'errors': []}

    monkeypatch.setattr(MockGraphInterface, 'run_cypher', record_query)
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        rejected = await ac.post("/cypher", json={"query": "LOAD CSV FROM 'https://example.com' AS l RETURN l"})
        # a literal backslash-u escape for the L, built with chr() so it can't be decoded before it reaches the app
        escaped_query = chr(92) + "u004cOAD CSV FROM 'https://example.com' AS l RETURN l"
        assert "LOAD" not in escaped_query
        escaped = await ac.post("/cypher", json={"query": escaped_query})
        allowed = await ac.post("/cypher", json={"query": "MATCH (n {name: 'load csv'}) RETURN n"})
    for response in (rejected, escaped):
        assert response.status_code == 400
        assert response.json() == {"errors": [{"code": "Plater.ClientError.LoadCsvNotAllowed",
                                               "message": "LOAD CSV is not permitted on this endpoint."}]}
    assert allowed.status_code == 200
    # only the allowed query reached the graph
    assert queries_sent_to_graph == ["MATCH (n {name: 'load csv'}) RETURN n"]


@pytest.mark.asyncio
async def test_cypher_blocked_procedure_rejected(monkeypatch):
    queries_sent_to_graph = []

    async def record_query(self, cypher, return_errors=False):
        queries_sent_to_graph.append(cypher)
        return {'results': [], 'errors': []}

    monkeypatch.setattr(MockGraphInterface, 'run_cypher', record_query)
    hidden_load_csv = "CALL apoc.cypher.run(\"LOAD CSV FROM 'https://example.com' AS l RETURN l\", {})"
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        hidden = await ac.post("/cypher", json={"query": hidden_load_csv})
        load_json = await ac.post("/cypher", json={"query": "CALL apoc.load.json('https://example.com')"})
        allowed = await ac.post("/cypher", json={"query": "RETURN apoc.version()"})
    for response in (hidden, load_json):
        assert response.status_code == 400
        assert response.json()["errors"][0]["code"] == "Plater.ClientError.ProcedureNotAllowed"
    assert allowed.status_code == 200
    # only the allowed query reached the graph
    assert queries_sent_to_graph == ["RETURN apoc.version()"]


@pytest.mark.asyncio
async def test_one_hop_rejects_unsafe_filters():
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        for param in ("predicate", "category"):
            response = await ac.get("/edges/CHEBI:11492", params={param: "x`]-(m) RETURN 1 //"})
            assert response.status_code == 422


@pytest.mark.asyncio
async def test_annotate_nodes_workflow_not_supported():
    trapi_request = {"message": {"query_graph": {"nodes": {"n0": {"ids": ["CHEBI:11492"]}}, "edges": {}}},
                     "workflow": [{"id": "annotate_nodes"}]}
    async with AsyncClient(transport=ASGITransport(app=APP), base_url="http://test") as ac:
        response = await ac.post("/query", json=trapi_request)
        # still refused when it is combined with a supported operation
        trapi_request["workflow"].insert(0, {"id": "lookup"})
        combined_response = await ac.post("/query", json=trapi_request)
    for r in (response, combined_response):
        assert r.status_code == 400
        assert "annotate_nodes" in r.json()["message"]
        assert "no longer supported" in r.json()["message"]
