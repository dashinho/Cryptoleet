A weather station logged the temperature at noon on `n` consecutive days. A day is a *rising day* if it was strictly warmer than the day before it. The first day is never a rising day.

Count the rising days.

## Input

The first line contains `n`. The second line contains `n` integers `t_1 … t_n`, the temperatures in order.

## Output

Print one integer: the number of days `i` (`2 ≤ i ≤ n`) with `t_i > t_(i-1)`.

## Constraints

- `1 ≤ n ≤ 2·10^4`
- `-100 ≤ t_i ≤ 100`

## Examples

Input:

```
5
3 5 5 2 4
```

Output:

```
2
```

Day 2 (5 > 3) and day 5 (4 > 2) are rising days. Day 3 is not: 5 is not strictly warmer than 5.

Input:

```
1
-7
```

Output:

```
0
```
