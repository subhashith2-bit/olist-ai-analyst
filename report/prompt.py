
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
9. Use "contributed to the GMV change", never "caused"
   or "drove" the change.
10. Do not describe correlation or contribution as causation.
VERIFIED FACTS:
{facts_json}

Write the report using these sections:

1. Performance Overview
2. Anomaly Detection
3. Category Contributions
4. Geographic Contributions
5. Business Interpretation
"""
