"""Schedule trial weighing orders against the shared four-color granule stock.

Each started order must weigh exactly its target grams, with integer gram
allocations whose proportions stay within the tolerance band of the reference
recipe.  The scheduler first maximizes the number of orders that can start,
then minimizes the total absolute gram deviation from the reference recipes,
so that weighing order by order cannot silently drain a component (such as
ivory granules) needed by later orders.  Both stages are solved exactly with
a small min-cost flow; beyond EXACT_LIMIT orders a greedy fallback is used.
"""

from collections import deque
from itertools import combinations
from math import ceil, floor, inf

EXACT_LIMIT = 12


def _bounds(parts, total, tolerance):
    band = tolerance / 100 * total
    lower = [max(0, ceil(part * total - band - 1e-9)) for part in parts]
    upper = [floor(part * total + band + 1e-9) for part in parts]
    return lower, upper


def _solve(graph, source, sink):
    """Min-cost max-flow by SPFA successive shortest paths. Mutates graph."""
    flow = 0
    while True:
        dist = [inf] * len(graph)
        dist[source] = 0
        previous = [None] * len(graph)
        queued = [False] * len(graph)
        queue = deque([source])
        queued[source] = True
        while queue:
            node = queue.popleft()
            queued[node] = False
            for index, edge in enumerate(graph[node]):
                target, capacity, weight, _ = edge
                if capacity > 0 and dist[node] + weight < dist[target] - 1e-12:
                    dist[target] = dist[node] + weight
                    previous[target] = (node, index)
                    if not queued[target]:
                        queue.append(target)
                        queued[target] = True
        if previous[sink] is None:
            return flow
        increment = inf
        node = sink
        while node != source:
            origin, index = previous[node]
            increment = min(increment, graph[origin][index][1])
            node = origin
        node = sink
        while node != source:
            origin, index = previous[node]
            edge = graph[origin][index]
            edge[1] -= increment
            graph[node][edge[3]][1] += increment
            node = origin
        flow += increment


def _attempt(orders, stock, tolerance):
    """Try to weigh every order from stock. Returns (ok, deviation, allocation)."""
    count = len(orders)
    source, first_order, first_component = 0, 1, 1 + count
    sink = first_component + 4
    graph = [[] for _ in range(sink + 1)]
    arcs = []

    def add(origin, target, capacity, weight):
        graph[origin].append([target, capacity, weight, len(graph[target])])
        graph[target].append([origin, 0, -weight, len(graph[origin]) - 1])
        arc = (origin, len(graph[origin]) - 1, capacity)
        arcs.append(arc)
        return arc

    needed = 0
    remaining = list(stock)
    ideals = []
    spans = []
    for index, (_, total, parts) in enumerate(orders):
        lower, upper = _bounds(parts, total, tolerance)
        if sum(lower) > total or sum(upper) < total:
            return False, None, None
        slack = total - sum(lower)
        needed += slack
        add(source, first_order + index, slack, 0)
        row = []
        for component in range(4):
            ideal = parts[component] * total
            row.append(ideal)
            remaining[component] -= lower[component]
            below = max(0, min(upper[component], floor(ideal + 1e-9)) - lower[component])
            above = (upper[component] - lower[component]) - below
            arcs_pair = []
            if below:
                arcs_pair.append(add(first_order + index, first_component + component, below, -1))
            if above:
                arcs_pair.append(add(first_order + index, first_component + component, above, 1))
            spans.append((index, component, lower[component], arcs_pair))
        ideals.append(row)
    if any(value < 0 for value in remaining):
        return False, None, None
    for component in range(4):
        add(first_component + component, sink, remaining[component], 0)
    if _solve(graph, source, sink) < needed:
        return False, None, None
    grams = [[0] * 4 for _ in orders]
    for index, component, base, arcs_pair in spans:
        grams[index][component] = base + sum(capacity - graph[origin][edge][1] for origin, edge, capacity in arcs_pair)
    allocation = {orders[index][0]: grams[index] for index in range(count)}
    deviation = sum(
        abs(grams[index][component] - ideals[index][component])
        for index in range(count) for component in range(4)
    )
    return True, deviation, allocation


def schedule(orders, stock, tolerance):
    """Pick the largest feasible set of orders, then the leanest allocation.

    orders: list of (sample_id, total_grams, reference_parts).
    stock: available grams per component (four values).
    tolerance: allowed proportion deviation per component, in percentage points.
    """
    orders = list(orders)
    if not orders:
        return {"started": {}, "deferred": [], "deviation": 0.0, "exact": True}
    exact = len(orders) <= EXACT_LIMIT
    chosen = None
    if exact:
        for size in range(len(orders), 0, -1):
            for subset in combinations(range(len(orders)), size):
                ok, deviation, allocation = _attempt([orders[i] for i in subset], stock, tolerance)
                if ok:
                    key = (round(deviation, 6), subset)
                    if chosen is None or key < chosen[0]:
                        chosen = (key, allocation)
            if chosen is not None:
                break
    else:
        picked = []
        for index in range(len(orders)):
            ok, _, _ = _attempt([orders[j] for j in picked + [index]], stock, tolerance)
            if ok:
                picked.append(index)
        if picked:
            ok, deviation, allocation = _attempt([orders[j] for j in picked], stock, tolerance)
            chosen = ((round(deviation, 6), tuple(picked)), allocation)
    started = chosen[1] if chosen else {}
    deferred = []
    for sample_id, total, parts in orders:
        if sample_id in started:
            continue
        solo, _, _ = _attempt([(sample_id, total, parts)], [10**9] * 4, tolerance)
        reason = "四色余料不足" if solo else "整克配比在偏差限内无解"
        deferred.append({"sample_id": sample_id, "reason": reason})
    return {
        "started": started,
        "deferred": deferred,
        "deviation": round(chosen[0][0], 4) if chosen else 0.0,
        "exact": exact,
    }
