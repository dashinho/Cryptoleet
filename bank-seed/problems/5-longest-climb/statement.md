A hiker walks past `n` markers and notes the altitude `h_1 … h_n` of each. They want to tell a story of a steady climb: they will pick some of the markers, keeping their order along the trail, so that every picked altitude is strictly higher than the one picked before it.

What is the largest number of markers they can pick?

## Input

The first line contains `n`. The second line contains `n` integers `h_1 … h_n`.

## Output

Print one integer: the length of the longest strictly increasing subsequence of `h`.

## Constraints

- `1 ≤ n ≤ 10^5`
- `1 ≤ h_i ≤ 10^6`

## Examples

Input:

```
8
5 2 8 6 3 6 9 7
```

Output:

```
4
```

One longest climb is `2 3 6 9` (markers 2, 5, 6 and 7).

Input:

```
5
4 4 4 4 4
```

Output:

```
1
```

Equal altitudes do not count as a climb.
