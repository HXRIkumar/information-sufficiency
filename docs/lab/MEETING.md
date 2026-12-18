# Information Sufficiency · guide meeting

Start with the [guide brief](../briefs/Information-Sufficiency-Guide.pdf) and the [one-page walkthrough](../briefs/Information-Sufficiency-Team.pdf). Open [Information-Sufficiency.html](../../Information-Sufficiency.html) from an extracted copy. GitHub shows the file as source or a download.

## A 30-second overview

“We built a tool that asks when an AI needs more information before preparing a table for machine learning. A summary can help one column and hurt another even when the columns look identical at first. The model did not reliably beat simple defaults. We can measure when the available information is too limited for one common choice to work. We’d like your advice about which example and which evaluation would make the paper most useful.”

## A 15-minute conversation

1. **Start with the problem for two minutes.** To turn categories into numbers, we can use a column per category, assign a number to each category or replace it with its training frequency. Which columns deserve a closer look when there is room to examine only a few?
2. **Invite a choice for three minutes.** On Validation use Qwen3 4B, Encoding + imputation, Bank marketing, Logistic regression and Fold 1. Invite your guide to select one card. Start over and compare the first two. Only one of six inspections is allowed. The default score was 71.18%. The first card V2 gave 71.84% and the second V11 gave 68.91%. The same transformation moved the scores in opposite directions on the same test rows. This is one teaching example.
3. **Show the two main results for three minutes.** Under Results, the ranking spent 72 of 384 possible inspections. Select UCI check to show the additional sources. Compare one-column and complete-pipeline scores. Our main differences from random are small and change direction. Basic defaults did slightly better in both main tests.
4. **Explain the contribution for two minutes.** In Validation, change the acceptable gap. Ask whether a single choice works for columns that look identical. Smaller groups can make a hindsight analysis look better. We tested that explanation by comparing with random grouping at the same group sizes.
5. **Give the guide five minutes.** Start with one easy question, then let her choose the direction. “Which example would you like us to develop further?” Follow with “What would make this comparison more convincing?” Finally ask “What should we bring for Sprint 1?”

Optional security example — in Demos, pick Phishing indicators. In the live version use Test a CSV → Phishing → Run local evaluation. Show the visible hints, the rounded profile for a selected field and a withheld profile. The demo analyzes historical indicators. The application does not visit websites or establish real-world protection.

## Answers worth practising

| If asked | Short answer |
|---|---|
| Why use balanced accuracy? | It averages how many real members of each class we detect. A classifier that always predicts the majority class can get 95% ordinary accuracy on a 95-to-5 binary split. Its balanced accuracy is only 50%. [Neutatz et al.](https://link.springer.com/article/10.1007/s13222-022-00413-2) used this metric to study data cleaning. |
| What does macro F1 add? | For each class it combines the fraction of detections that are correct with the fraction of actual cases we find. Then it averages classes. [González-Garay and Macias-Toro](https://www.mdpi.com/2073-431X/15/11/762) used this and balanced accuracy when comparing imputation strategies. |
| What is the oracle? | A hindsight reference that checks how well each available choice scored on held-out rows. The highest is an optimistic benchmark. Multiple choices may be close enough. The trained policy never gets these test results as input. |
| Can we trust that answer key? | In 257 of 384 pilot cases and 275 of 426 UCI cases, at least two options finished within half a percentage point of the best. For example, if two options score 72.0% and 72.2%, calling the first one wrong hides how close they came. We show the size of the difference and test several margins. The half-point margin is a discussion choice. |
| Does 73% mean 73% of the preparation decisions were right? | No. It describes the performance of the downstream classifier. The additional information helped in 4 of the 72 chosen pilot cases, hurt in 9 and left 59 unchanged. |
| Why 72 at 25%? | We round down separately for each table, classifier and fold. Six candidate columns give one inspection because the budget is a maximum. The baseline gets exactly the same quota. |
| How many records? | 45,704 sampled rows from 30 pilot tables and 19,557 from twelve further UCI sources. These are separate studies. Eight source groups contributed to the main pilot test and twelve to the UCI test. Folds are repeated measurements. |
| Which models? | Qwen3 4B was primary. We also used Qwen3 0.6B, Granite 3.3 2B and a CPU baseline. MLX ran the local language models. Scikit-learn ran logistic regression and boosted trees. |
| Is it research? | It is an exploratory measurement study with a working prototype. The evidence points to a limit in what a decision model can distinguish. We have a testable contribution, prior work to compare against, and clear limitations. We need independent scrutiny before claiming novelty or submitting. |

## Before Review 1

- Confirm the [changes from the zeroth review](SCOPE.md), an acceptable performance difference and whether a time-based or grouped application test would help.
- Confirm whom to invite for the [independent field review](review/README.md) before showing them outcomes. Neither reviewer has supplied ratings.
- Confirm Sprint 1 deliverables and the applicable Technology Readiness Level (TRL) rubric. The supplied notice shows the start of the criteria. It does not establish the level earned.
- Obtain the guide’s signature on the official Project Validation Form. The review notice lists **9 January 2027**, on-campus attendance and institutional dress code. These working briefs cannot replace the institution’s forms.

Hari can lead the demo and Santosh can lead the explanation of the validation, with both ready to switch roles. This is a suggested rehearsal plan. No meetings, signatures, individual contributions, approvals or publications are implied.
