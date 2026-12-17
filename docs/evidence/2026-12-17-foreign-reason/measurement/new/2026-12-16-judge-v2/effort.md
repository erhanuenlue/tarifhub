# Calls, tokens and runs

<!-- tables concurrency -->

| Run | Set | Passes | Workers | Start gap, s | Hold, s | From (UTC) | To (UTC) | Asked | Lost | Holds | Stopped | Calls per minute |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| jr-20261216T154112Z-5c34045d | S1 | 1 | 10 | 2 | 90 | 15:41:12 | 16:13:33 | 118 | 0 | 0 | no | 3.6 |
| jr-20261216T161350Z-bfc69163 | S1 | 2, 3 | 20 | 2 | 90 | 16:13:50 | 17:08:31 | 428 | 0 | 0 | no | 7.8 |
| jr-20261216T170849Z-d147ca65 | S2 | 1, 2, 3 | 20 | 2 | 90 | 17:08:49 | 17:29:31 | 258 | 0 | 0 | no | 12.5 |
| jr-20261216T172944Z-0e1133a2 | S3 | 1, 2, 3 | 20 | 2 | 90 | 17:29:44 | 18:04:53 | 348 | 0 | 0 | no | 9.9 |

| Side by side | Variant | Calls | Seconds, median | Seconds, P90 | Output tokens per second, median |
| --- | --- | --- | --- | --- | --- |
| 5 | V2a | 47 | 55.6 | 192.0 | 103.2 |
| 5 | V2b | 44 | 173.6 | 265.5 | 110.7 |
| 10 | V2a | 59 | 71.8 | 346.7 | 106.1 |
| 10 | V2b | 59 | 167.8 | 362.5 | 109.0 |
| 20 | V2a | 517 | 39.9 | 196.7 | 104.4 |
| 20 | V2b | 517 | 138.5 | 294.7 | 110.0 |

| Run | Technical error of its lost calls |
| --- | --- |
| jr-20261216T154112Z-5c34045d | none |
| jr-20261216T161350Z-bfc69163 | none |
| jr-20261216T170849Z-d147ca65 | none |
| jr-20261216T172944Z-0e1133a2 | none |

<!-- end -->

<!-- tables effort -->

| Set | Variant | Per call | Calls | Median | P90 | P95 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | V1a | reasoning tokens | 303 | 8 | 61 | 124 | 303 |
| S1 | V1a | output tokens, reasoning included | 303 | 258 | 419 | 536 | 813 |
| S1 | V1a | seconds | 303 | 4.5 | 7.1 | 8.2 | 15.2 |
| S1 | V1b | reasoning tokens | 303 | 90 | 189 | 278 | 706 |
| S1 | V1b | output tokens, reasoning included | 303 | 761 | 1,183 | 1,355 | 1,737 |
| S1 | V1b | seconds | 303 | 10.6 | 15.6 | 17.4 | 25.7 |
| S1 | V2a | reasoning tokens | 303 | 5,568 | 24,219 | 30,324 | 65,536 |
| S1 | V2a | output tokens, reasoning included | 303 | 6,025 | 24,778 | 31,061 | 65,536 |
| S1 | V2a | seconds | 302 | 57.8 | 242.2 | 302.7 | 594.2 |
| S1 | V2b | reasoning tokens | 303 | 17,566 | 35,592 | 42,634 | 65,536 |
| S1 | V2b | output tokens, reasoning included | 303 | 18,297 | 36,560 | 43,371 | 65,536 |
| S1 | V2b | seconds | 299 | 173.9 | 344.7 | 425.1 | 617.1 |
| S2 | V1a | reasoning tokens | 129 | 0 | 31 | 90 | 201 |
| S2 | V1a | output tokens, reasoning included | 129 | 186 | 302 | 331 | 471 |
| S2 | V1a | seconds | 129 | 3.6 | 5.4 | 6.5 | 9.7 |
| S2 | V1b | reasoning tokens | 129 | 55 | 227 | 308 | 431 |
| S2 | V1b | output tokens, reasoning included | 129 | 583 | 889 | 950 | 1,204 |
| S2 | V1b | seconds | 129 | 8.1 | 14.3 | 16.0 | 19.2 |
| S2 | V2a | reasoning tokens | 129 | 2,013 | 11,882 | 22,536 | 31,493 |
| S2 | V2a | output tokens, reasoning included | 129 | 2,260 | 12,242 | 22,838 | 31,841 |
| S2 | V2a | seconds | 129 | 21.8 | 122.8 | 237.3 | 312.1 |
| S2 | V2b | reasoning tokens | 129 | 7,989 | 27,359 | 35,367 | 56,213 |
| S2 | V2b | output tokens, reasoning included | 129 | 8,583 | 27,960 | 35,713 | 56,838 |
| S2 | V2b | seconds | 129 | 72.8 | 252.6 | 324.6 | 488.6 |
| S3 | V1a | reasoning tokens | 174 | 6.5 | 56 | 69 | 299 |
| S3 | V1a | output tokens, reasoning included | 174 | 214 | 355 | 401 | 560 |
| S3 | V1a | seconds | 174 | 4.1 | 5.7 | 6.3 | 11.6 |
| S3 | V1b | reasoning tokens | 174 | 80 | 172 | 268 | 653 |
| S3 | V1b | output tokens, reasoning included | 174 | 606 | 981 | 1,081 | 1,435 |
| S3 | V1b | seconds | 174 | 8.8 | 13.6 | 14.5 | 22.7 |
| S3 | V2a | reasoning tokens | 174 | 3,700 | 12,539 | 20,222 | 48,393 |
| S3 | V2a | output tokens, reasoning included | 174 | 4,140 | 12,978 | 20,520 | 48,721 |
| S3 | V2a | seconds | 174 | 36.6 | 125.4 | 215.8 | 345.2 |
| S3 | V2b | reasoning tokens | 174 | 13,466 | 26,724 | 32,024 | 62,070 |
| S3 | V2b | output tokens, reasoning included | 174 | 14,113 | 27,471 | 32,764 | 62,792 |
| S3 | V2b | seconds | 174 | 130.8 | 247.2 | 294.0 | 549.8 |

| Set | Variant | Cut off, per pass | Cut off, all passes | Above half the limit |
| --- | --- | --- | --- | --- |
| S1 | V1a | 0 of 101 | 0 of 303 (0 to 1 %) | 0 of 303 |
| S1 | V1b | 0 of 101 | 0 of 303 (0 to 1 %) | 0 of 303 |
| S1 | V2a | 0 of 101 / 1 of 101 / 0 of 101 | 1 of 303 (0 to 2 %) | 11 of 303 |
| S1 | V2b | 1 of 101 / 0 of 101 / 0 of 101 | 1 of 303 (0 to 2 %) | 47 of 303 |
| S2 | V1a | 0 of 43 | 0 of 129 (0 to 3 %) | 0 of 129 |
| S2 | V1b | 0 of 43 | 0 of 129 (0 to 3 %) | 0 of 129 |
| S2 | V2a | 0 of 43 | 0 of 129 (0 to 3 %) | 0 of 129 |
| S2 | V2b | 0 of 43 | 0 of 129 (0 to 3 %) | 8 of 129 |
| S3 | V1a | 0 of 58 | 0 of 174 (0 to 2 %) | 0 of 174 |
| S3 | V1b | 0 of 58 | 0 of 174 (0 to 2 %) | 0 of 174 |
| S3 | V2a | 0 of 58 | 0 of 174 (0 to 2 %) | 5 of 174 |
| S3 | V2b | 0 of 58 | 0 of 174 (0 to 2 %) | 8 of 174 |

| Set | Same statement and pass | V2b reasons longer | Median difference, tokens | Median ratio V2b / V2a | Cut off: both, only V2a, only V2b |
| --- | --- | --- | --- | --- | --- |
| S1 | 303 | 288 of 303 | 10,160 | 2.95 | 0, 1, 1 |
| S2 | 129 | 128 of 129 | 4,740 | 3.12 | 0, 0, 0 |
| S3 | 174 | 169 of 174 | 7,426 | 3.08 | 0, 0, 0 |

| Set | Statement | Variant | Reasoning tokens, passes 1 / 2 / 3 | Seconds | Result |
| --- | --- | --- | --- | --- | --- |
| S1 | d057 | V2a | 8,912 / 5,392 / 4,474 | 77.5 / 48.9 / 47.0 | belegt / belegt / belegt |
| S1 | d057 | V2b | 65,536 / 32,422 / 47,771 | 603.7 / 309.1 / 430.8 | truncated / belegt / belegt |
| S1 | d061 | V2a | 51,449 / 65,536 / 59,923 | 494.7 / 594.2 / 555.4 | belegt / truncated / belegt |
| S1 | d061 | V2b | 29,495 / 32,417 / 37,881 | 269.9 / 361.0 / 396.0 | belegt / belegt / belegt |

<!-- end -->
