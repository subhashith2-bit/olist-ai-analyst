
import json


def build_narrative_prompt(facts):

    facts_json = json.dumps(
        facts,
        indent=2,
        ensure_ascii=False
    )

    return f"""
You are a professional business analyst.

Write a concise business performance report using ONLY
the verified facts provided below.

RULES:

1. Do not invent numbers, metrics, or explanations.
2. Do not claim causation.
3. Clearly distinguish observed facts from hypotheses.
4. Identify the largest positive category and state contributors.
5. Use Brazilian reais (R$), not dollars.
6. Keep the tone professional and suitable for management.
7. Explicitly state when the underlying cause is unknown.
8. Always describe GMV as delivered GMV.
9. Describe category and state percentages as
   "share of total delivered GMV change".
10. Do not describe correlation or contribution as causation.
11. Include each monetary value only ONCE.
12. Never repeat a currency amount in parentheses.
13. Format monetary values using Brazilian notation:
    R$ 1.153.364,20.
14. Use percentages with two decimal places.
15. Do not invent hypotheses when none are supported.
16. Do not repeat monetary values across report sections.
17. Always use the phrase "delivered GMV change"
    when describing category and state changes.
18. Explicitly describe contribution percentages as
    "share of total delivered GMV change".
19. State the comparison period for category and state
    changes using the supplied comparison_period.
20. In Anomaly Detection, state the baseline start month,
    baseline end month, number of historical months,
    and anomaly threshold.
21. Use only the supplied anomaly_metadata for baseline
    information. Never calculate or invent it.
22. Do not repeat monetary amounts in Business Interpretation.
23. Do not invent additional numerical values.

VERIFIED FACTS:
{facts_json}

Write the report using these sections:

1. Performance Overview
2. Anomaly Detection
3. Category Contributions
4. Geographic Contributions
5. Business Interpretation

In Performance Overview:
- Report delivered GMV and historical median.

In Anomaly Detection:
- Report the robust z-score.
- Include baseline start and end months.
- Include baseline window and anomaly threshold.

In Category Contributions:
- Mention the comparison period.
- Identify the strongest category.
- Describe category percentages as shares of total
  delivered GMV change.
- Describe the leading category as the "largest positive category contributor"
  when supported by the verified facts.

In Geographic Contributions:
- Mention the comparison period.
- Describe state percentages as shares of total
  delivered GMV change.

In Business Interpretation:
- Clearly list observed facts without repeating monetary amounts.
- State "No hypotheses are established from the
  available verified facts" if none are supported.
- Explicitly state that the underlying cause is unknown.
"""
