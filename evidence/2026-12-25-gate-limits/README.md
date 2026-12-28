# Gate limit simulation (DR-0057)

How often a 20% latency or cost limit reads "exceeded" or "within", for two paired tests on simulated suites: 20,000 replicates per row, seed 20261225, 95% intervals. No model calls.

- [simulate.py](simulate.py): the script. It needs only the dev dependencies (NumPy and SciPy).
- [output.txt](output.txt): its output.

At 20,000 replicates each percentage has a standard error of at most 0.35 points. The rates depend on the assumed noise; the three kinds are steady, very noisy, and steady with 2% of calls 20 times slower. The last section tests the score limit when the whole decrease comes from rare full drops, with and without the extra case the gate counts, and then with random variation in every score.
