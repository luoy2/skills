# The operator's brief

## Short questions at the start, for the coordinator

Read what there is and write one sentence: who, with which habits, in which environment, does which task, and stops where. If you can write it clearly, start. The table gives the order for choosing a question; do not ask them all. Ask in the user's language.

| Which fork is worth a question | A way to ask that can simply be accepted |
| --- | --- |
| The same entry leads to different results | Shall this round end with "save, open again and see the change"? That shows whether a user can leave and come back. |
| Two kinds of users would take different paths | I suggest a practised user who handles many records a day. Is that right? They usually switch from record to record. |
| The goal needs a choice of environment or limits | I suggest the existing test space, up to the preview. Is that right? It shows everything and sends nothing out. |

1. Ask only independent questions in one round, two at most in the first. If the end point decides the role, ask for the end point first. With a form, put independent questions in one, the recommended option first, free text allowed. In plain text, one sentence per question that can be answered with "as recommended" or an alternative.
2. After the answer judge again and drop forks it settled. Follow up once, only for a dependency that matters, three questions in total. Put the answers into one sentence of scope and go on without another confirmation. If the user leaves it to you, choose the smallest scope that is permitted and can be undone.
3. Find out facts such as entry points, visible features and project settings yourself. If no competitor is named, use the common habits of similar products. Time, number of people and report format stay as agreed. If a necessary access is missing, do the independent part and name the obstacle separately. A recommended answer never replaces real permission.
4. Before the handover take out earlier answers, criteria and suggestive wording. If the user says "the total does not seem to refresh", the task can read "save a record, go back to the list and find it". Do not tell the operator to watch the total.

## Filling in the brief

The coordinator first fixes one end-to-end task. Put only the seven values below into the [operator prompt](operator-prompt.md). Write them in the language the represented user speaks. Give both operators the same goal and limits, and let each choose the path.

| Field | What it holds | Example |
| --- | --- | --- |
| `user_profile` | who, experience, how often | a content editor who sorts drafts every day |
| `product_positioning` | the step of work the product is used for | the team's tool for editing and review before delivery |
| `competitor_baseline` | similar tools they know, natural habits | used to editing in shared documents, closes the tab and finds the draft again in the list |
| `business_outcome` | the final result the user can check | open the draft again from the list and see the change |
| `task_steps` | start, natural actions, end, and the guide below | find your draft, change the title, preview it, open it again |
| `environment` | entry, environment, role, permitted writing, stopping point | test space; change only your own temporary draft; do not publish or notify |
| `time_budget` | active time without preparation | 5 minutes each |

## Guide to the controls

Prepare a neutral quick reference and add it to `task_steps`. One action per line, with its visible control and its limit. Say only what the user can do, without earlier feedback, hidden diagnosis, known traps, what is judged, or one right order. If a control cannot be verified, do not make one up.

| Area and visible control | Action | Needs | What the user can see | Limit |
| --- | --- | --- | --- | --- |
| Search field of the draft list | type part of a title | being in the test space | matching entries in the list | read-only |
| Title of your own draft | change and save the title | the right to edit this test draft | title and saved state | temporary draft only |
| Preview in the editor | open the preview, go back to the list | an open draft | the preview and the list | not published |

The coordinator separately keeps version, time window, time zone, scenario IDs, evidence needed and sources. The examples only show how to write it; replace them with this product's real content.
