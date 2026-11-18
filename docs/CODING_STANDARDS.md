# Coding standards

Every change is reviewed against these rules.

1. **Names follow the glossary.** Code, API fields and dashboard text use the
   terms in [GLOSSARY.md](../GLOSSARY.md) and avoid the words it lists under
   _Avoid_. One thing with one name lets a reader follow a passage from the
   worker to the dashboard without translating.

2. **Each business rule lives in one place.** A rule such as the two-frame
   confirmation or the access decision order is written once, in the part of
   the system that owns it. Copies drift apart, and then nobody knows which one
   is in force.

3. **No code that nothing calls.** Delete endpoints, helpers, settings and
   frontend functions that have no caller outside their own tests. Unused code
   still has to be read, kept compiling and kept consistent with the glossary.

4. **No settings or abstractions until a second real use exists.** Write the
   direct version for the one case the prototype has. A setting or interface
   built for a guessed future use adds indirection now and usually guesses
   wrong.

5. **Split a file when it mixes concerns, not because of its line count.** A
   long file about one thing is easier to read than the same code spread over
   several files a reader has to jump between.

6. **Comments explain why, not what.** The code already says what it does. A
   comment earns its place by recording a reason the code cannot show, such as
   a constraint, a trade-off or a non-obvious failure it guards against.
