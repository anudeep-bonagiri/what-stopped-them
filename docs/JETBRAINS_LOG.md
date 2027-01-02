# What was done in PyCharm

PyCharm 2026.3.2 has this folder open. An AI model (Claude) makes the changes through PyCharm's own MCP server. One line per change, written right after it. Only what happened.

- 2027-01-02 01:08 AM CT, the arrival rule. `apply_patch` changed `wst/pushes.py`: a push now needs three attackers within 22 m of a site and at least one of them within 13 m. `lint_files` found no problem in that file. PyCharm's test runner then ran `test_edge_of_radius`, which failed as expected, because it described the old rule.
- 2027-01-02 01:10 AM CT, the tests and the places that state the rule. `apply_patch` changed `tests/test_pushes.py`, `wst/build.py`, `wst/facts.py` and `wst/pushcheck.py`. `lint_files` listed only type and style warnings, and no fault in the change. The full test run (38 passed) and the rebuild were run outside PyCharm, in a terminal.
- 2027-01-02 01:15 AM CT, stopped. PyCharm was waiting for its owner to allow a command (`make test`), and no edit goes in while that window is open. Four prepared patches did not go in.
