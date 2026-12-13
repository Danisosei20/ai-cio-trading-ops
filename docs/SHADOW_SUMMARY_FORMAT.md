# Trading Bot | Shadow Summary

Use the verified AI CIO Reply Monitor app to send one end-of-day report to the existing Watchtower alerts channel. This is a template only. It does not enable delivery or any broker connection.

> **Trading Bot | Shadow Summary**
>
> **Session:** [date and timezone] · **Mode:** Shadow (no orders)
>
> - **Would trade:** [count and brief decision reasons, or none]
> - **Skipped:** [count and reason breakdown, such as too close to the point of control]
> - **Restart check:** [whether duplicate decisions or summaries were prevented]
> - **Readiness:** [data gaps, failed checks, and whether the session was complete]

Label synthetic examples as test data. Report unavailable data as unavailable, not zero. Do not post automatically until the actual strategy and risk path pass no-order integration checks. Give each market session one summary identity; reconcile uncertain delivery before sending another copy. Keep the scheduled bot configuration unchanged during the one-week shadow trial.
