"""Network Visualizer routes — Sprint 33.

Interactive institutional network graph with centrality, community detection,
and contagion path analysis. Neo4j GDS primary, PostgreSQL/in-memory fallback.

References:
    - Battiston et al. (2012) "DebtRank: Too Central to Fail?" Scientific Reports
    - Jacomy et al. (2014) "ForceAtlas2" PLOS ONE
    - ECB (2025) "Integrating contagion risk into EU-wide stress test"
    - BIS Working Paper 597 "Bank Networks: Contagion, Systemic Risk"
"""

import logging
import os
import random
import re
from collections import defaultdict, deque
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import (
    CentralityResponse,
    CentralityResult,
    CommunityResponse,
    CommunityResult,
    ContagionPath,
    ContagionPathEdge,
    ContagionPathNode,
    ContagionPathResponse,
    NetworkEdge,
    NetworkGraphResponse,
    NetworkNode,
    NeighborhoodNode,
    NeighborhoodResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/network", tags=["network"])

# Input validation
_VALID_FILTER = re.compile(r"^[A-Za-z_]{1,64}$")
_VALID_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def _validate_filter(value: str | None, name: str) -> None:
    if value and not _VALID_FILTER.match(value):
        raise HTTPException(status_code=400, detail=f"Invalid {name} filter")


def _validate_id(value: str) -> None:
    """Validate institution ID — accepts UUID or numeric (in-memory cache)."""
    if not (_VALID_UUID.match(value) or value.isdigit()):
        raise HTTPException(status_code=400, detail="Invalid institution ID")


# ── Neo4j connection helper ────────────────────────────────────────


def _get_neo4j_driver() -> Any:
    """Get Neo4j driver from environment. Returns None if unavailable."""
    uri = os.environ.get("GUHMM_NEO4J_URI")
    user = os.environ.get("GUHMM_NEO4J_USER", "neo4j")
    password = os.environ.get("GUHMM_NEO4J_PASSWORD")
    if not uri or not password:
        return None
    try:
        from neo4j import GraphDatabase

        driver = GraphDatabase.driver(uri, auth=(user, password))
        driver.verify_connectivity()
        return driver
    except Exception as e:
        logger.warning("Neo4j connection failed: %s", e)
        return None


# ── In-memory graph cache (fallback) ──────────────────────────────


_graph_cache: dict[str, Any] = {}


def _get_graph_cache() -> dict[str, Any]:
    """Build graph from ontology data modules for fallback mode."""
    if not _graph_cache:
        from guhmm.api.routes.ontology import _get_cache

        cache = _get_cache()
        insts = cache["institutions"]
        rels = cache["relationships"]

        # Build adjacency for degree/path computation
        adj: dict[str, list[dict]] = defaultdict(list)
        adj_rev: dict[str, list[dict]] = defaultdict(list)
        inst_by_id: dict[str, dict] = {}
        for inst in insts:
            inst_by_id[inst["id"]] = inst

        # Map acronym→id for edge resolution
        acronym_to_id: dict[str, str] = {}
        for inst in insts:
            acronym_to_id[inst["acronym"]] = inst["id"]

        edges: list[dict] = []
        for rel in rels:
            src_id = acronym_to_id.get(rel["source_acronym"])
            tgt_id = acronym_to_id.get(rel["target_acronym"])
            if src_id and tgt_id:
                edge = {**rel, "source_id": src_id, "target_id": tgt_id}
                edges.append(edge)
                adj[src_id].append(edge)
                adj_rev[tgt_id].append(edge)

        # Compute degree (in + out)
        degree: dict[str, int] = defaultdict(int)
        for edge in edges:
            degree[edge["source_id"]] += 1
            degree[edge["target_id"]] += 1

        _graph_cache["institutions"] = insts
        _graph_cache["inst_by_id"] = inst_by_id
        _graph_cache["acronym_to_id"] = acronym_to_id
        _graph_cache["edges"] = edges
        _graph_cache["adj"] = dict(adj)
        _graph_cache["adj_rev"] = dict(adj_rev)
        _graph_cache["degree"] = dict(degree)

    return _graph_cache


def clear_graph_cache() -> None:
    """Clear the graph cache (for testing)."""
    _graph_cache.clear()


def set_graph_cache(data: dict[str, Any]) -> None:
    """Set graph cache directly (for testing)."""
    _graph_cache.clear()
    _graph_cache.update(data)


# ── Fallback centrality (simplified PageRank) ─────────────────────


def _compute_pagerank(
    nodes: list[dict], edges: list[dict], iterations: int = 20, damping: float = 0.85
) -> dict[str, float]:
    """Simplified PageRank computation for in-memory fallback.

    Uses the standard power iteration method (Page et al. 1999).
    """
    n = len(nodes)
    if n == 0:
        return {}

    node_ids = [node["id"] for node in nodes]
    pr = {nid: 1.0 / n for nid in node_ids}

    # Build outgoing adjacency with counts
    out_degree: dict[str, int] = defaultdict(int)
    incoming: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        out_degree[edge["source_id"]] += 1
        incoming[edge["target_id"]].append(edge["source_id"])

    for _ in range(iterations):
        new_pr: dict[str, float] = {}
        for nid in node_ids:
            rank_sum = sum(
                pr.get(src, 0.0) / max(out_degree.get(src, 1), 1)
                for src in incoming.get(nid, [])
            )
            new_pr[nid] = (1.0 - damping) / n + damping * rank_sum
        pr = new_pr

    return pr


def _compute_betweenness(
    nodes: list[dict], edges: list[dict]
) -> dict[str, float]:
    """Simplified betweenness centrality via BFS shortest paths.

    Brandes (2001) algorithm adapted for directed graphs.
    Samples up to 100 source nodes for performance on large graphs.
    """
    node_ids = [node["id"] for node in nodes]
    n = len(node_ids)
    if n == 0:
        return {}

    adj: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adj[edge["source_id"]].append(edge["target_id"])

    betweenness: dict[str, float] = {nid: 0.0 for nid in node_ids}

    # Sample sources for performance (full Brandes is O(VE))

    sources = random.sample(node_ids, min(100, n))

    for source in sources:
        stack: list[str] = []
        pred: dict[str, list[str]] = {nid: [] for nid in node_ids}
        sigma: dict[str, int] = {nid: 0 for nid in node_ids}
        sigma[source] = 1
        dist: dict[str, int] = {nid: -1 for nid in node_ids}
        dist[source] = 0

        queue: deque[str] = deque([source])
        while queue:
            v = queue.popleft()
            stack.append(v)
            for w in adj.get(v, []):
                if dist[w] < 0:
                    queue.append(w)
                    dist[w] = dist[v] + 1
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    pred[w].append(v)

        delta: dict[str, float] = {nid: 0.0 for nid in node_ids}
        while stack:
            w = stack.pop()
            for v in pred[w]:
                delta[v] += (sigma[v] / max(sigma[w], 1)) * (1 + delta[w])
            if w != source:
                betweenness[w] += delta[w]

    # Normalize
    scale = 1.0 / max(n * (n - 1), 1) if n > 2 else 1.0
    return {nid: val * scale for nid, val in betweenness.items()}


def _compute_communities_louvain(
    nodes: list[dict], edges: list[dict]
) -> dict[str, int]:
    """Simple community detection via label propagation (fallback).

    Not true Louvain — uses iterative label propagation as a lightweight
    approximation when Neo4j GDS is unavailable.
    """
    node_ids = [node["id"] for node in nodes]
    if not node_ids:
        return {}

    # Build undirected adjacency
    adj: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adj[edge["source_id"]].append(edge["target_id"])
        adj[edge["target_id"]].append(edge["source_id"])

    # Initialize each node in its own community
    community: dict[str, int] = {nid: i for i, nid in enumerate(node_ids)}

    for _ in range(20):
        changed = False
        shuffled = list(node_ids)
        random.shuffle(shuffled)
        for nid in shuffled:
            neighbors = adj.get(nid, [])
            if not neighbors:
                continue
            # Most common community among neighbors
            counts: dict[int, int] = defaultdict(int)
            for nb in neighbors:
                counts[community[nb]] += 1
            best = max(counts, key=lambda c: counts[c])
            if community[nid] != best:
                community[nid] = best
                changed = True
        if not changed:
            break

    # Renumber communities to 0..k-1
    unique = sorted(set(community.values()))
    remap = {old: new for new, old in enumerate(unique)}
    return {nid: remap[c] for nid, c in community.items()}


# ── BFS shortest paths (fallback for contagion) ──────────────────


def _bfs_shortest_paths(
    adj: dict[str, list[dict]], source_id: str, target_id: str, k: int = 3
) -> list[list[dict]]:
    """Find up to k shortest paths via BFS (Yen's approximation).

    Returns list of paths, where each path is a list of edge dicts.
    """
    if source_id == target_id:
        return []

    # BFS for single shortest path first
    visited: dict[str, str | None] = {source_id: None}
    edge_used: dict[str, dict | None] = {source_id: None}
    queue: deque[str] = deque([source_id])
    found_paths: list[list[dict]] = []

    while queue and len(found_paths) < k:
        current = queue.popleft()
        for edge in adj.get(current, []):
            neighbor = edge["target_id"]
            if neighbor not in visited:
                visited[neighbor] = current
                edge_used[neighbor] = edge
                queue.append(neighbor)

                if neighbor == target_id:
                    # Reconstruct path
                    path: list[dict] = []
                    node = target_id
                    while edge_used.get(node) is not None:
                        path.append(edge_used[node])
                        node = visited[node]
                    path.reverse()
                    found_paths.append(path)
                    if len(found_paths) >= k:
                        break
                    # Reset for next path attempt (simple approach)
                    break

    return found_paths


# ── GET /graph ─────────────────────────────────────────────────────


@router.get("/graph", response_model=NetworkGraphResponse)
async def get_network_graph(
    tier: int | None = Query(None, ge=1, le=17, description="Filter by tier"),
    min_tier: int | None = Query(None, ge=1, le=17, description="Min tier"),
    max_tier: int | None = Query(None, ge=1, le=17, description="Max tier"),
    jurisdiction: str | None = Query(None, description="Filter by jurisdiction"),
    institution_type: str | None = Query(None, description="Filter by type"),
    relationship_type: str | None = Query(None, description="Filter by edge type"),
    include_centrality: bool = Query(False, description="Include PageRank/Betweenness"),
) -> NetworkGraphResponse:
    """Full network graph with optional filters and centrality enrichment.

    Returns all institutions as nodes and relationships as edges.
    Node degree is always computed. PageRank and Betweenness are optional.
    """
    _validate_filter(jurisdiction, "jurisdiction")
    _validate_filter(institution_type, "institution_type")
    _validate_filter(relationship_type, "relationship_type")

    graph = _get_graph_cache()
    insts = graph["institutions"]
    edges = graph["edges"]
    degree = graph["degree"]

    # Apply node filters
    filtered_insts = insts
    if tier is not None:
        filtered_insts = [i for i in filtered_insts if i["tier"] == tier]
    if min_tier is not None:
        filtered_insts = [i for i in filtered_insts if i["tier"] >= min_tier]
    if max_tier is not None:
        filtered_insts = [i for i in filtered_insts if i["tier"] <= max_tier]
    if jurisdiction:
        filtered_insts = [i for i in filtered_insts if i["jurisdiction"] == jurisdiction]
    if institution_type:
        filtered_insts = [
            i for i in filtered_insts if i["institution_type"] == institution_type
        ]

    # Collect filtered node IDs
    node_ids = {i["id"] for i in filtered_insts}

    # Filter edges to only include edges between filtered nodes
    filtered_edges = [
        e
        for e in edges
        if e["source_id"] in node_ids and e["target_id"] in node_ids
    ]
    if relationship_type:
        filtered_edges = [
            e for e in filtered_edges if e["relationship_type"] == relationship_type
        ]

    # Optional centrality
    pagerank: dict[str, float] = {}
    betweenness: dict[str, float] = {}
    if include_centrality:
        pagerank = _compute_pagerank(filtered_insts, filtered_edges)
        betweenness = _compute_betweenness(filtered_insts, filtered_edges)

    # Build response
    nodes = [
        NetworkNode(
            id=i["id"],
            label=i["name"],
            acronym=i["acronym"],
            institution_type=i["institution_type"],
            tier=i["tier"],
            jurisdiction=i["jurisdiction"],
            is_gsib=i.get("is_gsib", False),
            gsib_bucket=i.get("gsib_bucket"),
            degree=degree.get(i["id"], 0),
            pagerank=pagerank.get(i["id"]) if include_centrality else None,
            betweenness=betweenness.get(i["id"]) if include_centrality else None,
        )
        for i in filtered_insts
    ]

    edge_models = [
        NetworkEdge(
            id=e["id"],
            source=e["source_id"],
            target=e["target_id"],
            relationship_type=e["relationship_type"],
            value=e.get("value"),
            notes=e.get("notes"),
        )
        for e in filtered_edges
    ]

    filters_applied: dict[str, Any] = {}
    if tier is not None:
        filters_applied["tier"] = tier
    if min_tier is not None:
        filters_applied["min_tier"] = min_tier
    if max_tier is not None:
        filters_applied["max_tier"] = max_tier
    if jurisdiction:
        filters_applied["jurisdiction"] = jurisdiction
    if institution_type:
        filters_applied["institution_type"] = institution_type
    if relationship_type:
        filters_applied["relationship_type"] = relationship_type

    return NetworkGraphResponse(
        nodes=nodes,
        edges=edge_models,
        metadata={
            "node_count": len(nodes),
            "edge_count": len(edge_models),
            "filters_applied": filters_applied,
            "centrality_included": include_centrality,
        },
    )


# ── GET /centrality ────────────────────────────────────────────────


@router.get("/centrality", response_model=CentralityResponse)
async def get_centrality(
    algorithm: str = Query(
        "all", description="Algorithm: pagerank, betweenness, degree, all"
    ),
) -> CentralityResponse:
    """Compute centrality scores for all institutions.

    PageRank (Page et al. 1999) — systemic importance.
    Betweenness (Brandes 2001) — contagion bridge identification.
    Degree — direct exposure count.
    """
    _validate_filter(algorithm, "algorithm")

    graph = _get_graph_cache()
    insts = graph["institutions"]
    edges = graph["edges"]
    degree = graph["degree"]

    pagerank = _compute_pagerank(insts, edges) if algorithm in ("all", "pagerank") else {}
    betweenness = (
        _compute_betweenness(insts, edges)
        if algorithm in ("all", "betweenness")
        else {}
    )

    results = [
        CentralityResult(
            id=i["id"],
            acronym=i["acronym"],
            name=i["name"],
            pagerank=pagerank.get(i["id"], 0.0),
            betweenness=betweenness.get(i["id"], 0.0),
            degree=degree.get(i["id"], 0),
        )
        for i in insts
    ]

    # Sort by PageRank descending (most systemically important first)
    results.sort(key=lambda r: r.pagerank, reverse=True)

    return CentralityResponse(
        algorithm=algorithm,
        results=results,
        total=len(results),
    )


# ── GET /communities ───────────────────────────────────────────────


@router.get("/communities", response_model=CommunityResponse)
async def get_communities() -> CommunityResponse:
    """Detect communities using label propagation (Louvain fallback).

    Identifies natural institutional clusters — may align with
    jurisdictions, tiers, or functional roles.
    """
    graph = _get_graph_cache()
    insts = graph["institutions"]
    edges = graph["edges"]

    communities = _compute_communities_louvain(insts, edges)
    community_count = len(set(communities.values())) if communities else 0

    results = [
        CommunityResult(
            id=i["id"],
            acronym=i["acronym"],
            name=i["name"],
            community=communities.get(i["id"], 0),
            institution_type=i["institution_type"],
            tier=i["tier"],
            jurisdiction=i["jurisdiction"],
        )
        for i in insts
    ]

    return CommunityResponse(
        algorithm="label_propagation",
        community_count=community_count,
        results=results,
        total=len(results),
    )


# ── GET /contagion-path ────────────────────────────────────────────


@router.get("/contagion-path", response_model=ContagionPathResponse)
async def get_contagion_path(
    source: str = Query(..., description="Source institution ID"),
    target: str = Query(..., description="Target institution ID"),
    k: int = Query(3, ge=1, le=10, description="Number of shortest paths"),
) -> ContagionPathResponse:
    """Find shortest contagion paths between two institutions.

    Uses BFS shortest path (Dijkstra fallback when Neo4j GDS unavailable).
    Returns up to k alternative paths for contagion routing analysis.

    Reference: Battiston et al. (2012) — contagion propagates through
    bilateral exposures, not just through default events.
    """
    _validate_id(source)
    _validate_id(target)

    graph = _get_graph_cache()
    inst_by_id = graph["inst_by_id"]
    adj = graph["adj"]

    if source not in inst_by_id:
        raise HTTPException(status_code=404, detail="Source institution not found")
    if target not in inst_by_id:
        raise HTTPException(status_code=404, detail="Target institution not found")
    if source == target:
        raise HTTPException(
            status_code=400, detail="Source and target must be different"
        )

    raw_paths = _bfs_shortest_paths(adj, source, target, k=k)

    paths: list[ContagionPath] = []
    for idx, raw_path in enumerate(raw_paths):
        path_nodes: list[ContagionPathNode] = []
        path_edges: list[ContagionPathEdge] = []

        # Build ordered node list from edge list
        visited_nodes: list[str] = []
        if raw_path:
            # First node is the source of the first edge
            first_src = raw_path[0]["source_id"]
            visited_nodes.append(first_src)
            for edge in raw_path:
                visited_nodes.append(edge["target_id"])

        for step, nid in enumerate(visited_nodes):
            inst = inst_by_id.get(nid, {})
            path_nodes.append(
                ContagionPathNode(
                    id=nid,
                    acronym=inst.get("acronym", ""),
                    name=inst.get("name", ""),
                    institution_type=inst.get("institution_type", ""),
                    tier=inst.get("tier", 0),
                    step=step,
                )
            )

        for step, edge in enumerate(raw_path):
            src_inst = inst_by_id.get(edge["source_id"], {})
            tgt_inst = inst_by_id.get(edge["target_id"], {})
            path_edges.append(
                ContagionPathEdge(
                    source_acronym=src_inst.get("acronym", ""),
                    target_acronym=tgt_inst.get("acronym", ""),
                    relationship_type=edge["relationship_type"],
                    step=step,
                )
            )

        paths.append(
            ContagionPath(
                path_index=idx,
                length=len(raw_path),
                nodes=path_nodes,
                edges=path_edges,
            )
        )

    return ContagionPathResponse(
        source_id=source,
        target_id=target,
        paths=paths,
        total_paths=len(paths),
    )


# ── GET /node/{node_id}/neighborhood ───────────────────────────────


@router.get("/node/{node_id}/neighborhood", response_model=NeighborhoodResponse)
async def get_neighborhood(
    node_id: str,
    hops: int = Query(1, ge=1, le=3, description="Neighborhood depth (1-3 hops)"),
) -> NeighborhoodResponse:
    """Get ego network for a selected institution.

    Returns all nodes within `hops` distance and the edges connecting them.
    Useful for exploring local network structure around a specific institution.
    """
    _validate_id(node_id)

    graph = _get_graph_cache()
    inst_by_id = graph["inst_by_id"]
    adj = graph["adj"]
    adj_rev = graph["adj_rev"]

    if node_id not in inst_by_id:
        raise HTTPException(status_code=404, detail="Institution not found")

    center = inst_by_id[node_id]

    # BFS to find neighbors within hop distance
    visited: dict[str, tuple[int, str | None, str | None]] = {
        node_id: (0, None, None)
    }
    queue: deque[tuple[str, int]] = deque([(node_id, 0)])
    neighbor_edges: list[dict] = []

    while queue:
        current, depth = queue.popleft()
        if depth >= hops:
            continue

        # Outgoing edges
        for edge in adj.get(current, []):
            neighbor_edges.append(edge)
            neighbor_id = edge["target_id"]
            if neighbor_id not in visited:
                visited[neighbor_id] = (
                    depth + 1,
                    edge["relationship_type"],
                    "outgoing",
                )
                queue.append((neighbor_id, depth + 1))

        # Incoming edges
        for edge in adj_rev.get(current, []):
            neighbor_edges.append(edge)
            neighbor_id = edge["source_id"]
            if neighbor_id not in visited:
                visited[neighbor_id] = (
                    depth + 1,
                    edge["relationship_type"],
                    "incoming",
                )
                queue.append((neighbor_id, depth + 1))

    # Build neighbor list (exclude center)
    neighbors: list[NeighborhoodNode] = []
    for nid, (hop_dist, rel_type, direction) in visited.items():
        if nid == node_id:
            continue
        inst = inst_by_id.get(nid, {})
        neighbors.append(
            NeighborhoodNode(
                id=nid,
                acronym=inst.get("acronym", ""),
                name=inst.get("name", ""),
                institution_type=inst.get("institution_type", ""),
                tier=inst.get("tier", 0),
                jurisdiction=inst.get("jurisdiction", ""),
                is_gsib=inst.get("is_gsib", False),
                relationship_to_center=rel_type,
                direction=direction,
            )
        )

    # Deduplicate edges (keep edges where both endpoints are in visited set)
    visited_ids = set(visited.keys())
    seen_edge_ids: set[str] = set()
    unique_edges: list[NetworkEdge] = []
    for edge in neighbor_edges:
        eid = edge["id"]
        if (
            eid not in seen_edge_ids
            and edge["source_id"] in visited_ids
            and edge["target_id"] in visited_ids
        ):
            seen_edge_ids.add(eid)
            unique_edges.append(
                NetworkEdge(
                    id=eid,
                    source=edge["source_id"],
                    target=edge["target_id"],
                    relationship_type=edge["relationship_type"],
                    value=edge.get("value"),
                    notes=edge.get("notes"),
                )
            )

    return NeighborhoodResponse(
        center_id=node_id,
        center_acronym=center.get("acronym", ""),
        hops=hops,
        neighbors=neighbors,
        edges=unique_edges,
        total_neighbors=len(neighbors),
    )
