# Findings
 
## Scope
 
This submission focuses on the Obajana plant, which is among the largest cement facilities in Africa and the most publicly documented of Dangote Cement's Nigerian operations. Obajana is a deliberate choice rather than a default one. Dangote Cement deployed GE's Asset Performance Management platform at Obajana in 2019, but that system was installed on power generation assets, specifically the gas turbines and their associated generators and gearboxes. The plant's process equipment was not covered, which means the most production critical machinery at Obajana still runs on threshold alarms and reactive scheduling.
 
Within Obajana, we scope to two asset classes: the primary crushers and the raw mills. Both fail predominantly through bearing wear, gearbox degradation, and drive motor overload, which are progressive failure modes that leave a measurable signature in vibration, rotational speed, and motor current before a breakdown occurs. This makes them the assets where an early warning system can realistically buy a maintenance team useful lead time.
 
We explicitly exclude kilns, coal mills, cement mills, and packing equipment from this analysis. Kilns fail primarily through thermal and refractory mechanisms that behave differently from bearing wear and would require shell temperature scanner data that is not available to us. Packing equipment carries a lower consequence of failure and does not justify the same modelling effort. We consider a narrow, well understood scope more defensible than broad coverage at shallow depth, and the framework we propose is designed to extend to the remaining asset classes once validated.
 
Finally, we note that no Dangote Cement operational data was provided or used. Our risk scoring model is developed and validated on a publicly available industrial predictive maintenance dataset covering one hundred machines over a full year of hourly sensor readings, error logs, and maintenance history. We treat this as a structural analogue for DCP's existing DCS historian and CMMS records rather than as a substitute for them. The assumptions underlying that analogy, and the conditions under which it would break down, are documented in our statement of assumptions and data limitations.
 
---
 
## Phase 1: Understanding the data
 
### 1. Data dictionary
 
The dataset comprises five tables covering one hundred machines over the calendar year 2015.
 
| Table | Rows | Columns | Type |
|---|---|---|---|
| PdM_telemetry | 876,100 | datetime, machineID, volt, rotate, pressure, vibration | Sampled stream |
| PdM_errors | 3,919 | datetime, machineID, errorID | Event log |
| PdM_maint | 3,286 | datetime, machineID, comp | Event log |
| PdM_failures | 761 | datetime, machineID, failure | Event log |
| PdM_machines | 100 | machineID, model, age | Static reference |
 
### 2. How the tables relate
 
`PdM_machines` joins on `machineID` alone. It holds one row per machine and nothing in it changes over time.
 
The remaining four tables join on a composite key of `machineID` and `datetime` together. Neither column identifies a row on its own. Machine 47 appears 8,761 times in telemetry, once per hour of the year, so `machineID` alone returns the whole year. The timestamp is required to isolate a specific observation.
 
The `datetime` column must be parsed as a datetime type on load rather than left as a string. String comparison and subtraction do not behave correctly on timestamps, and every time based feature constructed later depends on this being done properly at the point of loading.
 
### 3. Three kinds of table, and why it matters
 
The five tables fall into three structurally different categories, and conflating them is the most common technical error in this kind of analysis.
 
**Telemetry is a sampled stream.** Its 876,100 rows are exactly 100 machines multiplied by 8,761 hours. A reading is recorded every hour for every machine whether or not anything of interest occurred. The clock drives the recording.
 
**Errors, maintenance and failures are event logs.** Their row counts, 3,919 and 3,286 and 761, cannot be derived from any combination of machines and hours, because they are not on a clock. A row exists only when something happened. They are sparse and irregular.
 
**Machines is a static reference.** Model and age do not vary hour to hour, so storing them once per machine rather than 8,761 times is the correct design.
 
The practical consequence is that an event log cannot be joined directly onto a sampled stream. An error thrown at 14:23 has no corresponding telemetry row, because telemetry records only on the hour. Before errors can be used as a model input at all, they must be converted from events into a quantity that lives on telemetry's clock, for example a count of errors within a trailing window. This conversion is a required step, not an optional refinement.
 
### 4. Finding: three quarters of replacements are preventive
 
Of the 3,286 component replacements recorded, 761 were failures. Failures are therefore a strict subset of replacements, accounting for 23.2 percent of them.
 
The remaining 76.8 percent are components removed before they broke, whether on a fixed schedule, during a planned shutdown, or following an inspection. This establishes that the fleet already operates a substantial preventive maintenance programme. Roughly three parts in four come out before failure.
 
Preventive maintenance is not absent here. It is present, it is expensive, and 761 components still failed in spite of it.
 
### 5. Finding: the schedule is flat, the failures are not
 
Comparing the two distributions as percentages of their own totals reveals the central diagnostic insight of this phase.
 
| Component | Share of failures | Share of replacements |
|---|---|---|
| comp1 | 25.2% | 24.5% |
| comp2 | 34.0% | 26.3% |
| comp3 | 17.2% | 24.6% |
| comp4 | 23.5% | 24.7% |
 
Replacements are almost perfectly uniform. Every component receives approximately one quarter of all maintenance activity. Failures are not uniform at all. Component 2 accounts for slightly over a third of failures, while component 3 accounts for barely a sixth.
 
The maintenance schedule treats all four components identically. The components do not behave identically.
 
This produces failure in two directions simultaneously. Component 2 is **under maintained**: it wears faster than the replacement rotation accounts for, so it breaks before its scheduled turn arrives. Component 3 is **over maintained**: it receives replacement at a rate comparable to component 2 while failing at half the frequency, meaning a meaningful proportion of those replacements remove serviceable parts.
 
A fixed interval regime cannot distinguish between these two cases, because it is not measuring the condition of the component. It is measuring the calendar.
 
This is the argument for condition based maintenance stated in a single observation, and it is recoverable from two frequency counts.

![Failure share against replacement share, by component](figures/fig_failures_vs_replacements.png)

*Figure 1. Replacement effort is spread almost evenly across the four components while failures concentrate on component 2 and spare component 3.*
 
### 6. Finding: telemetry cannot describe the machine, only its behaviour
 
Telemetry reports what a machine is doing at a given hour. It carries no memory and no context. No quantity of telemetry rows will reveal how old a machine is, because age was never measured by a sensor.
 
`PdM_machines` supplies the identity of the asset independent of its current behaviour, and this unlocks two questions telemetry alone forbids.
 
The first is whether an identical reading carries an identical meaning across the fleet. A vibration reading of 45 on a two year old machine of one model may sit within its normal operating envelope, while the same reading on an eighteen year old machine of another model may indicate developing damage. Without model and age, a risk model is compelled to treat the two as equivalent.
 
The second is whether risk is distributed evenly across the fleet. If older machines fail disproportionately, that is a fleet strategy finding, and it is recoverable from a hundred row table rather than from 876,100.
 
Stated generally: telemetry describes variation **within a machine, over time**. The machines table describes variation **across machines, at a point in time**. A credible risk model requires both. One detects an asset drifting away from its own baseline. The other establishes whether that baseline was ever appropriate.
 
---

## Phase 2: Failure patterns across the fleet

### 7. Finding: failure is rare, which disqualifies accuracy as a metric

Labelling the 24 hours preceding each failure as the early-warning window yields approximately 761 × 24 = 18,264 positive machine-hours out of 876,100 in total, a positive rate of 2.08 percent. Only one machine-hour in 48 precedes a failure.

The consequence is that a model predicting "no failure" for every hour of the year would be right roughly 98 percent of the time while issuing no useful warning whatsoever. Accuracy is therefore uninformative for this problem. We evaluate instead on precision (of the alarms raised, how many were real) and recall (of the real failures, how many were caught), and we treat the width of the warning window itself as a tunable operating decision rather than a fixed constant. Two failures on the same machine occurring closer together than the window width would cause their windows to overlap, so this multiplication slightly overstates the true positive count; exact labelling is performed event by event in the modelling phase.

### 8. Finding: the failure rate roughly doubles in the older fleet

Normalising failure counts by the number of machines at each age reveals a regime change rather than a smooth trend. Machines aged 0 to 12 years fail at roughly 4 to 6 failures per machine over the year. Machines aged 14 to 20 fail at roughly 8 to 10. The older fleet fails at approximately twice the rate of the younger fleet.

Two implications follow. Age belongs in the risk score as a feature. And inspection frequency should be tiered by fleet vintage rather than applied uniformly, since the same maintenance budget buys more avoided failures when weighted toward older assets. A caveat applies: some individual ages contain few machines, so single-age bars should not be over-read; the finding rests on the contrast between the two age bands, not on any one bar.

### 9. Finding: reliability differs twofold by machine model

Raw failure counts make model3 and model4 appear the most failure-prone, but this is an artefact of fleet composition: there are 35 model3 and 32 model4 machines against 16 model1 and 17 model2. Normalised per machine, the ranking inverts.

| Model | Machines | Failures per machine |
|---|---|---|
| model1 | 16 | 11.8 |
| model2 | 17 | 9.9 |
| model3 | 35 | 6.3 |
| model4 | 32 | 5.7 |

Model1 machines fail at roughly twice the rate of model4 machines. The methodological point is worth stating because it recurs throughout industrial data: raw counts across groups of unequal size always flatter the small groups and indict the large ones. Every comparison in this document is normalised for exposure.

### 10. Finding: component 3 failure risk is model-specific, and preventive effort is misallocated accordingly

Cross-tabulating failures against machine model, with each failure carrying the model of its own machine, shows that all 131 component-3 failures occur on model1 (68) and model2 (63). Component 3 has never failed on a model3 or model4 machine.

This is not because those machines lack the component or leave it untouched. The maintenance log records component 3 being replaced 293 times on model3 machines and 260 times on model4 machines — 553 preventive replacements of a component with no recorded failure on those models across the entire observation period. Meanwhile component 3 is the single largest failure category on models 1 and 2.

The implication for policy is direct. A fixed rotation spends parts, labour and downtime replacing a component where it does not fail, while the same component drives failures elsewhere in the fleet. A risk-based policy reallocates that effort by model. This sharpens the Phase 1 finding: the schedule is not merely flat across components, it is flat across machine types whose risk profiles differ materially.

### 11. Finding: component 2 under-maintenance is fleet-wide, not model-specific

The same cross-tabulation shows component 2 failures distributed across models roughly in proportion to fleet composition. Unlike component 3, its elevated failure share is not explained by any subset of machines. Component 2 wears faster than the uniform rotation accounts for everywhere in the fleet, which makes it the natural first target for condition-based replacement and the primary subject of the drift analysis that follows.

### 12. Eligible events for the pre-failure drift analysis

A failure is a usable exhibit for degradation analysis only if the component was left undisturbed long enough beforehand for wear to accumulate visibly. We define a clean event as a failure preceded by 60 days containing no replacement of the same component on the same machine — checked against the full maintenance log, since a preventive replacement resets wear exactly as a failure replacement does — with the window falling entirely inside the telemetry period.

Of 259 component-2 failures, 70 satisfy this definition. These constitute the candidate pool for the drift exhibits in the next phase. An earlier per-machine calculation of failure-to-failure gaps was discarded: it counted machines rather than events, ignored preventive replacements, and excluded machines with a single failure, all of which the event-level definition corrects.

### 13. Finding: degradation is visible before failure, and a recovery in the signal does not mean the component has recovered

For each clean event we plotted the rotation sensor across the full 60 day window with a 24 hour rolling mean laid over the raw hourly readings and the failure moment marked. We examined the first ten clean events in this way, covering machines 1, 2, 4, 8, 9, 11 and 14. All ten showed the same terminal signature. Rotation holds a stable baseline near 450 for weeks, then falls to roughly 360 to 375 in the final days, at which point the component fails.

![Machine 1, rotation over the 60 days before its component 2 failure](figures/fig_machine1_drift.png)

*Figure 2. A representative clean event. The rolling mean holds its baseline for eight weeks and collapses in the final days before failure.*

The consistency of both the baseline and the failure level across machines means even a simple sustained threshold on the smoothed signal would have flagged all ten cases. We treat that rule as the baseline any model must beat, since a model that cannot outperform it does not justify its own complexity.

Three qualifications matter, and each was found in the charts rather than assumed.

First, the raw hourly signal dips below 350 routinely during healthy operation. An alarm set on raw readings would either fire constantly or be set so loose it fires only after the collapse. The warning lives in the smoothed trend, not in individual readings, which is an argument against the single reading threshold alarms that plants commonly run.

Second, dips in the smoothed signal sometimes recover. On machine 2 the recoveries coincided with replacements of other components. On machine 4 in July the signal fell to roughly 310, climbed back to 475 with no intervention recorded of any kind, and the component failed three days later. A monitoring rule that stands down when the reading returns to normal would have cancelled its warning at exactly the wrong moment. Wear does not reverse. Readings sometimes do. Risk must therefore be scored cumulatively, staying elevated after distress until a replacement actually occurs.

Third, the comparison that gives the drift its meaning is against a machine where nothing went wrong. The figure below shows machine 1 in its final 60 days above machine 6, one of only two machines in the fleet with no recorded failure all year, over the same calendar window and the same axis. Machine 6 also dips in early March. Its logs show why: component 2 was replaced preventively on 4 March, after errors on 27 February and 3 March. The signal recovered because someone intervened in time. The two panels are the same story with two endings, a decline that ended in breakdown and a decline that was caught. The purpose of an early warning system is to turn the first kind of ending into the second.

![Machine 1 failing above, machine 6 healthy below, same period and same axis](figures/fig_drift_vs_healthy.png)

*Figure 3. Same sensor, same 60 days, same scale. The top machine declined and failed. The bottom machine showed the same early distress and was saved by a timely replacement.*

A caution on the ten for ten result. This dataset is simulated, and simulated degradation is tidier than a real mill's. We expect real plant data to show a lower, though still substantial, fraction of failures with visible warning, and we state that expectation rather than let a perfect score imply a perfect world.

### 14. Finding: error frequency rises nearly eightfold in the final 48 hours, and almost every failure gives at least one warning

The error log is sparse. Across the year the fleet produced 3,919 errors over 876,100 machine hours, a baseline rate of 0.45 percent per machine hour, roughly one error per machine every nine days.

Inside the 48 hours before each of the 761 failures the picture changes. Counting errors on the failing machine in that window, with events logged at the failure timestamp itself excluded since they are the failure's own paperwork rather than a warning of it, gives a rate of 3.40 percent per machine hour. That is a lift of 7.6 over baseline. A machine approaching failure produces errors at nearly eight times its normal rate.

The lift measures how loud the warning is. A separate question is how often there is a warning at all, since a high average could come from a few machines producing bursts while most fail silently. Of the 761 failures, 98 percent had at least one error within the prior 48 hours. Only around two percent of failures gave no error warning of any kind.

Three consequences follow. Error counts within a trailing window earn a place in the risk model as a feature, on measured evidence rather than convention. An error burst joins sensor drift as a second independent trigger in the escalation logic, which matters because two unrelated signals agreeing is stronger grounds for action than either alone. And the two percent of silent failures set a ceiling that must be stated plainly: no error based alert can catch a failure that produces no errors, which is why routine inspection remains in the operating concept rather than being replaced by it.

The same caution applies here as to the drift result. A 98 percent coverage figure reflects the tidiness of simulated data. In a real plant the error log is noisier and less complete, and the framework is designed so that its value does not depend on coverage this high.

---

## Phase 3: From findings to a feature table

### 15. How the evidence became model inputs

Every finding above was converted into a column of a single modelling table: 292,000 machine-hours on a 3 hour grid, 35 columns, built so that each feature traces back to a numbered finding rather than to convention.

The drift result in section 13 became sixteen rolling features, a 24 hour mean, a 24 hour standard deviation, a 72 hour mean and a drift term for each of the four sensors, where drift is the short mean minus the long mean and captures a signal pulling away from its own baseline. The error result in section 14 became trailing 24 and 48 hour error counts, after converting the sparse event log onto the telemetry clock as section 3 said would be required. The undisturbed-component result in section 12 became four columns measuring hours since each component was last replaced, computed with a strictly backward-looking join so that no row can see a future replacement. The age and model results in sections 8 and 9 entered as static features.

Two available columns were deliberately withheld from the model. The machine identifier is a name tag rather than a measurement, and a model allowed to see it would memorise which machines happened to fail this year instead of learning what failing machines look like, knowledge that dies on contact with a machine it has never met. The timestamp was withheld for the same reason applied to the calendar. Both remain in the table as identifiers for splitting and inspection.

Every feature obeys one rule throughout: at any given hour, a feature may use only information from before that hour. The single forward-looking column is the label itself, which marks whether any component on the machine fails within the following 48 hours. Labelled event by event across the 761 failures, this yields 11,320 positive machine-hours, a rate of 3.88 percent, consistent with the arithmetic in section 7 once overlapping windows and edge truncation are accounted for.

---

## Phase 4: The model, its baseline, and what warning time costs

### 16. The evaluation design

The table was split by time, training on January through September and testing on October through December. A random split would scatter each machine's timeline across both sides and let the model be examined on declines it had already seen during training, inflating every score invisibly. The time split reproduces the deployment reality: learn from the past, predict a future never touched. Label rates on the two sides, 3.96 and 3.60 percent, confirm the test period is neither easier nor harder than training, only later.

### 17. Finding: the simple threshold rule is real but weak

Section 13 committed us to a baseline: a one line rule any plant could implement in its alarm system this afternoon, alarm whenever the 24 hour smoothed rotation falls below 400. Scored on the test months, the rule reaches 29.9 percent precision and 32.7 percent recall. It catches one third of dangerous hours, and seven of every ten alarms it raises are false, 2,046 false callouts in three months across a hundred machines.

The weakness has a structural cause the rule cannot escape. Rotation is one component's signature, while failures arrive through four. A single sensor threshold is blind to the other three failure paths, and no amount of threshold tuning changes that. This is the quantified version of the alarm fatigue that fixed thresholds produce in real plants.

### 18. Finding: the multi-signal model catches nearly everything the rule misses

A gradient boosted classifier was trained on the 31 permitted features, with class weighting so that the rare positive hours carry weight against the 96 percent of calm ones. On the untouched test months it scores a precision-recall area of 0.958 against a chance floor of 0.036.

Converted into the baseline's own currency the comparison reads as follows. Held to the same false alarm budget as the threshold rule, 30 percent precision, the model catches 99.9 percent of dangerous hours where the rule caught 32.7. Held to the rule's catch rate instead, the model's alarms are correct 98.7 percent of the time where the rule managed 29.9. Same annoyance, triple the coverage, or same coverage at a small fraction of the wasted callouts.

A score this high on failure prediction would normally be grounds for suspicion rather than celebration, so it was interrogated rather than reported at face value. The labelling excludes the failure moment itself, every feature is backward looking by construction, and the evaluation columns are barred from the inputs. The score is genuine for this dataset, and the reason it is so high is the dataset's own tidiness, which section 14 measured: the simulated error mechanism behaves almost like a countdown clock. Real plant scores will be materially lower, and nothing in the proposal depends on scores this high.

### 19. Finding: the sensors alone carry the prediction

To measure how much of the result rested on the too-clean error clock, the model was retrained with every error feature removed and re-examined on the same test months. The score moved from 0.958 to 0.897.

The errors were a garnish, not the meal. Sensor trend features alone, the rolling means, spreads and drift terms, deliver nearly the whole prediction. For Dangote Cement this is the stronger result: the framework's value does not depend on the quality or completeness of error logging in the CMMS, which varies plant to plant, but on the DCS sensor streams the plants already record continuously.

### 20. Finding: warning is essentially free out to two days, and unavailable beyond three

The 48 hour warning window used above is not a technical constant. It is an operating decision, and it was treated as one: the entire experiment was repeated at four window widths, relabelling, retraining and rescoring each time, holding everything else fixed. At each width we report the share of failures caught while demanding that at least half of all alarms be genuine.

| Warning window | Share of failures caught at 50% alarm precision |
|---|---|
| 24 hours | 100.0% |
| 48 hours | 99.8% |
| 72 hours | 90.7% |
| 168 hours | 43.4% |

![Lead time versus catch rate at fixed alarm precision](figures/fig_tradeoff_curve.png)

*Figure 4. The machines announce failure loudly for roughly the final three days and are nearly silent before that. Warning out to 48 hours costs essentially nothing. A week of notice is not available in these signals.*

The shape matches the drift exhibits in section 13, where visible degradation occupied the final days rather than weeks, and the agreement between the eyeball evidence and the systematic table is itself a check that both are measuring the same physics.

The operating recommendation follows directly. Run the system at a 48 hour window: two full days for a crew to plan a controlled stop, order parts and schedule labour, at essentially zero loss of coverage, and safely short of the decline that begins at 72 hours. The honest counterpart is stated with equal weight: week-ahead prediction is not achievable with signals of this kind, and any proposal promising it from comparable data is overpromising.

## Boundary of these findings
 
These observations describe the public analogue dataset, not Obajana. We do not claim that Dangote Cement over maintains any particular component.
 
What we claim is narrower and more defensible. Fixed interval maintenance produces a characteristic signature: a flat replacement distribution set against an uneven failure distribution. That signature is detectable using data of a type DCP already collects through its DCS historian and CMMS. Our method identifies it. Applied to DCP's own records, the same analysis would reveal whether the signature is present, and on which components.
