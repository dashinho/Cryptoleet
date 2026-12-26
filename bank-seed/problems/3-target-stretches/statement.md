A runner records the elevation change of each stretch of a trail: `a_1 … a_n`, where a value can be negative (downhill), zero or positive (uphill).

A *stretch* is a non-empty run of consecutive values `a_l, a_(l+1), …, a_r`. Count the stretches whose values add up to exactly `k`.

## Input

The first line contains `n` and `k`. The second line contains `n` integers `a_1 … a_n`.

## Output

Print one integer: the number of pairs `(l, r)` with `1 ≤ l ≤ r ≤ n` and `a_l + … + a_r = k`.

The answer can exceed `2^31 − 1`: use 64-bit integers.

## Constraints

- `1 ≤ n ≤ 10^5`
- `-100 ≤ a_i ≤ 100`
- `-10^7 ≤ k ≤ 10^7`

## Examples

Input:

```
5 3
1 2 1 2 1
```

Output:

```
4
```

The stretches are `1 2`, `2 1`, `1 2` and `2 1`.

Input:

```
4 0
1 -1 1 -1
```

Output:

```
4
```

The stretches are `1 -1` (twice), `-1 1` and `1 -1 1 -1`.
