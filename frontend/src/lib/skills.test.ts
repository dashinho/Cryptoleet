import { describe, expect, it } from 'vitest';
import type { Profile, TopicSkill } from './api';
import { computeSkills, skillLevel } from './skills';

const profile = (skills: Partial<TopicSkill>[] | unknown): Profile => ({
  username: 'ada',
  avatar: null,
  joinedAt: '2026-12-01T00:00:00Z',
  rating: 1200,
  gamesPlayed: 3,
  wins: 0,
  solves: 1,
  achievements: [],
  skills: skills as TopicSkill[],
});

describe('computeSkills', () => {
  it('lists every topic in graph order, unpracticed ones with no score', () => {
    const skills = computeSkills(profile([]));
    expect(skills.map((s) => s.label)).toEqual([
      'Dynamic Programming',
      'Backtracking',
      'Graph Theory',
      'Trees',
      'Binary Search',
      'Sorting & Sweep Line',
      'Data Structures',
      'String Algorithms',
      'Greedy Algorithms',
      'Math & Number Theory',
      'Implementation',
    ]);
    expect(skills.every((s) => s.score === null && s.detail === 'Not practiced yet')).toBe(true);
  });

  it('uses the level from the API and describes the numbers behind it', () => {
    const skills = computeSkills(
      profile([
        { key: 'dp', rating: 1600, level: 5, attempts: 4, solves: 3, hardestSolved: 1900 },
        { key: 'greedy', rating: 980, level: 1.12, attempts: 2, solves: 0, hardestSolved: null },
      ]),
    );
    const dp = skills.find((s) => s.key === 'dp')!;
    expect([dp.level, dp.score]).toEqual([5, 0.5]);
    expect(dp.detail).toBe('3 of 4 solved · hardest 1,900');
    const greedy = skills.find((s) => s.key === 'greedy')!;
    expect(greedy.score).toBeCloseTo(0.112);
    expect(greedy.detail).toBe('0 of 2 solved');
  });

  it('survives missing, malformed and out-of-range data', () => {
    expect(() => computeSkills(profile(undefined))).not.toThrow();
    expect(() => computeSkills(profile('garbage'))).not.toThrow();
    const skills = computeSkills(
      profile([
        null,
        { key: 'unknown_topic', rating: 2000, level: 7, attempts: 1 },
        { key: 'trees', rating: 4000, level: 99, attempts: 1, solves: 9, hardestSolved: 1200 },
        { key: 'math', rating: Number.NaN, level: Number.NaN, attempts: 2, solves: 1 },
        { key: 'strings', rating: 1500, level: 4, attempts: 0 }, // a level without attempts is ignored
      ]),
    );
    const by = (k: string) => skills.find((s) => s.key === k)!;
    expect(skills).toHaveLength(11);
    expect(by('trees').score).toBe(1);
    expect(by('trees').detail).toBe('1 of 1 solved · hardest 1,200'); // solves capped at attempts
    expect(by('math').score).toBeNull();
    expect(by('strings').score).toBeNull();
  });
});

describe('skillLevel', () => {
  it('splits a decimal level into the level and the progress to the next', () => {
    expect(skillLevel(0)).toEqual({ level: 0, progress: 0 });
    const mid = skillLevel(6.42);
    expect(mid.level).toBe(6);
    expect(mid.progress).toBeCloseTo(0.42);
    expect(skillLevel(7)).toEqual({ level: 7, progress: 0 });
    expect(skillLevel(10)).toEqual({ level: 10, progress: 1 });
    expect(skillLevel(12)).toEqual({ level: 10, progress: 1 });
  });
});
