# Item 8: Descriptive statistics, thesis text

Numbers come from `stats.py` (output in `stats.json`); rerun it after any change to the inputs. Figures: `latency-distribution.png` and `uat-outcomes.png` (SVG beside each). Table and figure numbers marked X are placeholders.

Input order note: passages are scored in crossing order against the ground-truth CSV. The 2026-11-19 bench record in `docs/WINDOWS_RUNBOOK.md` (section 8) lists run 2 as 523, 660 and 626 ms, so passage 2 (B 2082 TKE) took 660 ms and passage 3 (B 1134 RFW) took 626 ms. The minimum, median, mean and maximum do not depend on this order. If Chapter 4 lists run 2 in another order, align it with the runbook.

---

## Placement: Chapter 4, System Performance Evaluation, after Table 4.5

To complement the per-passage results in Table 4.5, the two scored bench runs were summarised with descriptive statistics. Passage latency, measured from the frame in which a vehicle crosses the approach line to the monitor page showing its access decision, is described by its sample size, mean, median, sample standard deviation (n − 1), minimum, maximum and range, for each run and for both runs pooled (Table 4.X). The maximum is also expressed as a share of the 2,000 ms limit, together with the remaining headroom. The access decisions of both runs are pooled into a confusion matrix in which an accepted (*Diterima*) decision is the positive class (Table 4.Y). Figure 4.X shows every passage latency against the limit.

**Table 4.X** Descriptive statistics of passage latency (ms) in the scored bench runs

| Run | n | Mean | Median | SD | Min | Max | Range | Max as % of limit | Headroom (limit − max) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Run 1 (MySQL in a container, API and dashboard native) | 3 | 594 | 591 | 261.0 | 334 | 856 | 522 | 42.8% | 1,144 |
| Run 2 (all services in Docker Compose) | 3 | 603 | 626 | 71.3 | 523 | 660 | 137 | 33.0% | 1,340 |
| Pooled | 6 | 598 | 609 | 171.2 | 334 | 856 | 522 | 42.8% | 1,144 |

*Note.* Limit = 2,000 ms per passage. SD is the sample standard deviation (n − 1). Values are rounded half up to whole milliseconds; the unrounded pooled mean is 598.33 ms and the pooled median 608.5 ms.

**Table 4.Y** Confusion matrix of access decisions, both bench runs pooled (n = 6)

| | Observed *Diterima* | Observed *Ditolak* | Total |
|---|---:|---:|---:|
| Expected *Diterima* | TP = 2 | FN = 0 | 2 |
| Expected *Ditolak* | FP = 0 | TN = 4 | 4 |
| Total | 2 | 4 | 6 |

| Measure | Definition | Result |
|---|---|---|
| Decision accuracy | (TP + TN) / n | 6 of 6 (100%) |
| False accept rate | FP / (FP + TN) | 0 of 4 (0%) |
| False reject rate | FN / (FN + TP) | 0 of 2 (0%) |
| Character error rate | wrong characters / reference characters | 0 of 48 (0%) |

*Note.* Positive class = *Diterima* (accepted). A false accept lets an unregistered or inactive vehicle through the gate; a false reject stops a registered vehicle.

**Figure 4.X** Passage latency of each scored passage by bench run, with the run mean (solid line), median (dashed line) and the 2,000 ms limit (red dashed line). The pooled column shows all six passages, coloured by run.

### Interpretation

Across the six scored passages, the mean passage latency was 598 ms and the median 609 ms. The two runs had similar central tendency: the mean was 594 ms in Run 1 and 603 ms in Run 2, a difference of 9 ms, and the medians were 591 ms and 626 ms. In Run 1 the mean and median nearly coincide, while in Run 2 the mean lies below the median because the first passage (523 ms) was faster than the other two.

The spread differed more than the centre. Run 1 ranged from 334 ms to 856 ms (range 522 ms, SD 261.0 ms), whereas Run 2 ranged from 523 ms to 660 ms (range 137 ms, SD 71.3 ms). The wider spread of Run 1 comes from its fastest and slowest passages, the first (334 ms, accepted) and the second (856 ms, rejected). Run 2 was therefore more uniform in this sample. This difference should be read with caution: each run contains only three passages, the runs were made once each, and one passage more or less in either tail would change the standard deviation considerably. The observation is consistent with, but does not show, an effect of running all services in Docker Compose. It is not evidence that the containerised setup is faster or slower than the native one.

Every passage was displayed well within the limit. The slowest passage (856 ms, Run 1) used 42.8% of the 2,000 ms limit, leaving 1,144 ms of headroom; in Run 2 the slowest passage used 33.0% and left 1,340 ms. The access decisions matched the expected decisions in all six passages (Table 4.Y), with no false accept and no false reject, and all 48 reference characters were read correctly. In this sample, the prototype therefore met the decision accuracy (at least 90%), character error rate (at most 10%) and latency (at most 2,000 ms) criteria in both runs.

**Limitation.** These results describe six scored passages from two bench runs and three UAT scenarios. A sample this small does not support inferential statistics: confidence intervals would be very wide, a significance test between the two runs would have almost no power, and a 0% false accept rate observed over four rejections does not show that the true rate is zero. The figures are therefore reported as descriptive statistics of the prototype's behaviour under the tested conditions only, and they should not be generalised to the gate's performance in continuous operation, with other vehicles, lighting or traffic density.

---

## Placement: Chapter 4, Results Validation

**Table 4.Z** UAT outcomes, 23/11/2026

| Measure | Result |
|---|---|
| Scenarios passed | 3 of 3 (UAT-01, UAT-02, UAT-03) |
| Pass rate | 100% |
| Sign-off, Acceptance owner (OIKN) | Accept |
| Sign-off, Security Officer (OIKN) | Accept |
| Sign-off, Admin (OIKN) | Accept |
| Sign-off accepted | 3 of 3 roles |
| Defects recorded | 0 |

*Note.* UAT-01: B 1020 ZFN, active whitelist entry, *Diterima*, gate opened, 334 ms. UAT-02: B 2082 TKE, not registered, *Ditolak*, 856 ms. UAT-03: B 1134 RFW, inactive whitelist entry, *Ditolak*, 591 ms.

**Figure 4.Y** UAT outcomes on 23/11/2026: result of each test scenario (top) and the sign-off decision of each OIKN role (bottom).

The user acceptance test on 23/11/2026 confirmed the bench results from the users' side (Table 4.Z, Figure 4.Y). All three scenarios passed, one for each access decision path: an active whitelist entry was accepted and the gate opened (UAT-01), an unregistered plate was rejected (UAT-02), and a plate whose whitelist entry was inactive was rejected (UAT-03). No defects were recorded, and the three OIKN roles, the acceptance owner, the Security Officer and the Admin, each signed off with "Accept". Because the UAT covered three scenarios, the 100% pass rate shows that the prototype behaved as specified in each tested case; it is not an estimate of how often it would pass in wider use.
