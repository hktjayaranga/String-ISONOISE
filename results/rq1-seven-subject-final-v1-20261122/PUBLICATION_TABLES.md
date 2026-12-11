# RQ1 publication tables

| Subject | Arm | Old cells | Planned | Attempted | Verified | FL | FT | FV | Fatal | Completion % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_05 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_10 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 393-A | NOISY_20 | 1 | 29 | 29 | 29 | 0 | 0 | 0 | 0 | 100.0 |
| Codeflaws 118-A | CLEAN | 0 | 30 | 30 | 27 | 2 | 0 | 1 | 0 | 90.0 |
| Codeflaws 118-A | NOISY_05 | 0 | 30 | 30 | 29 | 1 | 0 | 0 | 0 | 96.7 |
| Codeflaws 118-A | NOISY_10 | 0 | 30 | 30 | 28 | 2 | 0 | 0 | 0 | 93.3 |
| Codeflaws 118-A | NOISY_20 | 0 | 30 | 30 | 28 | 2 | 0 | 0 | 0 | 93.3 |
| Syllables 818f8cf4/007 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Syllables 818f8cf4/007 | NOISY_05 | 0 | 30 | 30 | 1 | 29 | 0 | 0 | 0 | 3.3 |
| Syllables 818f8cf4/007 | NOISY_10 | 0 | 30 | 30 | 6 | 24 | 0 | 0 | 0 | 20.0 |
| Syllables 818f8cf4/007 | NOISY_20 | 0 | 30 | 30 | 14 | 16 | 0 | 0 | 0 | 46.7 |
| Checksum 659a7300/002 | CLEAN | 1 | 29 | 29 | 0 | 29 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/002 | NOISY_05 | 1 | 29 | 29 | 0 | 29 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/002 | NOISY_10 | 1 | 29 | 29 | 3 | 26 | 0 | 0 | 0 | 10.3 |
| Checksum 659a7300/002 | NOISY_20 | 1 | 29 | 29 | 6 | 23 | 0 | 0 | 0 | 20.7 |
| Checksum d5cc7aca/001 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum d5cc7aca/001 | NOISY_05 | 0 | 30 | 30 | 1 | 29 | 0 | 0 | 0 | 3.3 |
| Checksum d5cc7aca/001 | NOISY_10 | 0 | 30 | 30 | 3 | 27 | 0 | 0 | 0 | 10.0 |
| Checksum d5cc7aca/001 | NOISY_20 | 0 | 30 | 30 | 11 | 19 | 0 | 0 | 0 | 36.7 |
| Checksum 659a7300/003 | CLEAN | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/003 | NOISY_05 | 0 | 30 | 30 | 0 | 30 | 0 | 0 | 0 | 0.0 |
| Checksum 659a7300/003 | NOISY_10 | 0 | 30 | 30 | 3 | 27 | 0 | 0 | 0 | 10.0 |
| Checksum 659a7300/003 | NOISY_20 | 0 | 30 | 30 | 5 | 25 | 0 | 0 | 0 | 16.7 |
| QuixBugs LCS | CLEAN | 0 | 30 | 30 | 23 | 7 | 0 | 0 | 0 | 76.7 |
| QuixBugs LCS | NOISY_05 | 0 | 30 | 30 | 17 | 11 | 1 | 0 | 1 | 56.7 |
| QuixBugs LCS | NOISY_10 | 0 | 30 | 30 | 20 | 10 | 0 | 0 | 0 | 66.7 |
| QuixBugs LCS | NOISY_20 | 0 | 30 | 30 | 19 | 11 | 0 | 0 | 0 | 63.3 |

| Subject | PASS | FAIL | Always-PASS accuracy % | Majority class | Majority accuracy % |
| --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | 46 | 18 | 71.875 | PASS | 71.875 |
| Codeflaws 118-A | 20 | 44 | 31.250 | FAIL | 68.750 |
| Syllables 818f8cf4/007 | 58 | 6 | 90.625 | PASS | 90.625 |
| Checksum 659a7300/002 | 45 | 19 | 70.312 | PASS | 70.312 |
| Checksum d5cc7aca/001 | 54 | 10 | 84.375 | PASS | 84.375 |
| Checksum 659a7300/003 | 49 | 15 | 76.562 | PASS | 76.562 |
| QuixBugs LCS | 56 | 8 | 87.500 | PASS | 87.500 |

| Subject | Arm | Verified n | Accuracy % | SD pp | FAIL recall % | FAIL precision % | Precision n | FAIL F1 % | F1 n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 29 | 28.12 | 0.00 | 100.00 | 28.12 | 29 | 43.90 | 29 |
| Codeflaws 393-A | NOISY_05 | 29 | 28.12 | 0.00 | 100.00 | 28.12 | 29 | 43.90 | 29 |
| Codeflaws 393-A | NOISY_10 | 29 | 29.42 | 6.96 | 98.47 | 28.59 | 29 | 44.03 | 29 |
| Codeflaws 393-A | NOISY_20 | 29 | 28.83 | 4.39 | 98.66 | 28.23 | 29 | 43.83 | 29 |
| Codeflaws 118-A | CLEAN | 27 | 79.22 | 7.12 | 74.83 | 96.53 | 27 | 83.01 | 27 |
| Codeflaws 118-A | NOISY_05 | 29 | 71.44 | 8.64 | 88.40 | 78.38 | 29 | 80.63 | 29 |
| Codeflaws 118-A | NOISY_10 | 28 | 68.81 | 0.79 | 99.59 | 68.90 | 28 | 81.44 | 28 |
| Codeflaws 118-A | NOISY_20 | 28 | 68.75 | 1.28 | 99.43 | 68.90 | 28 | 81.39 | 28 |
| Syllables 818f8cf4/007 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Syllables 818f8cf4/007 | NOISY_05 | 1 | 10.94 | — | 100.00 | 9.52 | 1 | 17.39 | 1 |
| Syllables 818f8cf4/007 | NOISY_10 | 6 | 22.92 | 24.95 | 91.67 | 11.38 | 6 | 19.66 | 6 |
| Syllables 818f8cf4/007 | NOISY_20 | 14 | 13.84 | 5.78 | 98.81 | 9.74 | 14 | 17.72 | 14 |
| Checksum 659a7300/002 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/002 | NOISY_05 | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/002 | NOISY_10 | 3 | 29.69 | 0.00 | 100.00 | 29.69 | 3 | 45.78 | 3 |
| Checksum 659a7300/002 | NOISY_20 | 6 | 30.73 | 1.89 | 100.00 | 30.01 | 6 | 46.16 | 6 |
| Checksum d5cc7aca/001 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum d5cc7aca/001 | NOISY_05 | 1 | 17.19 | — | 100.00 | 15.87 | 1 | 27.40 | 1 |
| Checksum d5cc7aca/001 | NOISY_10 | 3 | 16.15 | 0.90 | 100.00 | 15.71 | 3 | 27.15 | 3 |
| Checksum d5cc7aca/001 | NOISY_20 | 11 | 18.04 | 4.60 | 99.09 | 15.94 | 11 | 27.45 | 11 |
| Checksum 659a7300/003 | CLEAN | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/003 | NOISY_05 | 0 | — | — | — | — | 0 | — | 0 |
| Checksum 659a7300/003 | NOISY_10 | 3 | 23.96 | 0.90 | 100.00 | 23.56 | 3 | 38.14 | 3 |
| Checksum 659a7300/003 | NOISY_20 | 5 | 30.63 | 10.16 | 96.00 | 25.00 | 5 | 39.50 | 5 |
| QuixBugs LCS | CLEAN | 23 | 91.03 | 0.85 | 84.24 | 60.64 | 23 | 69.74 | 23 |
| QuixBugs LCS | NOISY_05 | 17 | 71.14 | 24.67 | 38.24 | 29.00 | 13 | 36.88 | 11 |
| QuixBugs LCS | NOISY_10 | 20 | 43.83 | 29.14 | 58.13 | 14.62 | 18 | 21.29 | 18 |
| QuixBugs LCS | NOISY_20 | 19 | 43.09 | 19.92 | 59.87 | 13.10 | 19 | 20.60 | 19 |

| Subject | Noisy arm | Intended pairs | Quality pairs | Missing quality pairs | Accuracy Δ pp | SD pp | Worst-case bounds pp | Completion Δ pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | NOISY_05 | 29 | 29 | 0 | 0.00 | 0.00 | [0.00, 0.00] | 0.00 |
| Codeflaws 393-A | NOISY_10 | 29 | 29 | 0 | 1.29 | 6.96 | [1.29, 1.29] | 0.00 |
| Codeflaws 393-A | NOISY_20 | 29 | 29 | 0 | 0.70 | 4.39 | [0.70, 0.70] | 0.00 |
| Codeflaws 118-A | NOISY_05 | 30 | 27 | 3 | -7.58 | 10.56 | [-16.82, 3.18] | 6.67 |
| Codeflaws 118-A | NOISY_10 | 30 | 26 | 4 | -10.46 | 6.93 | [-22.40, 4.27] | 3.33 |
| Codeflaws 118-A | NOISY_20 | 30 | 27 | 3 | -10.42 | 7.49 | [-19.38, 0.62] | 3.33 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 3.33 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 20.00 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 46.67 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 0.00 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 10.34 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 0 | 29 | — | — | [-100.00, 100.00] | 20.69 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 3.33 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 10.00 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 36.67 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 0.00 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 10.00 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 0 | 30 | — | — | [-100.00, 100.00] | 16.67 |
| QuixBugs LCS | NOISY_05 | 30 | 15 | 15 | -20.31 | 26.53 | [-60.16, 39.84] | -20.00 |
| QuixBugs LCS | NOISY_10 | 30 | 20 | 10 | -47.27 | 29.17 | [-64.84, 1.82] | -10.00 |
| QuixBugs LCS | NOISY_20 | 30 | 19 | 11 | -48.11 | 19.60 | [-67.14, 6.20] | -13.33 |

| Subject | Noisy arm | Terminal pairs | 00 neither | 01 noisy only | 10 CLEAN only | 11 both |
| --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | NOISY_05 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 393-A | NOISY_10 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 393-A | NOISY_20 | 29 | 0 | 0 | 0 | 29 |
| Codeflaws 118-A | NOISY_05 | 30 | 1 | 2 | 0 | 27 |
| Codeflaws 118-A | NOISY_10 | 30 | 1 | 2 | 1 | 26 |
| Codeflaws 118-A | NOISY_20 | 30 | 2 | 1 | 0 | 27 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 29 | 1 | 0 | 0 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 24 | 6 | 0 | 0 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 16 | 14 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 29 | 0 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 26 | 3 | 0 | 0 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 23 | 6 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 29 | 1 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 27 | 3 | 0 | 0 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 19 | 11 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 30 | 0 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 27 | 3 | 0 | 0 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 25 | 5 | 0 | 0 |
| QuixBugs LCS | NOISY_05 | 30 | 5 | 2 | 8 | 15 |
| QuixBugs LCS | NOISY_10 | 30 | 7 | 0 | 3 | 20 |
| QuixBugs LCS | NOISY_20 | 30 | 7 | 0 | 4 | 19 |

| Subject | Arm | Attempts | Noise mean % | Noise SD pp | Flips/eligible | Logical queries mean | Physical executions mean | Worker s mean | Attempt elapsed s mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Codeflaws 393-A | CLEAN | 29 | 0.00 | 0.00 | 0/740 | 26.7 | 332.1 | 22.42 | 71.18 |
| Codeflaws 393-A | NOISY_05 | 29 | 5.49 | 4.86 | 41/745 | 27.0 | 332.6 | 22.23 | 70.68 |
| Codeflaws 393-A | NOISY_10 | 29 | 7.27 | 5.21 | 54/745 | 27.0 | 333.1 | 22.19 | 70.59 |
| Codeflaws 393-A | NOISY_20 | 29 | 20.48 | 6.76 | 159/776 | 28.4 | 337.1 | 22.47 | 70.90 |
| Codeflaws 118-A | CLEAN | 30 | 0.00 | 0.00 | 0/1050 | 38.1 | 305.9 | 21.95 | 111.56 |
| Codeflaws 118-A | NOISY_05 | 30 | 5.72 | 6.09 | 48/926 | 32.7 | 289.3 | 19.18 | 95.49 |
| Codeflaws 118-A | NOISY_10 | 30 | 10.10 | 5.19 | 85/819 | 28.4 | 275.2 | 18.15 | 92.97 |
| Codeflaws 118-A | NOISY_20 | 30 | 19.74 | 7.35 | 172/893 | 31.3 | 285.3 | 20.56 | 99.68 |
| Syllables 818f8cf4/007 | CLEAN | 30 | 0.00 | 0.00 | 0/418 | 14.9 | 95.7 | 6.32 | 59.94 |
| Syllables 818f8cf4/007 | NOISY_05 | 30 | 4.20 | 6.24 | 31/598 | 21.1 | 119.5 | 7.87 | 61.32 |
| Syllables 818f8cf4/007 | NOISY_10 | 30 | 8.23 | 10.60 | 48/569 | 20.3 | 115.5 | 7.58 | 61.76 |
| Syllables 818f8cf4/007 | NOISY_20 | 30 | 19.94 | 11.84 | 140/653 | 23.2 | 126.8 | 8.31 | 63.65 |
| Checksum 659a7300/002 | CLEAN | 29 | 0.00 | 0.00 | 0/125 | 5.3 | 57.2 | 3.88 | 59.54 |
| Checksum 659a7300/002 | NOISY_05 | 29 | 1.26 | 4.75 | 2/128 | 5.4 | 57.7 | 3.90 | 59.58 |
| Checksum 659a7300/002 | NOISY_10 | 29 | 5.08 | 9.50 | 22/258 | 10.0 | 75.6 | 5.05 | 61.37 |
| Checksum 659a7300/002 | NOISY_20 | 29 | 11.53 | 11.08 | 59/361 | 13.6 | 89.8 | 5.95 | 62.47 |
| Checksum d5cc7aca/001 | CLEAN | 30 | 0.00 | 0.00 | 0/130 | 5.3 | 57.3 | 3.90 | 63.19 |
| Checksum d5cc7aca/001 | NOISY_05 | 30 | 2.87 | 6.36 | 9/193 | 7.5 | 65.7 | 4.44 | 63.80 |
| Checksum d5cc7aca/001 | NOISY_10 | 30 | 7.21 | 12.62 | 32/309 | 11.5 | 81.2 | 5.41 | 65.12 |
| Checksum d5cc7aca/001 | NOISY_20 | 30 | 15.75 | 14.70 | 86/387 | 14.0 | 91.6 | 6.08 | 66.49 |
| Checksum 659a7300/003 | CLEAN | 30 | 0.00 | 0.00 | 0/130 | 5.3 | 57.3 | 3.89 | 66.11 |
| Checksum 659a7300/003 | NOISY_05 | 30 | 4.59 | 8.94 | 8/140 | 5.7 | 58.7 | 3.99 | 67.53 |
| Checksum 659a7300/003 | NOISY_10 | 30 | 4.85 | 7.72 | 23/248 | 9.3 | 73.1 | 4.91 | 67.70 |
| Checksum 659a7300/003 | NOISY_20 | 30 | 9.57 | 10.93 | 65/381 | 13.9 | 90.8 | 6.05 | 69.10 |
| QuixBugs LCS | CLEAN | 30 | 0.00 | 0.00 | 0/2933 | 110.4 | 215.8 | 11.71 | 231.26 |
| QuixBugs LCS | NOISY_05 | 30 | 5.93 | 4.81 | 93/2103 | 77.7 | 160.6 | 38.76 | 258.86 |
| QuixBugs LCS | NOISY_10 | 30 | 12.48 | 5.12 | 137/1222 | 44.7 | 101.8 | 6.55 | 277.88 |
| QuixBugs LCS | NOISY_20 | 30 | 21.89 | 6.77 | 266/1298 | 47.7 | 106.9 | 6.86 | 232.23 |

| Arm | Prospective planned | Verified | Equal-subject completion % | Equal-family completion % |
| --- | --- | --- | --- | --- |
| CLEAN | 208 | 79 | 38.10 | 42.92 |
| NOISY_05 | 208 | 77 | 37.14 | 39.86 |
| NOISY_10 | 208 | 92 | 44.33 | 48.36 |
| NOISY_20 | 208 | 112 | 53.91 | 57.84 |

| Arm | Available-subject mean paired Δ pp | Available-family mean paired Δ pp | Missing subjects |
| --- | --- | --- | --- |
| NOISY_05 | -9.298 | -12.052 | 4 |
| NOISY_10 | -18.810 | -25.924 | 4 |
| NOISY_20 | -19.275 | -26.483 | 4 |

| Recorded terminal / cause | Count | Analysis handling |
| --- | --- | --- |
| FAILED_LEARNING / INVALID_INPUT | 430 | First undefined query; no invented label |
| FAILED_LEARNING / TIMEOUT | 38 | Source-query execution timeout; distinct from whole learner timeout |
| FAILED_LEARNING / NATIVE_CHARACTERFUZZ_ZERO_ITERATION | 1 | Prospective proof-matched classifier only |
| FAILED_TIMEOUT / WORKER_TERMINATION | 1 | Learning worker wall limit 900 s |
| FAILED_VERIFICATION | 1 | Historical independent verification timeout; no accuracy accepted |
| CAMPAIGN_FATAL | 1 | Historical native CharacterFuzz ZeroDivisionError; status unchanged |
