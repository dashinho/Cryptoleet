// Achievement names for codes that arrive in `race_over`. Same list as
// backend/progression/achievements.py; profiles get the names from the API instead.

export const ACHIEVEMENTS: { code: string; name: string; description: string }[] = [
  { code: 'first_solve', name: 'First blood', description: 'Solve a problem in a race.' },
  { code: 'first_win', name: 'Winner', description: 'Finish first in a race by solving the problem.' },
  { code: 'quick_solve', name: 'Quick draw', description: 'Solve a problem within 60 seconds of the start.' },
  { code: 'ten_solves', name: 'Regular', description: 'Solve problems in 10 races.' },
  { code: 'five_wins', name: 'Champion', description: 'Win 5 races.' },
];

export function achievementName(code: string): string {
  return ACHIEVEMENTS.find((a) => a.code === code)?.name ?? code;
}
