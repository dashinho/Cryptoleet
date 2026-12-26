You are given a string `s` made of the characters `(` and `)`. You may insert brackets anywhere in it (at the start, at the end, or between any two characters). You may not delete or change existing characters.

A string is *balanced* if every `(` can be matched with a later `)` and every bracket is matched exactly once. For example `(())()` is balanced; `)(` and `(()` are not.

Print the smallest number of brackets you must insert to make `s` balanced.

## Input

One line containing `s`.

## Output

Print one integer: the minimum number of insertions.

## Constraints

- `1 ≤ |s| ≤ 10^5`
- `s` contains only `(` and `)`

## Examples

Input:

```
())(
```

Output:

```
2
```

One way: insert `(` at the start and `)` at the end, giving `(())()`.

Input:

```
(()())
```

Output:

```
0
```

Input:

```
)))
```

Output:

```
3
```
