# Maintenance Escalation Workflow

The system gives every asset a risk score, every hour. A score only matters if it makes a named person do a specific thing within a set time. This page defines who does what, and when.

Two lessons from our analysis shaped the design. First, a sensor reading can recover while the part keeps wearing, so an alert must never switch itself off. Second, one signal alone raises too many false alarms, so the highest alert level needs two different signals to agree.

## Alert levels

| Level | What triggers it | Who owns it | How fast | What must happen |
|---|---|---|---|---|
| GREEN | Score is normal | Control room operator | No action | Normal monitoring continues. |
| AMBER | The sensor trend has drifted away from the asset's normal level, and stayed there | Shift supervisor | Inspect at the next planned stop | Book the inspection in the CMMS. The alert closes when someone inspects the part or replaces it. It does not close because the score improved. |
| RED | The sensor drift and an error burst happen on the same asset at the same time | Maintenance manager | Inspect within 24 hours | Physical inspection within 24 hours. A root cause analysis is required either way. The alert closes only when the part is replaced, or when a signed RCA says no action is needed. |

## Rule 1: an alert never switches itself off

Once an asset goes amber or red, it stays there until a person closes it through the steps above. A reading going back to normal does not close it.

Why: in our data, one machine's rotation signal dropped, then fully recovered on its own, and the part failed three days later. Any rule that resets when the reading looks normal again would have cancelled the warning at the worst possible moment. Wear does not reverse. Readings sometimes do.

## Rule 2: two signals beat one

Drift alone can raise amber. Red needs drift and errors together, because they are two separate signals and their agreement is much stronger proof. In our data, errors became 7.6 times more frequent in the last 48 hours before failure, and 98 percent of failures gave at least one error in that window. Drift means the asset is behaving strangely. Errors mean the asset itself is complaining. When both happen, the 24 hour clock starts.

## Rule 3: a part replaced twice in 30 days gets an RCA

If the same part on the same asset is replaced twice within 30 days, a root cause analysis opens automatically, even with no alert active. A new part that fails quickly points to a cause the replacement did not fix: misalignment, bad lubrication, an upstream load problem, or a bad parts batch. In our data one machine had the same part replaced three times in a single month. In a real plant that is a chronic problem being treated as bad luck.

## Rule 4: routine inspection stays

About 2 percent of failures in our data gave no warning at all, from either signal. Real plants will miss more than that. So the normal inspection round continues. The system changes what the round looks at first, not whether it happens.

## If a red alert is ignored

A red alert not closed within 24 hours goes automatically to the plant engineering lead. Two missed red windows on the same asset go to plant management with the full score history attached. Red has to mean red, or the system loses its authority.

## Monthly review

Once a month, the false alarm count per level is reviewed with the maintenance crew, and the trigger thresholds are adjusted in that meeting. The crew that answers the alarms helps set the lines that trigger them. A threshold forced on a crew is a threshold the crew will learn to ignore.
