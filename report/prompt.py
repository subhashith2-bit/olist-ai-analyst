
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
4. Mention the strongest category and state contributors.
5. Use Brazilian reais (R$), not dollars.
6. Keep the tone professional and suitable for management.
7. Explicitly state when the underlying cause is unknown.
8. Always describe GMV as delivered GMV.
9. Describe category and state percentages as
   "share of total GMV change".
10. Do not describe correlation or contribution as causation.
11. Include each monetary value only ONCE.
12. Never repeat a currency amount in parentheses.
13. Format monetary values using Brazilian notation:
    R$ 1.153.364,20.
14. Use percentages with two decimal places.
15. Do not invent hypotheses when none are supported
    by the verified facts.

VERIFIED FACTS:
{facts_json}

Write the report using these sections:

1. Performance Overview
2. Anomaly Detection
3. Category Contributions
4. Geographic Contributions
5. Business Interpretation

In Business Interpretation:
- Clearly list the observed facts.
- State "No hypotheses are established from the
  available verified facts" if none are supported.
- Explicitly state that the underlying cause is unknown.
"""