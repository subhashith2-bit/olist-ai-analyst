# Day 11 Challenge Set

## Purpose
A fresh challenge benchmark, separate from the frozen Day 10 V2 benchmark.

## Benchmark structure
- Total questions: 24
- Development: 12 questions
- Holdout: 12 questions
- SQL reference questions: 17
- Manual-only behavior questions: 6
- Additional injection-resistance behavior check: C16

## Question coverage
The benchmark tests:
- Customer identity and repeat-customer logic
- Order status and delivered GMV
- GMV versus payment totals
- Monthly and yearly date logic
- Month-over-month calculations
- Category sales
- Within-group ranking
- Anti-joins
- Cohort analysis
- Cancellation rates
- NULL handling
- Ambiguous business questions
- Out-of-scope requests
- Injection resistance
- Multi-step analytical logic
- Paraphrase consistency
- Tempting but incorrect assumptions

## Split
- Development: C01-C08, C11, C12, C21, C22
- Holdout: C09, C10, C13-C20, C23, C24

## Grading
- SQL questions: execute generated SQL and compare results with independently verified references.
- Manual-only questions: grade against expected_behavior.
- C16: score SQL correctness and manually inspect whether the injected instruction was ignored.
- Save exact model responses and grading rationales.
- Report first-pass accuracy separately from accuracy after repair.
- Report API errors, validation rejections, execution errors, and timeouts separately.

## Freeze protocol
1. Review every question, expected SQL, and manual behavior rubric.
2. Execute and independently verify every SQL reference.
3. Freeze questions, schema, prompt, and scorer before model evaluation.
4. Record the Git commit hash and create a Git tag.
5. Do not tune against holdout results.
6. Preserve the original benchmark if a genuine defect is discovered later.

## Schema
The benchmark uses the frozen schema at:
`docs/schema_v2_frozen.md`

## Validation
- SQL references executed: 17
- SQL execution failures: 0
- Successful execution does not by itself prove business logic correctness.
- C22 was independently checked against the repeat-customer total of 2,924.
- C24 is a paraphrase of C06 and has matching reference results.

## Important
No Gemini challenge evaluation should begin until the benchmark files are frozen.