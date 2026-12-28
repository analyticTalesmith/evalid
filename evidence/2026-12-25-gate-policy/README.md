# Gate policy simulation (DR-0055)

How often each gate policy blocks a change, on simulated paired pass/fail suites: 3,000 replicates per row, seed 3, 95% interval, 5-point margin. No model calls.

- [simulate.py](simulate.py): the script, using Evalid's own interval and verdict.
- [output.txt](output.txt): its output.

At 3,000 replicates each percentage has a standard error of at most 0.9 points. The rates depend on the assumed share of cases that flip at random (5% each way); a flakier suite is inconclusive more often.
