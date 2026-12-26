"""Algorithm topics for the profile's skill graph, computed from finished races.

Problems carry free-text tags ("dynamic programming", "bfs", ...) and an estimated difficulty on
the Elo scale (800-3000). Each tag maps to a fixed topic, and each topic gets a performance
rating, the linear formula used for chess tournaments, treating every race as a game against the
problem:

    rating = mean difficulty of the topic's problems + 400 * (solved - failed) / attempts

The rating is then shown as a level from 0 (rating 800) to 10 (2400) with two decimals, so 6.42 is
42% of the way from level 6 to 7. Avatars (avatars.py) use the whole part.
"""
import math
from collections.abc import Iterable
from typing import NamedTuple, TypedDict

from core.numbers import js_round

TAGS: dict[str, list[str]] = {
    "dp": [  "dynamic programming", "dp", "memoization", "tabulation", "knapsack", "bitmask dp", "digit dp",
        "interval dp", "lis", "longest increasing subsequence",
    ],
    "backtracking": [  "backtracking", "recursion", "brute force", "exhaustive search", "permutations", "combinations",
        "subsets", "branch and bound", "meet in the middle",
    ],
    "graphs": [  "graphs", "graph", "graph theory", "bfs", "dfs", "breadth-first search", "depth-first search",
        "shortest paths", "shortest path", "dijkstra", "bellman-ford", "floyd-warshall", "topological sort",
        "union find", "union-find", "dsu", "disjoint set", "minimum spanning tree", "mst", "flows", "max flow", "bipartite matching", "cycles", "connected components",
    ],
    "trees": [  "trees", "tree", "binary tree", "binary trees", "bst", "binary search tree", "lca", "lowest common ancestor", "tree dp", "rooted tree",
    ],
    "greedy": [  "greedy", "exchange argument", "scheduling",
    ],
    "binary_search": [  "binary search", "binary search on answer", "ternary search", "bisection",
    ],
    "sorting": [  "sorting", "sweep line", "intervals", "two pointers", "sliding window", "coordinate compression",
        "merge sort", "counting sort",
    ],
    "data_structures": [  "data structures", "hashing", "hash map", "hash table", "hash set", "prefix sums", "prefix sum",
        "difference array", "stack", "stacks", "monotonic stack", "queue", "deque", "monotonic queue", "heap",
        "heaps", "priority queue", "segment tree", "fenwick tree", "binary indexed tree", "sparse table",
        "linked list",
    ],
    "strings": [  "strings", "string", "string matching", "kmp", "z-function", "palindromes", "palindrome", "trie",
        "rolling hash", "suffix array", "parsing", "brackets",
    ],
    "math": [  "math", "maths", "mathematics", "number theory", "combinatorics", "primes", "sieve", "gcd", "modular arithmetic", "geometry", "probability", "bit manipulation", "bitmasks", "bitwise", "matrix exponentiation",
    ],
    "implementation": [  "implementation", "simulation", "constructive", "constructive algorithms", "ad hoc", "arrays",
        "counting",
    ],
}
TOPICS = list(TAGS)  # the order the profile shows
EXACT = {tag: topic for topic, tags in TAGS.items() for tag in tags}

# Fallbacks for tags phrased differently, checked in order: the first match wins.
CONTAINS = [
    ("dynamic", "dp"),
    ("knapsack", "dp"),
    ("backtrack", "backtracking"),
    ("recurs", "backtracking"),
    ("permutation", "backtracking"),
    ("graph", "graphs"),
    ("path", "graphs"),
    ("bfs", "graphs"),
    ("dfs", "graphs"),
    ("tree", "trees"),
    ("greedy", "greedy"),
    ("binary search", "binary_search"),
    ("sort", "sorting"),
    ("pointer", "sorting"),
    ("window", "sorting"),
    ("interval", "sorting"),
    ("hash", "data_structures"),
    ("prefix", "data_structures"),
    ("stack", "data_structures"),
    ("queue", "data_structures"),
    ("heap", "data_structures"),
    ("string", "strings"),
    ("palindrom", "strings"),
    ("math", "math"),
    ("number", "math"),
    ("prime", "math"),
    ("bit", "math"),
    ("geometr", "math"),
    ("combinator", "math"),
]

PERFORMANCE_SPREAD = 400  # rating gap for an all-solved or all-failed record
LEVEL_0_RATING = 800
LEVEL_10_RATING = 2400
MAX_LEVEL = 10


class Attempt(NamedTuple):
    tags: list[str]
    difficulty: int
    solved: bool


class TopicSkill(TypedDict):
    key: str
    rating: int | None  # null until the player has raced a problem in this topic
    level: float | None
    attempts: int
    solves: int
    hardestSolved: int | None


def topics_for(tags: Iterable[str]) -> list[str]:
    """The topics a problem's tags count toward; implementation if none is recognised."""
    found: dict[str, None] = {}
    for raw in tags:
        tag = raw.strip().lower()
        topic = EXACT.get(tag) or next((topic for part, topic in CONTAINS if part in tag), None)
        if topic:
            found[topic] = None
    return list(found) or ["implementation"]


def topic_level(rating: int) -> float:
    level = ((rating - LEVEL_0_RATING) / (LEVEL_10_RATING - LEVEL_0_RATING)) * MAX_LEVEL
    return math.floor(min(MAX_LEVEL, max(0, level)) * 100) / 100


def topic_skill(key: str, attempts: list[Attempt]) -> TopicSkill:
    if not attempts:
        return {"key": key, "rating": None, "level": None, "attempts": 0, "solves": 0, "hardestSolved": None}
    solved = [a.difficulty for a in attempts if a.solved]
    count = len(attempts)
    mean = sum(a.difficulty for a in attempts) / count
    rating = js_round(mean + (PERFORMANCE_SPREAD * (2 * len(solved) - count)) / count)
    return {"key": key, "rating": rating, "level": topic_level(rating), "attempts": count, "solves": len(solved), "hardestSolved": max(solved, default=None)}


def compute_topic_skills(attempts: Iterable[Attempt]) -> list[TopicSkill]:
    """Every topic, in the order of TOPICS. The order of attempts doesn't matter."""
    by_topic: dict[str, list[Attempt]] = {key: [] for key in TOPICS}
    for attempt in attempts:
        for key in topics_for(attempt.tags):
            by_topic[key].append(attempt)
    return [topic_skill(key, by_topic[key]) for key in TOPICS]
