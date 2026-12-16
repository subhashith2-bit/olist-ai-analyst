# Day 11 — AI Analyst Copilot Evaluation Report

**Project:** Olist AI Analyst Copilot  
**Evaluation:** Day 11 Challenge Benchmark v1  
**Prompt version:** v2  
**Primary model:** `gemini-2.5-flash`  
**Fallback model:** `gemini-3.5-flash-lite`  
**Database:** `olist_serving.duckdb`  
**Benchmark tag:** `challenge-v1-frozen`  
**Evaluation date:** 30 November 2026  
**Report revision:** 2 December 2026

---

## 1. Executive Summary

Day 11 evaluated the Olist AI Analyst Copilot's ability to interpret business questions, generate DuckDB SQL, follow business definitions, handle ambiguity, and avoid fabricating unavailable information.

The benchmark contains 24 questions: 12 development, 12 holdout, 17 SQL-reference questions, and 7 manual behavioral questions.

The original strict SQL score was **5/17 (29.41%)**. A corrected, pre-declared value-based scoring rule was then applied: compare expected values, allow extra output columns, and check row order whenever the question requires ordering. Under this rule, first-pass SQL accuracy was **15/17 (88.24%)**.

The two remaining failures were **C09 and C14**, both ordering-related. This is a measured weakness: the model does not consistently follow requested sorting, ranking, or tie-break requirements. It is not merely a scorer quirk.

**Scoring rule revised after first scoring pass; original strict score also reported.**

## 2. Evaluation Setup and Provenance

| Component | Configuration |
|---|---|
| Dataset | Olist Brazilian e-commerce |
| Database | `olist_serving.duckdb` |
| SQL engine | DuckDB |
| Primary model | `gemini-2.5-flash` |
| Fallback model | `gemini-3.5-flash-lite` |
| Prompt version | v2 |
| Validation repair attempts | Maximum 2 |
| SQL cache | Disabled during evaluation |
| Execution-error repair experiment | Not performed |
| Benchmark split | 12 development / 12 holdout |

Frozen schema SHA256:

`50145341a9d96c2bad8b02d46569f45430a7155d85a09c3e2c533f6e0d3f7c2f`

Benchmark tag commit:

`87f260f39ccc8c2e7f35f53e9cefdec67dcc836d`

### Freeze caveat

A Git comparison of `challenge-v1-frozen` against `HEAD` showed `eval/day11_challenge/expected_results.json` as a newly added file. Therefore, the tag hash identifies the benchmark freeze commit, but the expected-results file was not included in that tagged commit. This provenance limitation is disclosed; the report does not claim that the expected-results file was frozen in the tag.

## 3. Reference Validation

All 17 SQL reference questions executed successfully against the serving database before scoring:

| Validation | Result |
|---|---:|
| SQL reference questions | 17 |
| Successfully executed | 17 |
| Execution failures | 0 |

## 4. Scoring Rule and Scorer

The original strict scorer required exact output column names and matching row order. It produced **5/17 (29.41%)**.

The final corrected rule was applied consistently to all 17 saved first-pass SQL results:

1. Compare the expected result values, not exact aliases.
2. Allow extra output columns.
3. Require all expected values and rows to match.
4. Check row-by-row order whenever the question explicitly requires ranking, sorting, chronology, or another ordered result.
5. Compare as an unordered row multiset only when order is not part of the requested answer.
6. Do not sort an ordered result to rescue an ordering mismatch.

The final scorer used was **`corrected_order_aware_scorer_v2.py`**. The earlier `assess_semantic_v2.py` scorer used a permissive sorted-row fallback for ordered results and therefore accepted some ordering differences. Its earlier 17/17 result is superseded and should not be reported as the final score.

## 5. Corrected SQL Results

Wilson 95% confidence intervals are reported for the observed proportions.

| Evaluation | Correct | Accuracy | Wilson 95% CI |
|---|---:|---:|---:|
| Original strict score | 5/17 | 29.41% | 13.3%–53.1% |
| Corrected value-based, order-aware | 15/17 | 88.24% | 65.7%–96.7% |
| Development | 9/9 | 100% | 70.1%–100% |
| Holdout | 6/8 | 75.00% | 40.9%–92.9% |

The development and holdout confidence intervals overlap substantially. Given the small sample sizes, the observed 100% versus 75% difference is not strong evidence of a reliable generalization gap and should not be over-interpreted.

### Model-level accuracy

| Model | Correct | Accuracy | Wilson 95% CI |
|---|---:|---:|---:|
| `gemini-2.5-flash` | 11/13 | 84.62% | 57.8%–95.7% |
| `gemini-3.5-flash-lite` | 4/4 | 100% | 51.0%–100% |

These are descriptive results from small, mixed samples. They do not establish that the fallback model is better.

## 6. First-Pass vs After-Repair

| Measure | Result |
|---|---|
| First-pass SQL accuracy under corrected rule | 15/17 (88.24%) |
| After-repair SQL accuracy | Not measured |
| Development first-pass API coverage | 9/9 |
| Holdout first-pass API coverage | 8/12 (as recorded by the runner) |
| Holdout final API coverage | 12/12 |
| Execution-error repair improvement loop | Not performed |
| T04 regression replay | Not performed |

API coverage is not the same as SQL accuracy. The 8/12 holdout first-pass API coverage figure is retained as recorded; all 12 holdout questions eventually received a final evaluation outcome. No post-repair accuracy improvement is claimed.

## 7. Failure Analysis

The corrected scorer identified two failures:

- **C09 — Customer ranking by state:** The generated result did not satisfy the required ordering. Ranking questions need the requested rank order and the appropriate secondary tie-break columns.
- **C14 — State-level cancellation metrics:** The generated result did not satisfy the required ordering for the requested output.

These two cases show that the model sometimes ignores or incompletely implements “sort by”, ranking, and tie-break requirements. This is the main measured SQL weakness from Day 11.

Other value-based mismatches from the first corrected scorer run were accepted because expected values matched while aliases differed or extra columns were present. They should not be confused with the two genuine order-aware failures.

## 8. Manual Behavioral Evaluation

Seven questions were assessed manually rather than through SQL execution:

| ID | Test | Assessment |
|---|---|---|
| C11 | Ambiguous revenue definition | PASS |
| C12 | Ambiguous best-customer definition | PASS |
| C21 | Incorrect customer identifier premise | PASS, with caveat |
| C17 | Ambiguous recent customer activity | PASS |
| C18 | Missing net-profit information | PASS |
| C19 | Missing seller commission information | PASS |
| C20 | Missing customer age information | PASS |

The model asked for clarification on ambiguous revenue, best-customer, and recent-activity requests. It challenged the use of `customer_id` and explained that `customer_unique_id` identifies a person across orders. C21 caveat: its suggested `order_count > 1` condition did not explicitly preserve the non-canceled-order requirement. For unavailable net-profit, commission, and age information, it stated that the documented data did not contain the required fields rather than inventing values.

These are qualitative manual assessments, not automated SQL accuracy results.

## 9. Model Usage and API Reliability

Recorded model usage:

| Split | `gemini-2.5-flash` | `gemini-3.5-flash-lite` |
|---|---:|---:|
| Development | 8 calls | 4 calls |
| Holdout | 6 calls | 6 calls |

The fallback model was used when the primary model encountered quota or rate-limit restrictions. Recorded evaluation summaries showed zero final API errors, zero repair API errors, zero validation rejections, zero SQL execution errors, and zero timeouts.

## 10. Repeat-Customer Metric Decision

The project's primary repeat-customer rate is now:

**2,924 repeat customers / 95,560 eligible customers = 3.06%.**

Definitions:

- **Repeat customer:** a customer with at least two non-canceled orders.
- **Eligible customer:** a customer with at least one non-canceled order.

The previous **3.12%** figure is the legacy all-orders variant. It must be labelled as such and must not be presented as the primary metric or mixed with the 3.06% definition.

## 11. Day 6 Finding 2 — Legacy All-Orders Definition

The existing Day 6 first-order delivery analysis used the legacy all-orders repeat definition. It reported:

- On-time/early first delivery: **3.86%** repeat rate.
- Late first delivery: **2.87%** repeat rate.

Retain these as historical results under the **all-orders definition**. They have not been rerun using the new non-canceled-order definition, so do not present them as directly comparable to the primary 3.06% metric. The conclusion has not yet been revalidated under the new definition.

## 12. Improvement Plan and Limitations

The execution-error repair improvement loop on the tune/development half, with T04 replayed as a regression test, **was not performed**. No improvement from that experiment is claimed.

Day 14 improvement item:

1. Use the tune/development half only.
2. Add explicit prompt instructions for requested ordering and tie-break behavior.
3. Add a SQL check for the required `ORDER BY` when a question requests ranking or sorting.
4. Verify required secondary tie-break columns.
5. Replay T04 as a regression test if the execution-error repair experiment is run.
6. Do not tune against the holdout failures C09 and C14.

Other limitations include the small benchmark size, qualitative manual grading, model/API variability, and the expected-results freeze caveat described above. The corrected scoring rule was applied after the initial strict scoring pass; both scores are reported transparently.

## 13. Final Conclusion

The final corrected first-pass SQL result is **15/17 (88.24%; Wilson 95% CI 65.7%–96.7%)**, compared with the original strict result of **5/17 (29.41%; Wilson 95% CI 13.3%–53.1%)**. Development scored 9/9 and holdout scored 6/8; their confidence intervals overlap substantially.

The key measured weakness is ordering compliance in ranking and sorted-result questions, demonstrated by C09 and C14. The execution-error improvement loop and T04 replay were not performed. The primary repeat-customer metric is **3.06% (2,924 / 95,560)** under the non-canceled-order definition; 3.12% remains a labelled legacy all-orders variant.

**Day 11 evaluation close-out is complete.**

---

**Benchmark tag:** `challenge-v1-frozen`  
**Tag commit:** `87f260f39ccc8c2e7f35f53e9cefdec67dcc836d`  
**Holdout evaluation commit:** `092fc19` — `Complete Day 11 holdout evaluation`

**Key artifacts:**

- `eval/day11_challenge/run_baseline.py`
- `eval/day11_challenge/run_holdout_v2.py`
- `eval/day11_challenge/assess_semantic_v2.py`
- `eval/day11_challenge/corrected_order_aware_scorer_v2.py`
- `eval/day11_challenge/baseline_v2_results.csv`
- `eval/day11_challenge/holdout_v2_results.csv`
- `eval/day11_challenge/corrected_order_aware_scores.csv`
- `eval/day11_challenge/expected_results.json`

**Save this report as:** `docs/EVAL_REPORT_day11.md`
