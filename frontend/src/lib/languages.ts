// Languages the judge supports. The game server announces the enabled ones in `hello`.

export interface LanguageInfo {
  id: string;
  label: string;
  fileName: string;
  template: string;
}

const KNOWN: Record<string, LanguageInfo> = {
  python3: {
    id: 'python3',
    label: 'Python 3',
    fileName: 'solution.py',
    template: `import sys


def main():
    data = sys.stdin.read().split()
    # read the input from data, then print the answer


main()
`,
  },
  cpp17: {
    id: 'cpp17',
    label: 'C++17',
    fileName: 'main.cpp',
    template: `#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    // read the input from cin, then print the answer
    return 0;
}
`,
  },
};

export function languageInfo(id: string): LanguageInfo {
  return KNOWN[id] ?? { id, label: id, fileName: 'solution', template: '' };
}
