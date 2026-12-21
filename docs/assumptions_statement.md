# Statement of Assumptions and Data Limitations

This statement is written to be checked. Every claim in our submission rests on one of the assumptions below, and each section says what happens to our claims if the assumption turns out to be wrong.

A note on abbreviations used throughout:

| Abbreviation | Full meaning | What it is in plain words |
|---|---|---|
| DCP | Dangote Cement Plc | The company this challenge is for |
| DCS | Distributed Control System | The plant's control computers, which record sensor readings continuously |
| CMMS | Computerised Maintenance Management System | The software where work orders, repairs and part replacements are logged |
| RCA | Root Cause Analysis | A structured investigation into why a failure happened |
| PR-AUC | Precision-Recall Area Under the Curve | A score from 0 to 1 for how well a model finds rare events. Higher is better |
| MTPA | Million Tonnes Per Annum | A measure of plant production capacity |

## 1. No Dangote Cement data was used

No DCP plant data was given to us and none was used. Every number in our submission comes from a public dataset: 100 machines, one full year of hourly sensor readings, plus logs of errors, part replacements and failures, and a record of each machine's model and age.

## 2. Why the public dataset is a fair stand-in

What makes the dataset useful is its shape, not its subject. It has a continuous sensor stream sitting next to sparse event logs, which is exactly what a real plant produces: the DCS records sensors continuously, and the CMMS records repairs and failures as they happen. Our method reads the relationship between slow sensor drift, logged errors, part age and eventual failure. That relationship belongs to rotating machinery in general, not to any one dataset.

## 3. What stands in for what

| Signal in our dataset | The cement plant equivalent |
|---|---|
| Rotational speed sensor | Mill and crusher drive speed |
| Vibration sensor | Bearing and gearbox vibration on mills, crushers and fans |
| Voltage and pressure sensors | Motor electrical readings and process pressures |
| Error log | DCS alarms and CMMS fault codes |
| Part replacement log | CMMS work orders |
| Machine model and age | The asset register: equipment type and installation year |

## 4. Our data is cleaner than any real plant, and our results say so

Three of our results are better than reality will be. We say so openly instead of letting good numbers suggest a perfect world.

First, all ten failures we examined showed visible sensor drift before failure. A real plant will show fewer, because real wear is noisier and some failures give no sensor warning at all.

Second, in our data 98 percent of failures were preceded by at least one error code within 48 hours, and errors became 7.6 times more frequent near failure. Real error logging is patchier. This is exactly why we retested the model with every error feature removed: on sensors alone it still scored 0.90 PR-AUC, so the system does not depend on error logs being good.

Third, our headline model score of 0.958 PR-AUC reflects how clean the dataset is. Real plant scores will be lower. Nothing in our proposal needs scores this high: the business case assumes a 90 percent catch rate, well below the 99.8 percent we measured, and it still works if you cut it in half.

## 5. Limits of the method itself

About 2 percent of failures in our data gave no warning in any signal. No warning system can catch a failure that announces nothing. This is why routine inspection stays in our plan instead of being replaced.

The system gives useful warning up to about 48 hours ahead and weakens past 72 hours. Predicting a week ahead is not possible with signals like these, and we say so plainly rather than promise it.

Kilns are outside our scope. They fail mainly through heat and refractory brick damage rather than bearing wear, and reading that requires shell temperature scanner data we do not have. The framework can extend to kilns once that data exists, but we do not claim it today.

## 6. Assumptions inside the business case

The downtime cost per hour (10,000 to 40,000 US dollars), the emergency repair premium (5 to 10 times the planned cost), and the typical impact of predictive maintenance (30 to 50 percent less unplanned downtime) come from published cement industry sources, not from DCP records. Our worked example uses the bottom of every range. The number of stops per year and hours lost per stop are stated guesses, to be replaced with real plant figures during the pilot. The naira amounts depend on the exchange rate at the time of reading.

## 7. What changes when real DCP data arrives

Retraining the model on the plant's own DCS and CMMS records is the first task of the pilot, not a later upgrade. Alert thresholds will be set from the plant's own normal levels and agreed with the maintenance crew. The model we trained is disposable. What we are actually delivering is the framework: the feature design, the labelling method, the honest evaluation approach and the escalation logic. Run on DCP's own records, the same analysis will show whether the same warning patterns exist at Obajana, and on which machines.

## 8. What would break this proposal

Honesty means naming the conditions under which this fails. The proposal weakens if the plant historian does not keep hourly sensor history for the covered machines, if work orders are not logged against specific parts with dates, or if the plant cannot commit one owning engineer and a monthly review meeting. None of these is a modelling problem. All three can be checked in the first week of the pilot, which is why the pilot has a firm 90 day pass-or-stop gate instead of an open ended commitment.
