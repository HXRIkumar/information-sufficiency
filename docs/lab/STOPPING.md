# Spending less than the cap

This check was decided after noticing negative predicted gains among the Qwen 4B inspections. It is an exploratory response to a failure mode. The main result always fills its fixed quota.

Use the fitted ranking and original hash tie-break. At any cap, inspect only the prefix of permitted columns whose expected benefit is strictly greater than zero. Zero means no modeled improvement over leaving the first decision unchanged. Report the comparison with the expected accuracy of choosing the same number uniformly within each batch, using the retained number as fixed. Show the paired effect versus schema alone and versus defaults, actual counts, calls and input tokens. Never credit an agent for improving over random when both used zero inspections. Keep costs even if the later fallback screen declines a proposed change. This is an analysis of the existing policy scores. No new threshold is optimized.

In the interactive CSV flow, use this as an optional execution mode. The initial setting remains the original fixed quota. The primary report and the precomputed examples preserve the initial setting.
