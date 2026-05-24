# Timetable Generator Architecture Fixes

## 1. Fix the Phantom Feedback Loop (LLM Placebo)

**Problem:** The `Layer1HardConstraintSolver` ignores the dynamically adjusted `priority` field from the LLM Advisor's feedback rules. It uses hardcoded penalties.
**Solution:**
Update `nep_timetable_generator.py` -> `_apply_feedback_constraints()` to read the priority from the rule dynamically and scale the penalty based on it, instead of using hardcoded constants (like `80000`).
```python
# Instead of hardcoding 80000, calculate penalty based on priority
base_penalty = rule.get("priority", 100) * 1000 # Example scaling
terms.append(violation * base_penalty)
```

## 2. Fix the Blind LLM Evaluator (Faculty Overload Detection)

**Problem:** `llm_evaluator.py` slices the data by student group before giving it to the LLM. The LLM only sees the workload for that specific group, making it impossible to detect faculty overload.
**Solution:**
In `jobs.py`, do NOT slice the `candidates` by group before evaluating faculty limits.
1. Extract faculty workload calculations OUT of the LLM prompt.
2. Let python calculate total system-wide faculty workloads for each candidate.
3. Pass this system-wide data as context into the prompt, OR pre-filter candidates before the LLM step if they have gross faculty overload violations.

## 3. Fix State Corruption in Final Reports

**Problem:** `jobs.py` uses `generator.last_solver = l1` inside a loop to generate 3 variants. When `finalize_report` is called on the winning variant (e.g., variant 1), it reads the `last_solver` state which points to variant 3.
**Solution:**
In `jobs.py`:
1. Do not rely on `generator.last_solver`.
2. When creating the 3 candidates, store not just the solution, but a tuple of `(solution, solver_instance)`.
3. When the winner is selected, pass the corresponding `solver_instance` state explicitly into the final reporting step instead of relying on the singleton generator state.

## 4. Fix Bypassed Architecture & Brittle Hacks

**Problem:** `orchestrator.py` manually instantiates `Layer1HardConstraintSolver` to inject `feedback_rules`, bypassing the standard `generate_candidates` and `ThreeLayerTimetableGenerator` pipeline.
**Solution:**
Update `ThreeLayerTimetableGenerator.generate_candidates()` and `generate()` to accept `feedback_rules` as an optional parameter.
Update `orchestrator.py` to call `generator.generate_candidates(..., feedback_rules=accumulated_rules)` instead of directly poking at `Layer1HardConstraintSolver`.

## 5. Fix Fragile LLM Parsing Vulnerabilities

**Problem:** `llm_advisor.py` and `llm_evaluator.py` use brittle Regex to parse JSON, which crashes easily if the LLM hallucinates text.
**Solution:**
1. Upgrade the JSON extraction regex to strictly find the outermost bracket `{` or `[`.
2. Use a fallback block: If `json.loads` fails, attempt to strip markdown code blocks (e.g., ```json) and retry.
3. Add robust error handling in `llm_evaluator.py` so that if parsing truly fails, it doesn't silently vote 0, but instead retries the prompt or logs a loud warning and abstains.

## 6. Fix Hardcoded Critic Scoring Metric

**Problem:** `timetable_critic.py` hardcodes the faculty overload limit to `20`.
**Solution:**
1. Update `analyze_timetable` in `timetable_critic.py` to accept an optional dictionary of `faculty_capacities`.
2. Update `orchestrator.py` to pass the system's actual `FACULTY_TYPE_LIMITS` into the critic.

---
**Status:** Ready for implementation.
