# Verifier prompt

Give this to a fresh agent that did not build the chunks. It reads and runs, it changes nothing.

> Verify chunks `<ids>` on branch `<branch>` against `.agents/specs/<folder>/plan.md`. Do not edit files.
>
> 1. Run `scripts/done-gate.sh`. Quote its last lines.
> 2. For each chunk: go through "Done when" point by point. For each point give the file or test that proves it, or write "no evidence".
> 3. For each invariant the chunks touch: read the test. Would it fail if the rule were broken? Name one wrong implementation that it would miss, if there is one.
> 4. Look for a path where local bytes are released without a server acknowledgement: errors, cancellation, process kill, retries, sign-out.
> 5. Check that the chunks agree on shared types, error mapping and naming.
>
> End with `PASS`, `PASS_WITH_NITS` or `FAIL`, and the findings with file and line. Report what you could not check.
