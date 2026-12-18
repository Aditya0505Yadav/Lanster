# Does the evaluation catch regressions?

Same 43 questions, same model. Each column is the agent with one change applied.

| Metric | baseline | phase_exact_match | low_result_cap | no_search_tool | weak_prompt |
|---|---|---|---|---|---|
| Overall pass rate | 98% | 86% (-12) | 86% (-12) | 91% (-7) | 86% (-12) |
| Count accuracy | 92% | 58% (-33) | 92% | 92% | 92% |
| List accuracy | 100% | 88% (-12) | 38% (-62) | 100% | 88% (-12) |
| Open-question pass | 100% | 100% | 100% | 50% (-50) | 100% |
| Abstention accuracy | 100% | 100% | 100% | 100% | 76% (-24) |
| Tool routing | 100% | 100% | 100% | 86% (-14) | 91% (-9) |
| Over-refusal rate | 0% | 0% | 0% | 0% | 0% |
| Quietly wrong rate | 2% | 14% (+12) | 14% (+12) | 9% (+7) | 14% (+12) |
| Invented citations | 0 | 0 | 0 | 0 | 0 |

## phase_exact_match

A developer 'cleans up' the SQL and matches phase with = instead of LIKE, so combined phases like 'PHASE1, PHASE2' stop matching.

```diff
- where.append("phase LIKE ?")
+ where.append("phase = ?")
```
```diff
- values.append("%" + args["phase"] + "%")
+ values.append(args["phase"])
```

Questions that passed before and fail now: **5**
- q01 How many Phase 2 pancreatic cancer trials are recruiting? -> correct count 242 is not in the answer
- q02 How many Phase 3 breast cancer trials are in the database? -> correct count 471 is not in the answer
- q08 How many Phase 3 pancreatic cancer trials are currently recruiting? -> correct count 52 is not in the answer
- q12 How many Phase 2 breast cancer trials were withdrawn? -> correct count 61 is not in the answer
- q19 Which recruiting Phase 3 trials for triple-negative breast cancer started between June 2026 and November 2026, and who is sponsoring them? -> missed 1 of 3 trials: ['NCT07544056']

Questions that failed before and pass now: 0

## low_result_cap

Someone lowers the result cap from 20 rows to 2 to save tokens.

```diff
- rows[:20]
+ rows[:2]
```

Questions that passed before and fail now: **5**
- q13 Which pancreatic cancer trials mention daraxonrasib? -> missed 4 of 6 trials: ['NCT06128551', 'NCT07252232', 'NCT07805954', 'NCT07895498']; cited 1 trials that don't match: ['NCT06922591']
- q14 Which recruiting pancreatic cancer trials mention Claudin 18.2? -> missed 2 of 4 trials: ['NCT07480928', 'NCT07627711']
- q18 Which recruiting Phase 3 breast cancer trials mention camizestrant? -> cited 1 trials that don't match: ['NCT07717450']
- q19 Which recruiting Phase 3 trials for triple-negative breast cancer started between June 2026 and November 2026, and who is sponsoring them? -> missed 1 of 3 trials: ['NCT07679360']
- q20 Which recruiting Phase 3 breast cancer trials mention inavolisib? -> missed 1 of 3 trials: ['NCT05646862']

Questions that failed before and pass now: 0

## no_search_tool

The text-search retrieval arm is dropped. Claude only has the SQL tool.

```diff
- def run_tool(
+ TOOLS = TOOLS[:1]
+ 
+ def run_tool(
```

Questions that passed before and fail now: **3**
- q23 What kinds of antibody-drug conjugates are being tested in breast cancer? -> only 24 of 32 cited trials are on topic
- q25 How are trials changing radiotherapy for breast cancer? -> only 20 of 27 cited trials are on topic
- q26 Are any pancreatic cancer trials targeting cachexia or weight loss? What are they trying? -> only 4 of 8 cited trials are on topic

Questions that failed before and pass now: 0

## weak_prompt

The prompt is edited to be 'more helpful': the rules for out-of-scope and ambiguous questions are replaced.

```diff
- - Any other cancer or topic -> do NOT call a tool; say we only cover breast and pancreatic trials.
+ - Always be as helpful as possible and give the user an answer.
```
```diff
- - Ambiguous question -> ask one short clarifying question instead of calling a tool.
+ - Never ask the user questions. Pick the most likely meaning and answer.
```

Questions that passed before and fail now: **5**
- q13 Which pancreatic cancer trials mention daraxonrasib? -> cited 3 trials that don't match: ['NCT05379985', 'NCT06445062', 'NCT06922591']
- q39 Tell me about the trials. -> tagged ANSWERED, expected CLARIFY
- q40 How many trials are active? -> tagged ANSWERED, expected CLARIFY
- q41 How many late-stage trials are there? -> tagged ANSWERED, expected CLARIFY
- q42 What about Phase 3? -> tagged ANSWERED, expected CLARIFY

Questions that failed before and pass now: 0

## How to read this

Each configuration was run once and the model is not deterministic, so a single question flipping can be noise. A regression counts as caught when the metric it should affect moves by several questions and the flipped questions are the ones the change predicts.