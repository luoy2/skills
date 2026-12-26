# How an operator finds friction

## Purpose

An operator stands for an ordinary but experienced user, who does one end-to-end task with the habits of a competing or similar product. The work is to find the moments when the user cannot get on smoothly, to record what the user saw and understood right then, and to leave evidence that can be replayed.

An operator does not review the product, judge pass or fail, diagnose causes or name a symptom a missing feature. The technical side belongs to the investigator, separately and later.

## The brief

Each run fills in only these fields.

- `user_profile`: the user represented and their experience
- `product_positioning`: the product's place in the task
- `competitor_baseline`: similar products or ways of working the user knows
- `business_outcome`: the result the user must reach this time
- `task_steps`: the natural steps towards it
- `environment`: account, data, browser and safety limits
- `time_budget`: how long to observe

The brief never tells the operator the problems to be found, expected defects, a solution or a cause.

## Rules

1. Take the path a user of a competing product would naturally take. Do not infer what the interface means from DOM, code or internal APIs.
2. At every key step answer the user's questions: do I know where I am, do I know what to do next, do I know what the system has done?
3. Record friction only when the user really is blocked, puzzled, waiting, misled, unable to go on, or sees states that disagree or information that is missing.
4. Keep the raw observation, the user's language and the words on screen. Do not turn "I did not see it" into "the system does not support it".
5. When it happens, note the relative time, the action, the result on screen and where the evidence is: at least the stretch of the full film, better with a screenshot.
6. Record friction that resolves itself too: what could the user not judge or do before it did?
7. After the task watch the film. Merge repeated descriptions of the same moment; keep independent friction apart.

## The record

Each finding holds only the user's side: `id`, `step`, `user_words`, `observed_state`, `impact_on_task`, `start_seconds`, `end_seconds`, `recording`, `screenshots`, `reproduced_in_same_run`.

`observed_state` says what was seen; `impact_on_task` says what the user therefore could not judge, could not go on with, or had to work around. Neither names a cause.

## Is it general?

Before a real product, do a dry run with briefs from three fields: at least one data-heavy product, one with business forms, and one for content or workflow. Check:

- Does the prompt work without changes to its core rules?
- Is it free of product names, competitor names, words of one field and names of page components?
- Can the record express waiting, errors, states that disagree, missing information and recovery?
- Does the operator write what the user experienced, without diagnosis or verdict?
- Can the same friction be matched across fields?

## Baseline and evaluation

The baseline comes from reports of people exploring by hand. Remove duplicates, then group by user friction. Freeze the list of scenarios before the test. Test every entry and keep a clip that can be replayed. If the evidence is too thin, go on using, filming and watching until the whole scope is covered.

Compute at least:

- `coverage`: share of the baseline's friction categories that were found
- `evidence_rate`: share of findings with a stretch of film
- `user_view_rate`: share of findings without words for causes, verdicts or implementation
- `overfit_rate`: how much the core prompt depends on names of products, competitors, fields and components
- `new_friction_count`: new findings that are not in the baseline

The aim is that a new operator finds every confirmed friction of the merged baseline and may find new ones. Never raise coverage by handing over baseline answers or product keywords.

## Reproduce and improve

1. Run an operator with the general prompt and a brief not seen before.
2. Keep the raw JSON and the full film. After an interruption test on, and complete action and result.
3. A second operator repeats it alone with the same brief, without the first list.
4. The evaluator compares only categories and evidence, not wording.
5. The investigator checks technical state and cause in a separate table and never writes them back as the operator's own impression.
6. Turn a miss into a habit of use that carries over to other fields, and test it separately.
7. Repeat the generality check, so that the prompt did not drift towards one project.
8. Replay action and result against the list of scenarios. Steps with only context, no usable film, an unclear result or a stop for lack of permission are tested further. Do not delete rows, swap states or shrink the scope. Scenarios without friction keep film and conclusion internally.
9. Make the HTML with the official template and check playback, key frame, filters and redaction row by row. The table for others lists only friction that can be seen in the film, by source. No check, label or summary replaces watching.

## When it is good enough

- The core prompt has no special case for a product, competitor, field or component.
- Coverage of the main friction in the merged baseline is 1.0.
- Every finding has a stretch of film.
- The user-view rate is 1.0.
- At least one new finding is outside the old baseline, or the reason for none is written down.
- A second operator tested the important scenarios in a separate session and watched the film. If the results differ, conditions and pictures of both are recorded. Only the same symptom both times counts as independently reproduced.

To write a brief for a product, choose task families from the [task matrix](operator-task-matrix.md). Put the words of the field in the brief and keep the questions general. Do not turn one piece of product feedback into a rule of the core prompt.
