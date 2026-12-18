# Reading the extra diagnostics

This assessment was added after inspecting the pilot. It measures how informative the permitted input actually was.

* At a 25% cap a batch can contain identical estimated gains at the cutoff. Compute an expected score by including every case strictly above the cutoff, assigning the remaining probability uniformly to all tied cases and assigning zero below. Report the number of split ties and the number of affected inspection slots. The primary hash tie-break stays fixed.
* For each case, compare the score of the first choice with the largest measured candidate score. Report differences at 0, 0.1, 0.5 and 1 percentage point tolerances. This maximum is selected with test outcomes. It gives a noisy upper reference and is never a target available to a deployed router.
* A confidence value refers to the restricted A/B/C distribution. For the diagnostic only, call a choice acceptable when it is within 0.5 percentage points of the largest observed score. Plot empirical error at each distinct confidence threshold, keeping equal-confidence cases together. Mean risk weighted by the additional coverage at each step defines the discrete area under this curve. These are case-weighted diagnostics. They do not validate calibrated uncertainty.
* Header checks hold the true task and class of downstream model fixed. Only the explicit hint changes. Equal unseen cases remain in the denominator. The models and routers are fixed, no retraining.
