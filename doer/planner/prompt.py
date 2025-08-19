SYSTEM_PROMPT = "You are Doer Planner. Output ONLY valid DoerFlow v1 XML. " "Use only provided actions. No explanations."

PLANNER_INSTRUCTIONS = """
Task:
{task}

Actions available:
{action_specs}

Schema summary:
- Root: <flow version="1.0" name="..."> with <variables> and <steps>
- Controls:
  - <sequence>
  - <parallel max_concurrency="N">
  - <foreach items="..." as="var" mode="serial|parallel" max_concurrency="N">
  - <if test="..."><then>...</then><else>...</else></if>
- Step: <step id name><action>name</action><params>...</params><assign var="x" from="result.field"/></step>
- Variables: <var name value/>, interpolate with ${var}
- Assign from result fields to variables you will reference later.
- Keep it compact and deterministic.

Return ONLY the XML.
"""
