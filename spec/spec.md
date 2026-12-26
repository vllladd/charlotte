Project: Esolang where everything is a string

# Overview

A string is a finite list of chars. A char is just a natural number. Every natural number is a valid char, even those representing invalid unicode code points. There are no bounds on how large a char can be.

There is only one operation: calling a string with another string as argument. Given strings `f` and `z`, the result of calling `f` with argument `z` depends on the value of `f`:

* If `f` is `"a"`, the result is `"b" ++ z` (where `++` represents string concatenation)
* If `f` is `"b" ++ x` for some string `x`, the result is `x`, regardless of `z`
* If `f` is `"c"`, the result is `"d" ++ z`
* If `f` is `"d" ++ x`, the result is `"e" ++ n ++ "|" ++ x ++ z`, where `n` is the decimal representation of the length of `x`. String `n` has no leading zeros, unless `x` is empty, in which case `n` is `"0"`
* If `f` is `"e" ++ n ++ "|" ++ x ++ y`, where `n` is the decimal representation of the length of string `x` (`n` is not allowed to have leading zeros, unless `x` is empty, in which case `n` is `"0"`), the result is the result of calling `a` with `b`, where `a` is the result of calling `x` with `z`, and `b` is the result of calling `y` with `z`
* If `f` is `"f"`, the result is `"g" ++ z`
* If `f` is `"g" ++ x`, the result is `"a"` if `x` is equal to `z`, or the empty string if `x` is not equal to `z`
* If `f` is `"h"`, the result is the string `z` in which every char is incremented by 1
* In any other case (including malformed `e` string), the result is `f ++ z`

# Syntax

Even though any char can be a part of a string, the source code can only contain whitespace (space/tab/CR/LF), decimal digits `0-9`, lowercase letters `a-h`, pipe `|` and dot `.`. Before the program starts, whitespace chars are removed from the source code, and each ocurrence of the dot char is replaced with char 0 (that is, `\x00`).

Input can be any string (no restrictions applied). The output of a program is the result of calling the source code with the input string.

# Meaning

Each string encodes some function from an augmented SKI calculus:

* `"a"` is `K`
* `"b" ++ x` is `K x`
* `"c"` is `S`
* `"d" ++ x` is `S x`
* `"e" ++ n ++ "|" ++ x ++ y` is `S x y`
* `"f"` and `"g"` are string equality testing
* `"h"` is for incrementing chars, allowing us to create arbitrary strings
* Anything else is concatenation

# Bootstrapping

## String utility

In order to write meaningful programs, we need to do the following things:

* Represent arbitrary calls in the source code
* Represent arbitrary strings (overcome the limitation regarding what chars can appear in the source code)
* Concatenate arbitrary strings (concatenation is tricky because it may be evaluated if the left string is a valid function)
* Implement functions for inspecting strings (head, tail, length, reverse, etc)

We need to be able to represents arbitrary calls in the source code. If we want to obtain the result of calling some string `f` with string `z` directly in the source code, we can do it like this:

```
en|b{f}b{z}
```

where `n` is the decimal representation of the length of the string `b{f}` (one more than the length of string `f`). Here `{f}` and `{z}` are the actual strings `f` and `z` that we want to represent, not literally strings `"{f}"` and `"{z}"`. The string `en|b{f}b{z}`, when called with any argument, will have the same effect as calling `f` with argument `z`. It corresponds to the SKI term `S (K f) (K z)`, which is equivalent to `K (f z)`.The source code can only represent fully reduced SKI terms (more precisely, the string syntax has no application node, so an application must be encoded as `S (K f) (K z)`). Since `f z` may not be fully reduced, we separate them by using `S`.

We also want to have arbitrary chars. The source code can only contain `0-9`, `a-h`, `|` and `\x00` (represented in the source code as `.`), so we need a way to encode other chars as well. We can start from single-char string `\x00` and increment it enough number of times to obtain the char we need. We can use the the `en|b{f}b{z}` pattern, where for function `f` we choose string "h", and for `z` we choose the previous char. So, to encode `\x00` we use `b.` (remember: dot is translated to `\x00`), which is a function that ignored argument and returns `\x00`. To encode `\x01`, we use `e2|bhb.`, to encode `\x02` we use `e2|bhe2|bhb.` (note we don't have `b` before the second `e`, since it is already wrapped in a constant function), to encode `\x03` we use `e2|bhe2|bhe2|bhb.`, and so on. Basically, char with char code `n` can be represented as `"e2|bh".repeat(n) ++ "b."`. Note that it is a constant function, so it must be called in order to obtain the actual string as the result.

Note: to simplify things, we will use notation `f(z)` to refer to the `en|b{f}b{z}` pattern. So, for instance, char with char code `n` can be encoded as `h(...h(\x00))`, where `h` appears `n` times.

We can already represent any SKI term. Combinator `K` is `"a"`, combinator `S` is `"c"`, and we already established a way to perform arbitrary calls. We can use succinct representation for `K x` via `"b"` and also `S x` and `S x y` via `"d"` and `"e"`, but that's not necessarily needed. The bottom line is that we have the ability to represent any SKI term and therefore perform any computation on pure SKI data. It's still not enough for performing arbitrary string manipulations though.

The next thing we need is the ability to construct arbitrary strings. We can represent list of natural numbers as abstract SKI term (Church encoding for natural numbers; a list is either nil (takes two arguments, returns the first one, effectively just K) or cons of element and the rest of elements (represented as the pairing function, in lambda calculus terms: `\x y f, f x y`)).

All we need is a function that converts an SKI-encoded string into a raw string. First, we need the empty string. That's actually very easy: "b". It's a function that, when called with any argument, returns the empty string.

Suppose we can represent any string of length less than or equal to `n` for some natural number `n`. We need to represents a string of length `n + 1`. Suppose we have such string (of length `n + 1`) encoded as an SKI term. We can take head `c` and tail `s` of such string. Here `c` is an SKI-encoded char (church numeral), while `s` is an SKI-encoded string of length `n`. We can already convert `s` to a raw string, and we can convert `c` to a raw single-char string. All wee need is to concatenate them.

However, if `c` is, for example, char `"a"`, then it will be converted to `"b"`. That's because concatenation is not a standalone operation, it's just a fallback when other cases can't be applied. But there is a way around it. 
Instead of calling `c` with `s` directly, we prepend something that will not be evaluated. We construct the string corresponding to the SKI term `S (K "") (K (c ++ s))`. constant function that always returns the empty string is encoded as `"b"`, so what we actually need is:

```
e 1 | b b{c}{s}
```

Spaces are added for readability only. So the string `"e1|bb{c}{s}"` is a function that ignores the argument and returns `c ++ s`. But in order to construct that string, we first call `"1|bb"` with `c` (won't be evaluated, since it start with a digit), then we call `"1|bb{c}"` with `s` (again, starts with a digit, so just a concatenation), then call `"e"` with "1|bb{c}{s}" (`"e"` itself is not of the form `"e" ++ n ++ "|" ++ x ++ y`, so we again have a simple concatenation), resulting in the string `"e1|bb{c}{s}"`. Probably needless to say, but just for clarity, there are no curly braces there; the `{c}` and `{s}` is just how we represent embedding strings `c` and `s`, to avoid confusion with literal chars `"c"` and `"s"`. So, the string we constructed is `"e1|bb" ++ c ++ s`, and when called with any argument returns `c ++ s`.

So, now we have a way to convert abstract SKI-encoded strings into raw bare metal strings. The next task is to have the opposite: given a raw string, encode it as an SKI term. When we have that ability, we can perform arbitrary manipulations on strings, and therefore the language is IO complete (every total computable string→string function is implementable) alongside being Turing complete.

The way to do it is to utilize the equality comparison function `"f"` (also `"g"` when one string is fixed). The set of all finite lists of natural numbers (strings of chars) is enumerable. We can iteratively enumerate all strings as SKI terms, then convert them to raw string and check for equality. We create an SKI encoding of the generator of all strings, then iteratively generate all strings and foreach of them call `"f"` and check whether the result is `"a"`, or the empty string.

The last thing we need is to distinguish between `"a"` and the empty string. Given some string `s`, we call `"a"` with `s`. If `s` is the empty string, the result is `"a"`, which corresponds to the SKI term `K`. If `s` is `"a"`, the result is `"ba"`, which corresponds to the SKI term `K K`. Now we moved to the pure SKI land, and we can easily write a function that distinguishes between `K` and `K K`.

Note that the language is strict. The evaluation rule for `e` says that, if we regard it as `S x y z`, we first fully evaluate `x z`, then fully evaluate `y z`, and then `x z (y z)`. So, if `y z` doesn't reduce, the program doesn't terminate, even if `x` ignores the second argument (such as `K`). Translating lambda calculus algorithms should be done carefully.

## Writing short programs

In order to write complex programs, we need to be able to have reusable functions. The goal of this section is to establish a way for writing programs that are `O(n * log(n))` chars in size, when the same program can be written in `n` chars in, for example, python. To be more precise, the bound is `O(c^d * n)` where `d` is the max lambda-nesting depth after desugaring (`F`-passing, thunks, match/pair elaboration, any CPS).

The idea is to have some primitives (how to build them is explained in the previous section) for working with natural numbers and strings. The program with syntactic sugar may look like this:

```
main inp :=
  reverse inp

reverse s :=
  match s with
  | [] => []
  | c :: s => reverse s ++ [c]
```

In this program we have primitives `[]` (the empty string), `::` (prepending a single char), `++` (concatenating two strings). We also have `match`, which is internally compiled to converting `s` to an SKI term, doing the match, resulting in a pair, and then converting back to raw char and string. On chars (natural numbers), we may have the successor function and also a match statement (with cases for `0` and `n + 1`).

Each global function from the sugarified source code can be compiled down to an SKI term consisting of SKI combinators, string primitives and other global functions. Then for each global function, we add an additional argument (before all other arguments the function takes). That argument is the structure containing all global functions. On each call site, where a global function is called, we supply that additional argument before other arguments, and we replace the reference to the global function by the actual indexing into the structure containing all global functions. We do that even for nullary global functions.

Consider the example above. We first convert to SKI expression (we use lambda calculus instead to make it more readable):

```
main := reverse
reverse := \s -> str_match s nil (\c s -> append (reverse s) (cons c nil))
```

Here we have global functions `main` and `reverse`, and primitives `nil`, `cons`, `append` and `str_match`. Now we create the structure containing global functions:

```
F := \n ->
  if n == 0 then main
  else if n == 1 then reverse
  else whatever
```

and update our global functions to use `F`:

```
main := \F -> F 1
reverse := \F s -> str_match s nil (\c s -> append (F 1 F s) (cons c nil))
```

The final term would be:

```
(\F -> F 0 F) (\F ->
  if n == 0 then \F -> F 1
  else if n == 1 then \F s -> ...
  else whatever
)
```

Now everything can be compiled down to a linearly-long resulting SKI term, and then to a raw string. Here `whatever` means it can be any expression (for example `K`), since it doesn't affect the result, assuming the compilation process is correct.

# Implementation

A naive implementation would be very inefficient. The idea is not to represent values as literal strings in your language of choice, but instead to represent them as optimized objects. Each object is either unoptimized (literal raw string), or optimized (stored as natural number, function, list, hash map, etc) representing some structure that the interpreter detected and optimized during runtime. If the code decides to treat the optimized structure as a raw string, then the object should be converted to a raw string. So, each optimized structure should have the ability to be converted to a raw string.

For example, the interpreter should detect primitives such as string concatenation or head/tail, and optimize them, so that when such function is called, we don't go through the extremely inefficient process of enumerating all strings iteratively and SKI-raw-SKI conversion, and instead we just compute the concatenation directly. This applies to many other primitives and common functions.

Note: Recognizing that an arbitrary SKI term implements head is undecidable. The idea is that the interpreter should optimize only a specific encoding of functions and data structures, so that one can demonstrate the power of the language by using that exact construction that the interpreter knows how to optimize.

The interpreter may as well optimize many SKI terms, use some internal type system or whatever, and compile the entire source code to a highly efficient program. Note that `g` compares strings, not behaviors, so a closure/rope/hash-map representation must be able to reproduce the exact string (that got optimized away) on demand, and no optimization may turn a diverging `y z` into a skipped one.

Since the length of the source code is linearly proportional to other (practical) programming languages, if implemented correctly this esolang can be used for practical purposes (considering performance only, not source code clarity of course).

# Additional notes & clarifications

* `""` is I (rule 9 gives `"" ++ z = z`)
* `"b"` is `K ""`, i.e. the constant‑empty function
* `"g"` is the emptiness test
* `"e0|"` is self‑application (`S I I`)
* The empty program is cat
* A non-terminating program does not halt, and therefore produces no output: output is produced only when the program halts
* In rule for `e`, it doesn't matter whether we evaluate `x z` before `y z`, since it doesn't affect the halting behavior of a program
* Char encoding is `"e2|bh".repeat(n) ++ "b."`, i.e. `O(char value)` — exponential in the number of digits of the literal. The actual implementation should encode it in binary in the source and iterate `h` that many times at runtime using SKI functionalities, and the interpreter should notice the pattern and optimize it away, so that we have constant time per char
* Related to strictness: Every if/match branch in the SKI encoding and every lazy list cell in the SKI encoding needs an explicit thunk taking `F`; but that's a constant factor
* Naive decomposition by enumeration is astronomically bad, since the raw→SKI converter enumerates all strings and compares. But in reality, the inetrpreter should optimize that, and don't go through the search process. The interpreter should find string primitives (for a specific encoding only, of course) and optimize away the `raw <-> SKI` conversion entirely, and use string oprations from the host language instead. The idea is: optimize only the blessed encoding; other encodings get bad luck
* The performance claim is a property of an implementation
* Fast paths must be intensionally exact. Everything is a string, so for instance, the SKI encoding that `str_match` returns is itself observable. A program can `g`-compare it against another encoding of the same string, or inspect it in some other way. The reference algorithm returns the generator's current element — a specific string that depends on the enumeration order and on how you spell Church numerals, `nil`, `cons` cells, and every combinator (`b` vs `e1|b…`, etc.). A fast path that returns a behaviorally equivalent but differently spelled encoding is observably wrong
* The result is defined by the language specification. Optimizations come on top of that, and any optimization is valid only if it produces the exact same behavior as unoptimized code. The interprete can implement any optimizations, as long as they are transparent from the perspective of the program and each program produces the exact same output as unoptimized code. When an optimized data structured needs to be inspected as a string, the interpreter uses the exact string that got optimized into a high-level data structure of the host language