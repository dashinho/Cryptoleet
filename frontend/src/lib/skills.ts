// Algorithm-topic skills for the profile's skill graph. The API turns the player's finished
// races into a rating and a 42-style level (0 to 10, e.g. 6.42) per topic
// (backend/progression/skills.py); this module names the topics and puts them in the graph's order.
// A topic the player hasn't raced has no score, never an invented one. No React here.
import type { Profile, TopicKey, TopicSkill } from './api';
import { num } from './format';

export interface Skill {
  key: TopicKey;
  label: string;
  /** The label on the graph; "\n" breaks a long name over two lines. */
  graphLabel: string;
  /** What the topic covers, in one short line. */
  description: string;
  /** 0..1 (the level divided by 10), or null before the player's first race on the topic. */
  score: number | null;
  /** 0 to 10 with decimals, or null like score. */
  level: number | null;
  rating: number | null;
  /** The statistics behind the score, e.g. "3 of 4 solved · hardest 1,600". */
  detail: string;
}

/** Topics in the graph's clockwise order from the top; short names sit at the sides. */
const TOPICS: { key: TopicKey; label: string; graphLabel: string; description: string }[] = [
  { key: 'dp', label: 'Dynamic Programming', graphLabel: 'Dynamic\nProgramming', description: 'Optimal substructure, memoization and tabulation.' },
  { key: 'backtracking', label: 'Backtracking', graphLabel: 'Backtracking', description: 'Recursive search over choices, with pruning.' },
  { key: 'graphs', label: 'Graph Theory', graphLabel: 'Graph\nTheory', description: 'BFS, DFS, shortest paths, union-find, topological order.' },
  { key: 'trees', label: 'Trees', graphLabel: 'Trees', description: 'Rooted trees, traversals, LCA and tree DP.' },
  { key: 'binary_search', label: 'Binary Search', graphLabel: 'Binary\nSearch', description: 'Searching sorted data and binary search on the answer.' },
  { key: 'sorting', label: 'Sorting & Sweep Line', graphLabel: 'Sorting &\nSweep Line', description: 'Sorting, two pointers, sliding windows, sweep lines.' },
  { key: 'data_structures', label: 'Data Structures', graphLabel: 'Data\nStructures', description: 'Hash maps, prefix sums, stacks, heaps, range trees.' },
  { key: 'strings', label: 'String Algorithms', graphLabel: 'String\nAlgorithms', description: 'Pattern matching, palindromes, tries and parsing.' },
  { key: 'greedy', label: 'Greedy Algorithms', graphLabel: 'Greedy', description: 'Locally optimal choices, exchange arguments, scheduling.' },
  { key: 'math', label: 'Math & Number Theory', graphLabel: 'Number\nTheory', description: 'Number theory, combinatorics, geometry, bit tricks.' },
  { key: 'implementation', label: 'Implementation', graphLabel: 'Implementation', description: 'Careful simulation, constructions and edge cases.' },
];

/** Below this many finished races the graph is marked provisional. */
export const PROVISIONAL_RACES = 5;
/** Skill levels run from 0 to MAX_LEVEL. */
export const MAX_LEVEL = 10;

const finite = (x: unknown): number | null => (typeof x === 'number' && Number.isFinite(x) ? x : null);
const count = (x: unknown) => Math.max(0, Math.floor(finite(x) ?? 0));

/** Every topic in graph order, filled from the profile; missing or malformed entries count as not practiced. */
export function computeSkills(p: Profile): Skill[] {
  const byKey = new Map<string, Partial<TopicSkill>>();
  if (Array.isArray(p.skills)) for (const s of p.skills) if (s && typeof s.key === 'string') byKey.set(s.key, s);

  return TOPICS.map((t) => {
    const s = byKey.get(t.key);
    const attempts = count(s?.attempts);
    const solves = Math.min(attempts, count(s?.solves));
    const rating = attempts ? finite(s?.rating) : null;
    const rawLevel = attempts ? finite(s?.level) : null;
    const level = rawLevel === null ? null : Math.min(MAX_LEVEL, Math.max(0, rawLevel));
    const hardest = solves ? finite(s?.hardestSolved) : null;
    let detail = 'Not practiced yet';
    if (attempts) detail = `${num(solves)} of ${num(attempts)} solved${hardest !== null ? ` · hardest ${num(hardest)}` : ''}`;
    return { ...t, rating, level, score: level === null ? null : level / MAX_LEVEL, detail };
  });
}

/** Splits a level like 6.42 into the whole level (6) and the progress to the next one (0.42). */
export function skillLevel(decimalLevel: number): { level: number; progress: number } {
  const clamped = Math.min(MAX_LEVEL, Math.max(0, decimalLevel));
  const level = Math.floor(clamped);
  return { level, progress: level === MAX_LEVEL ? 1 : clamped - level };
}
